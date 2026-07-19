"""
Common and Shared Schemas
=========================
Project-wide Pydantic envelope models used by all API endpoints.

Additions
---------
- ``MatchCandidateItem``    — single match result entry (used in MatchResponse)
- ``MatchPersonRequest``    — request body for POST /api/v1/match/person
- ``MatchPersonResponse``   — success envelope for the matching endpoint
- ``MatchErrorResponse``    — error envelope for the matching endpoint
"""
from __future__ import annotations

from typing import Any, List, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Generic project-wide envelopes
# ---------------------------------------------------------------------------


class APIEnvelope(BaseModel):
    """
    Standard successful API response envelope schema wrapper.
    """

    success: bool = True
    message: str = "Success"
    data: Optional[Any] = None


class APIErrorEnvelope(BaseModel):
    """
    Standard failed API response envelope schema wrapper.
    """

    success: bool = False
    message: str
    details: Optional[Any] = None


# ---------------------------------------------------------------------------
# Matching endpoint schemas
# ---------------------------------------------------------------------------


class MatchPersonRequest(BaseModel):
    """
    Request body for ``POST /api/v1/match/person``.

    Attributes
    ----------
    found_person_id:
        UUID of the found-person post stored in Supabase.
        The service will load this record and compare it against all active
        lost-person records.
    top_n:
        Maximum number of top matches to return.  Defaults to 5.
    min_score:
        Minimum final score (0–100) for a result to be included.
        Defaults to 0.0 (all matches returned).
    """

    found_person_id: str = Field(
        ...,
        description="UUID of the found-person post",
        examples=["3fa85f64-5717-4562-b3fc-2c963f66afa6"],
    )
    top_n: int = Field(
        default=5,
        ge=1,
        le=50,
        description="Maximum number of top matches to return",
    )
    min_score: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Minimum final score (0–100) for inclusion",
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "found_person_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
                "top_n": 5,
                "min_score": 0.0,
            }
        }
    }


class MatchCandidateItem(BaseModel):
    """
    A single match candidate returned in the response list.

    All score fields are percentages (0.0–100.0).

    Attributes
    ----------
    lost_person_id:
        UUID of the matching lost-person post.
    score:
        Weighted composite final score (0–100).
    match_level:
        Human-readable quality label:
        ``"Excellent Match"``, ``"High Match"``, ``"Possible Match"``,
        ``"Weak Match"``, or ``"No Match"``.
    face_similarity:
        Face-embedding cosine similarity, as a percentage.
    description_similarity:
        Description semantic similarity, as a percentage.
    location_similarity:
        Location overlap score, as a percentage.
    age_similarity:
        Age proximity score, as a percentage.
    gender_similarity:
        Gender match score, as a percentage.
    """

    lost_person_id: str = Field(
        ...,
        description="UUID of the matching lost-person post",
    )
    score: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        description="Weighted composite final score (0–100)",
    )
    match_level: str = Field(
        ...,
        description="Human-readable quality label",
        examples=["Excellent Match", "High Match", "Possible Match"],
    )
    face_similarity: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Face-embedding similarity (%)",
    )
    description_similarity: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Description semantic similarity (%)",
    )
    location_similarity: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Location overlap score (%)",
    )
    age_similarity: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Age proximity score (%)",
    )
    gender_similarity: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Gender match score (%)",
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "lost_person_id": "123e4567-e89b-12d3-a456-426614174000",
                "score": 94.3,
                "match_level": "Excellent Match",
                "face_similarity": 96.4,
                "description_similarity": 90.1,
                "location_similarity": 100.0,
                "age_similarity": 80.0,
                "gender_similarity": 100.0,
            }
        }
    }


class MatchPersonResponse(BaseModel):
    """
    Success envelope for ``POST /api/v1/match/person``.

    Shape::

        {
            "success": true,
            "matches": [
                {
                    "lost_person_id": "...",
                    "score": 94.3,
                    "match_level": "Excellent Match",
                    ...
                }
            ]
        }
    """

    success: bool = Field(default=True)
    matches: List[MatchCandidateItem] = Field(
        default_factory=list,
        description="Top matching lost-person candidates, sorted descending by score",
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "success": True,
                "matches": [
                    {
                        "lost_person_id": "123e4567-e89b-12d3-a456-426614174000",
                        "score": 94.3,
                        "match_level": "Excellent Match",
                        "face_similarity": 96.4,
                        "description_similarity": 90.1,
                        "location_similarity": 100.0,
                        "age_similarity": 80.0,
                        "gender_similarity": 100.0,
                    }
                ],
            }
        }
    }


class MatchErrorResponse(BaseModel):
    """Error envelope for the matching endpoint."""

    success: bool = Field(default=False)
    message: str = Field(..., description="Error description")
    details: Optional[Any] = Field(default=None)
