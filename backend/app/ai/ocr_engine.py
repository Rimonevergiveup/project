"""
OCR Engine
==========
EasyOCR-based document parsing engine for the AI-Powered Lost & Found System.

Responsibilities
----------------
* Load EasyOCR **once** via the shared :class:`ModelLoader` singleton.
* Run inference on a preprocessed grayscale image.
* Detect the document type automatically from the raw text.
* Extract the owner's name and document number via field-specific regex rules.
* Post-process and validate all extracted fields.
* Return a clean :class:`~app.schemas.document.OCRResult`.

Design decisions
----------------
* **GPU-first** — EasyOCR automatically falls back to CPU when no CUDA device
  is available; we just set ``gpu=True`` and let it decide.
* **Bangla + English** — Both language codes are passed so that bilingual
  Bangladeshi documents (NID, birth certificate) are handled correctly.
* **No raw text exposed** — The engine returns *only* structured fields.
* **Confidence** is the arithmetic mean of per-word detection probabilities
  returned by EasyOCR.
"""

from __future__ import annotations

import logging
import re
import time
import unicodedata
from typing import Dict, List, Optional, Tuple

import numpy as np

from app.ai.model_loader import model_loader
from app.schemas.document import OCRResult

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Minimum mean OCR confidence to attempt field extraction.
# Results below this are returned with all fields == None.
_MIN_CONFIDENCE: float = 0.30

# Minimum confidence to accept an individual word into the field extraction
# pass. Very low-confidence words introduce noise.
_WORD_CONFIDENCE_THRESHOLD: float = 0.20

# ---------------------------------------------------------------------------
# Document-type keyword maps
# ---------------------------------------------------------------------------
# Each entry maps a normalised keyword (lower-case English or Bangla) to the
# canonical document-type string that will be returned to Flutter.
#
# Order matters only within each group; the first match wins for that group.
# Groups are checked in priority order: most distinctive keywords first.

_NID_KEYWORDS: List[str] = [
    "national id",
    "national identity",
    "জাতীয় পরিচয় পত্র",
    "জাতীয় পরিচয়পত্র",
    "voter id",
    "election commission",
    "nid",
]

_PASSPORT_KEYWORDS: List[str] = [
    "passport",
    "republic of bangladesh",
    "পাসপোর্ট",
    "mrp",          # machine-readable passport
    "machine readable",
    "p<bgd",        # MRZ line prefix
]

_DRIVING_LICENSE_KEYWORDS: List[str] = [
    "driving licence",
    "driving license",
    "ড্রাইভিং লাইসেন্স",
    "driver license",
    "brta",
    "বিআরটিএ",
    "motor vehicle",
]

_BIRTH_CERT_KEYWORDS: List[str] = [
    "birth certificate",
    "birth registration",
    "জন্ম নিবন্ধন",
    "জন্মনিবন্ধন",
    "birth reg",
]

_EDUCATION_CERT_KEYWORDS: List[str] = [
    "certificate",
    "ssc",
    "hsc",
    "o level",
    "a level",
    "board of education",
    "শিক্ষা বোর্ড",
    "university",
    "বিশ্ববিদ্যালয়",
    "diploma",
    "transcript",
    "grade sheet",
]

# ---------------------------------------------------------------------------
# Field extraction regex patterns
# ---------------------------------------------------------------------------

# National ID — 10 or 13 digit numeric string
_NID_NUMBER_RE = re.compile(r"\b(\d{10}|\d{13})\b")

# Passport — Bangladeshi passports: A followed by 7-8 digits
_PASSPORT_NUMBER_RE = re.compile(r"\b([A-Z]{1,2}\d{7,8})\b", re.IGNORECASE)

# Driving License — BD format: numeric with optional hyphens
_DL_NUMBER_RE = re.compile(r"\b(\d{4}-\d{4}-\d{4,6}|\d{10,14})\b")

# Birth Registration — 17-digit numeric
_BIRTH_REG_RE = re.compile(r"\b(\d{17})\b")

# Generic certificate / roll number
_CERT_NUMBER_RE = re.compile(r"\b([A-Z]{0,3}\d{5,12})\b", re.IGNORECASE)

# English name pattern — 2-4 capitalised words, 2+ chars each
_ENGLISH_NAME_RE = re.compile(
    r"\b([A-Z][A-Z\.\-\']{1,}\s+(?:[A-Z][A-Z\.\-\']+\s*){1,3})\b"
)

# Bangla name — sequence of Bangla Unicode characters (U+0980–U+09FF)
_BANGLA_NAME_RE = re.compile(r"[\u0980-\u09FF]{2,}(?:\s+[\u0980-\u09FF]{2,})+")

# Lines that are likely labels, not names (NID-specific noise)
_NAME_LABEL_KEYWORDS: frozenset = frozenset([
    "name", "father", "mother", "spouse", "নাম", "পিতা", "মাতা", "স্বামী",
    "date", "birth", "address", "ঠিকানা", "জন্ম",
])


# ---------------------------------------------------------------------------
# Post-processing helpers
# ---------------------------------------------------------------------------


def _normalise_english(text: str) -> str:
    """Strip, collapse spaces and title-case an English string."""
    text = text.strip()
    text = re.sub(r"\s+", " ", text)
    # Remove characters that are not letters, spaces, hyphens, dots, apostrophes
    text = re.sub(r"[^A-Za-z\s\.\-\']", "", text)
    text = text.strip()
    return text.upper() if text else text


def _normalise_bangla(text: str) -> str:
    """NFC-normalise a Bangla string and collapse whitespace."""
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _clean_number(number: str) -> str:
    """Remove spaces and common OCR artefacts from a document number."""
    number = re.sub(r"[\s\-_]", "", number)
    number = re.sub(r"[^\w]", "", number)
    return number.upper()


# ---------------------------------------------------------------------------
# Document-type detection
# ---------------------------------------------------------------------------


def _detect_document_type(full_text: str) -> Optional[str]:
    """
    Determine the document type from the concatenated OCR text.

    The function checks each keyword group in priority order. The first group
    that contains a keyword present in the text wins.

    Args:
        full_text: All OCR words joined into a single lower-case string.

    Returns:
        A canonical document type string, or ``None`` if no match is found.
    """
    lc_text = full_text.lower()

    checks: List[Tuple[List[str], str]] = [
        (_NID_KEYWORDS, "National ID"),
        (_PASSPORT_KEYWORDS, "Passport"),
        (_DRIVING_LICENSE_KEYWORDS, "Driving License"),
        (_BIRTH_CERT_KEYWORDS, "Birth Certificate"),
        (_EDUCATION_CERT_KEYWORDS, "Educational Certificate"),
    ]

    for keywords, doc_type in checks:
        for kw in keywords:
            if kw.lower() in lc_text:
                return doc_type

    return None


# ---------------------------------------------------------------------------
# Field extractors
# ---------------------------------------------------------------------------


def _extract_document_number(
    full_text: str,
    doc_type: Optional[str],
) -> Optional[str]:
    """
    Extract the primary document identifier based on the detected document type.

    Args:
        full_text: All OCR text joined with spaces.
        doc_type:  Canonical document type (or None).

    Returns:
        Cleaned document number string, or ``None``.
    """
    patterns: Dict[Optional[str], re.Pattern] = {
        "National ID": _NID_NUMBER_RE,
        "Passport": _PASSPORT_NUMBER_RE,
        "Driving License": _DL_NUMBER_RE,
        "Birth Certificate": _BIRTH_REG_RE,
        "Educational Certificate": _CERT_NUMBER_RE,
    }

    if doc_type and doc_type in patterns:
        match = patterns[doc_type].search(full_text)
        if match:
            return _clean_number(match.group(1))

    # Fallback: try all patterns in order
    for pattern in patterns.values():
        match = pattern.search(full_text)
        if match:
            return _clean_number(match.group(1))

    return None


def _extract_owner_name(lines: List[str]) -> Optional[str]:
    """
    Extract the owner's full name, preferring English over Bangla.

    Strategy
    --------
    1. Search each line for English capitalised-word sequences.
    2. Skip lines that are clearly label lines (contain trigger words such as
       "Father", "Mother", "Date", …).
    3. If no English name is found, fall back to the longest Bangla sequence.

    Args:
        lines: OCR output split into individual text lines.

    Returns:
        Normalised name string, or ``None``.
    """
    english_candidates: List[str] = []
    bangla_candidates: List[str] = []

    for line in lines:
        line_lc = line.lower()

        # Skip label lines
        if any(label in line_lc for label in _NAME_LABEL_KEYWORDS):
            # Still try to extract the value *after* the label
            # e.g. "Name: MD. RIMON ISLAM"
            colon_pos = line.find(":")
            if colon_pos != -1:
                line = line[colon_pos + 1:]

        # English names
        for match in _ENGLISH_NAME_RE.finditer(line):
            candidate = _normalise_english(match.group(1))
            if len(candidate) >= 5:  # minimum plausible name length
                english_candidates.append(candidate)

        # Bangla names
        for match in _BANGLA_NAME_RE.finditer(line):
            candidate = _normalise_bangla(match.group(0))
            if len(candidate) >= 4:
                bangla_candidates.append(candidate)

    if english_candidates:
        # Return longest candidate (most complete name)
        return max(english_candidates, key=len)

    if bangla_candidates:
        return max(bangla_candidates, key=len)

    return None


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


def _validate_fields(
    doc_type: Optional[str],
    owner_name: Optional[str],
    doc_number: Optional[str],
) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """
    Validate extracted fields and set invalid values to ``None``.

    Validation rules
    ----------------
    * ``doc_type`` must be one of the five supported strings (or None).
    * ``owner_name`` must be at least 3 characters and contain at least one
      letter.
    * ``doc_number`` must be at least 5 characters and contain at least one
      digit.

    Args:
        doc_type:   Detected document type.
        owner_name: Extracted owner name.
        doc_number: Extracted document number.

    Returns:
        Tuple of (doc_type, owner_name, doc_number) with invalid values
        replaced by ``None``.
    """
    _valid_types = {
        "National ID", "Passport", "Driving License",
        "Birth Certificate", "Educational Certificate",
    }

    validated_type = doc_type if doc_type in _valid_types else None

    validated_name: Optional[str] = None
    if owner_name and len(owner_name) >= 3 and re.search(r"[A-Za-z\u0980-\u09FF]", owner_name):
        validated_name = owner_name

    validated_number: Optional[str] = None
    if doc_number and len(doc_number) >= 5 and re.search(r"\d", doc_number):
        validated_number = doc_number

    return validated_type, validated_name, validated_number


# ---------------------------------------------------------------------------
# Public OCR Engine
# ---------------------------------------------------------------------------


class OCREngine:
    """
    Document OCR engine powered by EasyOCR.

    The reader is loaded lazily on first use via the shared
    :data:`model_loader` singleton — no repeated weight loads.

    Usage::

        engine = OCREngine()
        result = await engine.extract(preprocessed_np_image)
    """

    def __init__(self) -> None:
        self._reader = None  # lazy-loaded

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _get_reader(self):  # type: ignore[return]
        """Return the EasyOCR reader, loading it if necessary."""
        if self._reader is None:
            self._reader = model_loader.get_ocr_reader()
        return self._reader

    def _run_easyocr(
        self,
        image: np.ndarray,
    ) -> Tuple[List[str], List[float], float]:
        """
        Run EasyOCR and return per-word texts, confidences and mean confidence.

        Args:
            image: Preprocessed grayscale ndarray (H, W).

        Returns:
            Tuple of (words, confidences, mean_confidence).
        """
        reader = self._get_reader()

        # EasyOCR returns list of (bbox, text, prob)
        raw_results = reader.readtext(
            image,
            detail=1,
            paragraph=False,
            batch_size=4,
            workers=0,
        )

        words: List[str] = []
        confidences: List[float] = []

        for _bbox, text, prob in raw_results:
            text = text.strip()
            if not text:
                continue
            if prob < _WORD_CONFIDENCE_THRESHOLD:
                continue
            words.append(text)
            confidences.append(float(prob))

        mean_confidence = float(np.mean(confidences)) if confidences else 0.0
        return words, confidences, mean_confidence

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def extract(self, image: np.ndarray) -> OCRResult:
        """
        Run the full OCR extraction pipeline on a pre-processed image.

        Steps
        -----
        1. Run EasyOCR inference.
        2. Check if mean confidence meets the minimum threshold.
        3. Detect document type from combined text.
        4. Extract owner name and document number.
        5. Post-process and validate all fields.
        6. Return :class:`~app.schemas.document.OCRResult`.

        Args:
            image: Preprocessed grayscale ndarray (output of
                   :func:`~app.utils.image_utils.preprocess_for_ocr`).

        Returns:
            Structured :class:`~app.schemas.document.OCRResult`.
        """
        t0 = time.perf_counter()
        logger.info("OCR inference started")

        words, _confidences, mean_confidence = self._run_easyocr(image)

        if not words:
            logger.warning("OCR completed — no text detected in image")
            return OCRResult(confidence=0.0)

        if mean_confidence < _MIN_CONFIDENCE:
            logger.warning(
                "OCR completed — confidence too low (%.2f < %.2f)",
                mean_confidence,
                _MIN_CONFIDENCE,
            )
            return OCRResult(confidence=mean_confidence)

        # Join all words for keyword search
        full_text = " ".join(words)
        # Split into logical lines (words on the same line share a y-coordinate;
        # here we use the raw word list and rely on the regex logic)
        lines = full_text.split("\n") if "\n" in full_text else [full_text]

        # Detection
        doc_type = _detect_document_type(full_text)
        logger.info("Detected document type: %s", doc_type or "UNKNOWN")

        # Extraction
        owner_name = _extract_owner_name(lines)
        doc_number = _extract_document_number(full_text, doc_type)

        # Validation
        doc_type, owner_name, doc_number = _validate_fields(doc_type, owner_name, doc_number)

        elapsed = time.perf_counter() - t0
        logger.info(
            "OCR completed in %.3fs | type=%s | name=%s | number=%s | confidence=%.2f",
            elapsed,
            doc_type,
            owner_name,
            doc_number,
            mean_confidence,
        )

        return OCRResult(
            document_type=doc_type,
            owner_name=owner_name,
            document_number=doc_number,
            confidence=mean_confidence,
        )


# ---------------------------------------------------------------------------
# Module-level singleton — import and use directly in services
# ---------------------------------------------------------------------------

ocr_engine = OCREngine()
