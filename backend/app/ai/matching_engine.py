"""
Matching Engine
===============
Compares one Found Person against a list of Lost Persons and returns the
top-N candidates ranked by a weighted multi-modal similarity score.

Formula
-------
Final Score = 50% Face  +  20% Description  +  15% Location
            + 10% Age   +   5% Gender

All component scores are in the range 0.0–1.0.
The final score is returned as a percentage (0–100).

Design notes
------------
* **No database access** — the engine works entirely on already-loaded data.
* **No FastAPI endpoints** — pure computation layer.
* **Thread-safe** — the module-level ``sentence_model`` is initialised once
  via a ``threading.Lock`` (double-checked locking pattern), identical to the
  approach used in :mod:`app.ai.model_loader`.
* The Sentence-Transformer model is loaded lazily on first use so the module
  can be imported without incurring the model-loading cost.
"""

from __future__ import annotations

import json
import logging
import re
import threading
import time
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

from app.ai.utils import cosine_similarity, normalize_l2

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Sentence-Transformer lazy singleton
# ---------------------------------------------------------------------------

_ST_MODEL_NAME: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
_st_model: Any = None
_st_lock: threading.Lock = threading.Lock()


def _get_sentence_model() -> Any:
    """
    Return the Sentence-Transformer model, loading it on the first call.

    Uses double-checked locking so only one thread ever loads the weights.

    Returns:
        A ``SentenceTransformer`` instance.

    Raises:
        ImportError: If ``sentence-transformers`` is not installed.
    """
    global _st_model
    if _st_model is not None:
        return _st_model

    with _st_lock:
        if _st_model is not None:   # re-check inside lock
            return _st_model

        logger.info("Loading Sentence-Transformer model: %s", _ST_MODEL_NAME)
        from sentence_transformers import SentenceTransformer  # noqa: PLC0415

        _st_model = SentenceTransformer(_ST_MODEL_NAME)
        logger.info("Sentence-Transformer model loaded successfully.")

    return _st_model


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

#: Expected dimensionality of face embeddings (ArcFace / DeepFace default)
FACE_EMBEDDING_DIM: int = 512

#: Number of top matches to return by default
DEFAULT_TOP_N: int = 5

#: Minimum final score (0–100) to include a result in the output
DEFAULT_MIN_SCORE: float = 0.0


# ---------------------------------------------------------------------------
# Matching weights
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class MatchingWeights:
    """
    Relative weights for each component of the matching formula.

    All weights must sum to 1.0.  The defaults follow the specification:
    50% face, 20% description, 15% location, 10% age, 5% gender.

    Attributes
    ----------
    face:
        Weight for face-embedding cosine similarity.
    description:
        Weight for natural-language description semantic similarity.
    location:
        Weight for division/district location overlap.
    age:
        Weight for age proximity.
    gender:
        Weight for gender match.
    """

    face: float = 0.50
    description: float = 0.20
    location: float = 0.15
    age: float = 0.10
    gender: float = 0.05

    def __post_init__(self) -> None:
        total = self.face + self.description + self.location + self.age + self.gender
        if not abs(total - 1.0) < 1e-6:
            raise ValueError(
                f"MatchingWeights must sum to 1.0, got {total:.6f}. "
                "Adjust the weights so they total exactly 1.0."
            )


#: Default weights singleton — reused across all comparisons unless overridden
DEFAULT_WEIGHTS: MatchingWeights = MatchingWeights()


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class PersonData:
    """
    Normalised representation of a person (lost or found).

    All fields are optional because records in the wild may be incomplete.
    The matching functions handle ``None`` gracefully and fall back to
    neutral (0.0) scores rather than raising exceptions.

    Attributes
    ----------
    id:
        Unique identifier for this record (UUID string from Supabase).
    full_name:
        Full name as reported.
    age:
        Age in years at time of report.
    gender:
        Gender string (e.g. ``"male"``, ``"female"``, ``"other"``).
        Compared case-insensitively.
    division:
        Administrative division (e.g. ``"Dhaka Division"``).
        Compared case-insensitively after normalisation.
    district:
        Administrative district (e.g. ``"Dhaka"``).
        Compared case-insensitively after normalisation.
    description:
        Free-text description of the person or circumstances.
    face_embedding:
        Pre-computed face embedding vector (typically 512-dim ArcFace).
        If ``None``, face similarity will contribute 0.0 to the score.
    """

    id: str = ""
    full_name: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None
    division: Optional[str] = None
    district: Optional[str] = None
    description: Optional[str] = None
    face_embedding: Optional[np.ndarray] = field(default=None, repr=False)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PersonData":
        """
        Construct a :class:`PersonData` from a plain dictionary.

        Keys match the database column names exactly so callers can pass
        Supabase row dicts directly.

        Args:
            data: Dictionary with person fields.

        Returns:
            Populated :class:`PersonData` instance.
        """
        embedding_raw = data.get("face_embedding")
        embedding: Optional[np.ndarray] = None

        if embedding_raw is not None:
            try:
                # pgvector columns come back from PostgREST / supabase-py as a
                # string like "[-0.21,0.14,...]" (not a Python list). Parse it
                # into a list of floats first — otherwise np.asarray(<str>)
                # raises and the face component is silently lost.
                if isinstance(embedding_raw, str):
                    s = embedding_raw.strip()
                    try:
                        embedding_raw = json.loads(s)
                    except json.JSONDecodeError:
                        embedding_raw = [
                            float(x) for x in s.strip("[]").split(",") if x.strip()
                        ]
                embedding = np.asarray(embedding_raw, dtype=np.float32)
            except (TypeError, ValueError) as exc:
                logger.warning(
                    "Person %s: could not convert face_embedding to ndarray: %s",
                    data.get("id", "?"),
                    exc,
                )

        age_raw = data.get("age")
        age: Optional[int] = None
        if age_raw is not None:
            try:
                age = int(age_raw)
                if age < 0 or age > 150:
                    logger.warning(
                        "Person %s: age %d out of plausible range, treating as None",
                        data.get("id", "?"),
                        age,
                    )
                    age = None
            except (TypeError, ValueError):
                logger.warning(
                    "Person %s: invalid age value %r, treating as None",
                    data.get("id", "?"),
                    age_raw,
                )

        return cls(
            id=str(data.get("id", "")),
            full_name=data.get("full_name"),
            age=age,
            gender=data.get("gender"),
            division=data.get("division"),
            district=data.get("district"),
            description=data.get("description"),
            face_embedding=embedding,
        )


@dataclass
class MatchResult:
    """
    Scoring result for one (found, lost) pair.

    Attributes
    ----------
    lost_person_id:
        The ``id`` of the lost-person record that was compared.
    final_score:
        Weighted composite score, expressed as a percentage (0.0–100.0).
    match_level:
        Human-readable quality label derived from ``final_score``.
    face_similarity:
        Face-embedding cosine similarity score, as a percentage.
    description_similarity:
        Description semantic similarity score, as a percentage.
    location_similarity:
        Location overlap score, as a percentage.
    age_similarity:
        Age proximity score, as a percentage.
    gender_similarity:
        Gender match score, as a percentage.
    """

    lost_person_id: str
    final_score: float
    match_level: str
    face_similarity: float
    description_similarity: float
    location_similarity: float
    age_similarity: float
    gender_similarity: float

    def to_dict(self) -> Dict[str, Any]:
        """Return the result as a plain dictionary for JSON serialisation."""
        return {
            "lost_person_id": self.lost_person_id,
            "final_score": round(self.final_score, 1),
            "match_level": self.match_level,
            "face_similarity": round(self.face_similarity, 1),
            "description_similarity": round(self.description_similarity, 1),
            "location_similarity": round(self.location_similarity, 1),
            "age_similarity": round(self.age_similarity, 1),
            "gender_similarity": round(self.gender_similarity, 1),
        }


# ---------------------------------------------------------------------------
# Text normalisation
# ---------------------------------------------------------------------------


def normalize_text(text: Optional[str]) -> str:
    """
    Normalise a free-text string for robust comparison.

    Steps applied:
    1. Return empty string for ``None`` / falsy input.
    2. Unicode NFC normalisation.
    3. Lower-case.
    4. Collapse whitespace (tabs, newlines → single space).
    5. Strip leading/trailing whitespace.
    6. Remove characters that are not alphanumeric, whitespace, or
       common punctuation (comma, period, hyphen, apostrophe).

    Args:
        text: Raw input string.

    Returns:
        Normalised string, possibly empty.

    Examples:
        >>> normalize_text("  Dhaka   DIVISION  ")
        'dhaka division'
        >>> normalize_text(None)
        ''
    """
    if not text:
        return ""

    text = unicodedata.normalize("NFC", text)
    text = text.lower()
    text = re.sub(r"[\t\n\r\f\v]+", " ", text)
    text = re.sub(r"\s{2,}", " ", text)
    # Keep letters (including Bangla), digits, spaces, and common punctuation
    text = re.sub(r"[^\w\s\.,\-\']", "", text, flags=re.UNICODE)
    return text.strip()


# ---------------------------------------------------------------------------
# Component similarity functions
# ---------------------------------------------------------------------------


def calculate_face_similarity(
    embedding_a: Optional[np.ndarray],
    embedding_b: Optional[np.ndarray],
) -> float:
    """
    Compute cosine similarity between two face embeddings.

    Args:
        embedding_a: First face embedding (typically 512-dim). May be ``None``.
        embedding_b: Second face embedding. May be ``None``.

    Returns:
        Cosine similarity clamped to [0.0, 1.0], or ``0.0`` if either
        embedding is missing, all-zeros, or has a dimension mismatch.

    Notes:
        * Cosine similarity naturally falls in [-1, 1].  We clamp the lower
          bound to 0.0 because a negative value means the faces are
          "opposite" — effectively no match.
        * Dimension mismatch is logged as a warning and returns 0.0 rather
          than raising so that a single bad record does not break the entire
          batch.
    """
    if embedding_a is None or embedding_b is None:
        return 0.0

    try:
        a = np.asarray(embedding_a, dtype=np.float32).ravel()
        b = np.asarray(embedding_b, dtype=np.float32).ravel()
    except (TypeError, ValueError) as exc:
        logger.warning("Face similarity: failed to convert embeddings: %s", exc)
        return 0.0

    if a.shape != b.shape:
        logger.warning(
            "Face similarity: dimension mismatch %s vs %s — returning 0.0",
            a.shape,
            b.shape,
        )
        return 0.0

    # Guard against zero vectors (embeddings that were never computed)
    if np.all(a == 0.0) or np.all(b == 0.0):
        logger.debug("Face similarity: one or both embeddings are zero vectors.")
        return 0.0

    sim = cosine_similarity(a, b)
    return float(np.clip(sim, 0.0, 1.0))


def calculate_description_similarity(
    description_a: Optional[str],
    description_b: Optional[str],
) -> float:
    """
    Compute semantic cosine similarity between two textual descriptions.

    Uses the Sentence-Transformer model loaded by :func:`_get_sentence_model`.

    Args:
        description_a: Description for person A. May be ``None`` or empty.
        description_b: Description for person B. May be ``None`` or empty.

    Returns:
        Semantic cosine similarity clamped to [0.0, 1.0], or ``0.0`` if
        either description is empty after normalisation.
    """
    norm_a = normalize_text(description_a)
    norm_b = normalize_text(description_b)

    if not norm_a or not norm_b:
        return 0.0

    try:
        model = _get_sentence_model()
        # encode() returns shape (2, dim) when given a list of 2 strings
        embeddings = model.encode(
            [norm_a, norm_b],
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        sim = float(np.dot(embeddings[0], embeddings[1]))
        return float(np.clip(sim, 0.0, 1.0))

    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Description similarity failed, returning 0.0: %s", exc
        )
        return 0.0


def calculate_location_similarity(
    division_a: Optional[str],
    district_a: Optional[str],
    division_b: Optional[str],
    district_b: Optional[str],
) -> float:
    """
    Score location overlap between two persons.

    Rules (case-insensitive after normalisation):

    ============================================  ======
    Condition                                     Score
    ============================================  ======
    Same division **and** same district           1.0
    Same division only                            0.5
    Different division (or both ``None``)         0.0
    ============================================  ======

    Args:
        division_a: Division for person A.
        district_a: District for person A.
        division_b: Division for person B.
        district_b: District for person B.

    Returns:
        Location score in {0.0, 0.5, 1.0}.
    """
    norm_div_a = normalize_text(division_a)
    norm_div_b = normalize_text(division_b)
    norm_dis_a = normalize_text(district_a)
    norm_dis_b = normalize_text(district_b)

    if not norm_div_a or not norm_div_b:
        return 0.0

    if norm_div_a != norm_div_b:
        return 0.0

    # Same division — check district
    if norm_dis_a and norm_dis_b and norm_dis_a == norm_dis_b:
        return 1.0

    return 0.5


def calculate_age_similarity(
    age_a: Optional[int],
    age_b: Optional[int],
) -> float:
    """
    Score age proximity between two persons.

    Tiered scoring:

    ==================  =====
    Age difference       Score
    ==================  =====
    0                   1.0
    1–2 years           0.8
    3–5 years           0.6
    6–10 years          0.4
    > 10 years          0.0
    ==================  =====

    Args:
        age_a: Age of person A. May be ``None``.
        age_b: Age of person B. May be ``None``.

    Returns:
        Age similarity in {0.0, 0.4, 0.6, 0.8, 1.0}.
        Returns ``0.0`` if either age is ``None`` or invalid.
    """
    if age_a is None or age_b is None:
        return 0.0

    try:
        diff = abs(int(age_a) - int(age_b))
    except (TypeError, ValueError):
        return 0.0

    if diff == 0:
        return 1.0
    if diff <= 2:
        return 0.8
    if diff <= 5:
        return 0.6
    if diff <= 10:
        return 0.4
    return 0.0


def calculate_gender_similarity(
    gender_a: Optional[str],
    gender_b: Optional[str],
) -> float:
    """
    Score gender match between two persons.

    Comparison is case-insensitive after stripping whitespace.

    Args:
        gender_a: Gender of person A. May be ``None``.
        gender_b: Gender of person B. May be ``None``.

    Returns:
        ``1.0`` if the genders match, ``0.0`` otherwise (including when
        either value is ``None`` or empty).
    """
    if not gender_a or not gender_b:
        return 0.0

    norm_a = gender_a.strip().lower()
    norm_b = gender_b.strip().lower()

    if not norm_a or not norm_b:
        return 0.0

    return 1.0 if norm_a == norm_b else 0.0


# ---------------------------------------------------------------------------
# Score assembly
# ---------------------------------------------------------------------------


def calculate_final_score(
    face_sim: float,
    description_sim: float,
    location_sim: float,
    age_sim: float,
    gender_sim: float,
    weights: MatchingWeights = DEFAULT_WEIGHTS,
) -> float:
    """
    Compute the weighted final score as a percentage (0–100).

    Args:
        face_sim:         Face similarity in [0, 1].
        description_sim:  Description similarity in [0, 1].
        location_sim:     Location similarity in [0, 1].
        age_sim:          Age similarity in [0, 1].
        gender_sim:       Gender similarity in [0, 1].
        weights:          :class:`MatchingWeights` instance with component
                          weights that sum to 1.0.

    Returns:
        Final score as a float in [0.0, 100.0].
    """
    raw = (
        weights.face        * face_sim
        + weights.description * description_sim
        + weights.location    * location_sim
        + weights.age         * age_sim
        + weights.gender      * gender_sim
    )
    # Guard against floating-point drift
    return float(np.clip(raw * 100.0, 0.0, 100.0))


def _determine_match_level(final_score: float) -> str:
    """
    Map a final percentage score to a human-readable quality label.

    =========  ==============
    Score      Level
    =========  ==============
    ≥ 90       Excellent Match
    80–89      High Match
    70–79      Possible Match
    60–69      Weak Match
    < 60       No Match
    =========  ==============

    Args:
        final_score: Score in [0, 100].

    Returns:
        Match level string.
    """
    if final_score >= 90:
        return "Excellent Match"
    if final_score >= 80:
        return "High Match"
    if final_score >= 70:
        return "Possible Match"
    if final_score >= 60:
        return "Weak Match"
    return "No Match"


# ---------------------------------------------------------------------------
# Core comparison
# ---------------------------------------------------------------------------


def compare_person(
    found: PersonData,
    lost: PersonData,
    weights: MatchingWeights = DEFAULT_WEIGHTS,
) -> MatchResult:
    """
    Compare one found person against one lost person.

    Each component is scored independently; individual failures (missing
    data, zero embeddings, …) return 0.0 for that component without
    interrupting the overall comparison.

    Args:
        found:   :class:`PersonData` for the found person.
        lost:    :class:`PersonData` for the lost person.
        weights: :class:`MatchingWeights` controlling the formula.

    Returns:
        A :class:`MatchResult` with all component scores and the final
        weighted score as a percentage.
    """
    face_sim = calculate_face_similarity(
        found.face_embedding, lost.face_embedding
    )
    desc_sim = calculate_description_similarity(
        found.description, lost.description
    )
    loc_sim = calculate_location_similarity(
        found.division, found.district,
        lost.division,  lost.district,
    )
    age_sim = calculate_age_similarity(found.age, lost.age)
    gen_sim = calculate_gender_similarity(found.gender, lost.gender)

    final = calculate_final_score(
        face_sim, desc_sim, loc_sim, age_sim, gen_sim, weights
    )
    level = _determine_match_level(final)

    logger.debug(
        "Person compared | found=%s lost=%s | face=%.2f desc=%.2f loc=%.2f "
        "age=%.2f gender=%.2f final=%.2f (%s)",
        found.id, lost.id,
        face_sim * 100, desc_sim * 100, loc_sim * 100,
        age_sim * 100, gen_sim * 100,
        final, level,
    )

    return MatchResult(
        lost_person_id=lost.id,
        final_score=final,
        match_level=level,
        face_similarity=face_sim * 100.0,
        description_similarity=desc_sim * 100.0,
        location_similarity=loc_sim * 100.0,
        age_similarity=age_sim * 100.0,
        gender_similarity=gen_sim * 100.0,
    )


# ---------------------------------------------------------------------------
# Batch utilities
# ---------------------------------------------------------------------------


def sort_matches(results: List[MatchResult]) -> List[MatchResult]:
    """
    Sort :class:`MatchResult` objects in descending order of ``final_score``.

    Args:
        results: Unsorted list of match results.

    Returns:
        New list sorted from highest to lowest score.
    """
    return sorted(results, key=lambda r: r.final_score, reverse=True)


def filter_matches(
    results: List[MatchResult],
    min_score: float = DEFAULT_MIN_SCORE,
    include_levels: Optional[Sequence[str]] = None,
) -> List[MatchResult]:
    """
    Filter a list of match results by minimum score and/or level whitelist.

    Args:
        results:        List of :class:`MatchResult` objects.
        min_score:      Exclude results with ``final_score`` below this
                        threshold (0–100).
        include_levels: If provided, only results whose ``match_level`` is in
                        this collection are retained.  Pass ``None`` to keep
                        all levels.

    Returns:
        Filtered list (order preserved).
    """
    filtered = [r for r in results if r.final_score >= min_score]

    if include_levels is not None:
        level_set = set(include_levels)
        filtered = [r for r in filtered if r.match_level in level_set]

    return filtered


# ---------------------------------------------------------------------------
# One-vs-all matching
# ---------------------------------------------------------------------------


def one_vs_all_match(
    found_person: PersonData,
    lost_persons: List[PersonData],
    *,
    weights: MatchingWeights = DEFAULT_WEIGHTS,
    top_n: int = DEFAULT_TOP_N,
    min_score: float = DEFAULT_MIN_SCORE,
) -> List[MatchResult]:
    """
    Compare one found person against every lost person and return top matches.

    This is the primary public entry point of the matching engine.

    Steps:
    1. Log matching started.
    2. Compare ``found_person`` against each entry in ``lost_persons``.
    3. Sort results descending by ``final_score``.
    4. Filter out results below ``min_score``.
    5. Return the top ``top_n`` results.
    6. Log the top match (if any) and completion.

    Args:
        found_person:  :class:`PersonData` for the found individual.
        lost_persons:  List of :class:`PersonData` for all lost persons.
        weights:       Scoring weights.  Defaults to specification values.
        top_n:         Maximum number of results to return.
        min_score:     Minimum ``final_score`` (0–100) for inclusion.

    Returns:
        List of at most ``top_n`` :class:`MatchResult` objects, sorted
        descending by score.

    Raises:
        TypeError: If ``found_person`` is not a :class:`PersonData` or
                   ``lost_persons`` is not a list.
    """
    if not isinstance(found_person, PersonData):
        raise TypeError(
            f"found_person must be a PersonData instance, got {type(found_person)!r}"
        )
    if not isinstance(lost_persons, list):
        raise TypeError(
            f"lost_persons must be a list, got {type(lost_persons)!r}"
        )

    t0 = time.perf_counter()
    logger.info(
        "Matching started | found_person_id=%s | candidates=%d | top_n=%d",
        found_person.id,
        len(lost_persons),
        top_n,
    )

    results: List[MatchResult] = []

    for lost in lost_persons:
        if not isinstance(lost, PersonData):
            logger.warning(
                "Skipping invalid entry in lost_persons: expected PersonData, "
                "got %r",
                type(lost),
            )
            continue

        result = compare_person(found_person, lost, weights)
        results.append(result)

    sorted_results = sort_matches(results)
    filtered_results = filter_matches(sorted_results, min_score=min_score)
    top_results = filtered_results[:top_n]

    elapsed = time.perf_counter() - t0

    if top_results:
        best = top_results[0]
        logger.info(
            "Top match | lost_person_id=%s | final_score=%.1f | level=%s",
            best.lost_person_id,
            best.final_score,
            best.match_level,
        )
    else:
        logger.info("No matches found above min_score=%.1f", min_score)

    logger.info(
        "Matching completed | found_person_id=%s | results=%d | elapsed=%.3fs",
        found_person.id,
        len(top_results),
        elapsed,
    )

    return top_results


# ---------------------------------------------------------------------------
# JSON export
# ---------------------------------------------------------------------------


def export_json(results: List[MatchResult], indent: int = 2) -> str:
    """
    Serialise a list of :class:`MatchResult` objects to a JSON string.

    Args:
        results: List of match results to export.
        indent:  JSON indentation level.

    Returns:
        Pretty-printed JSON string.

    Example output::

        [
          {
            "lost_person_id": "123",
            "final_score": 94.6,
            "match_level": "Excellent Match",
            "face_similarity": 96.4,
            "description_similarity": 90.1,
            "location_similarity": 100.0,
            "age_similarity": 80.0,
            "gender_similarity": 100.0
          }
        ]
    """
    return json.dumps([r.to_dict() for r in results], ensure_ascii=False, indent=indent)


# ---------------------------------------------------------------------------
# MatchingEngine class (high-level orchestrator)
# ---------------------------------------------------------------------------


class MatchingEngine:
    """
    High-level orchestrator that wraps the functional matching API.

    This class is the integration point for the rest of the application.
    It stores a :class:`MatchingWeights` configuration and exposes the
    ``one_vs_all_match`` and ``compute_match_score`` methods so callers
    do not need to manage weights themselves.

    Dependency injection
    --------------------
    Pass a custom :class:`MatchingWeights` to the constructor to override
    the default formula, for example in unit tests::

        engine = MatchingEngine(weights=MatchingWeights(face=0.6, description=0.15,
                                                        location=0.10, age=0.10,
                                                        gender=0.05))

    Args:
        weights: Scoring weights.  Defaults to the specification values.
    """

    def __init__(
        self,
        weights: MatchingWeights = DEFAULT_WEIGHTS,
    ) -> None:
        self._weights = weights
        logger.debug(
            "MatchingEngine initialised | weights=face:%.2f desc:%.2f "
            "loc:%.2f age:%.2f gender:%.2f",
            weights.face,
            weights.description,
            weights.location,
            weights.age,
            weights.gender,
        )

    # ------------------------------------------------------------------
    # Primary public method
    # ------------------------------------------------------------------

    def find_top_matches(
        self,
        found_person: PersonData,
        lost_persons: List[PersonData],
        top_n: int = DEFAULT_TOP_N,
        min_score: float = DEFAULT_MIN_SCORE,
    ) -> List[MatchResult]:
        """
        Compare a found person against all lost persons and return top matches.

        Thin wrapper around :func:`one_vs_all_match` that injects the engine's
        configured :class:`MatchingWeights`.

        Args:
            found_person:  Found person to match against.
            lost_persons:  All candidate lost persons.
            top_n:         Maximum results to return.
            min_score:     Minimum score (0–100) for inclusion.

        Returns:
            Sorted list of at most ``top_n`` :class:`MatchResult` objects.
        """
        return one_vs_all_match(
            found_person,
            lost_persons,
            weights=self._weights,
            top_n=top_n,
            min_score=min_score,
        )

    def compute_match_score(
        self,
        found: PersonData,
        lost: PersonData,
    ) -> float:
        """
        Return the final weighted score for a single (found, lost) pair.

        Convenience method for callers that want a raw score without the full
        :class:`MatchResult` object.

        Args:
            found: Found person.
            lost:  Lost person.

        Returns:
            Final score as a percentage (0–100).
        """
        result = compare_person(found, lost, self._weights)
        return result.final_score

    def find_matches_batch(
        self,
        target_report: Dict[str, Any],
        candidate_reports: List[Dict[str, Any]],
        top_n: int = DEFAULT_TOP_N,
    ) -> List[Dict[str, Any]]:
        """
        Convenience method for dict-based callers (backwards compatibility).

        Converts raw dictionaries to :class:`PersonData`, runs matching, and
        returns the results as a list of plain dicts ready for JSON responses.

        Args:
            target_report:     Found-person data as a dictionary.
            candidate_reports: List of lost-person data dictionaries.
            top_n:             Maximum matches to return.

        Returns:
            List of result dicts (see :meth:`MatchResult.to_dict`).
        """
        found = PersonData.from_dict(target_report)
        lost_list = [PersonData.from_dict(d) for d in candidate_reports]
        results = self.find_top_matches(found, lost_list, top_n=top_n)
        return [r.to_dict() for r in results]

    def export_results_json(
        self,
        results: List[MatchResult],
        indent: int = 2,
    ) -> str:
        """
        Export a list of :class:`MatchResult` objects to JSON.

        Args:
            results: Results from :meth:`find_top_matches`.
            indent:  JSON indentation.

        Returns:
            JSON string.
        """
        return export_json(results, indent=indent)


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------

matching_engine: MatchingEngine = MatchingEngine()
