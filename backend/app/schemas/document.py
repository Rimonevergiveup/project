"""
Document OCR Schemas
====================
Pydantic models for the OCR pipeline input/output contracts.

Exported models
---------------
- ``OCRResult``           — core extraction result (three fields + confidence)
- ``OCRRequest``          — internal DTO carrying raw bytes into the service
- ``OCRExtractResponse``  — public API envelope returned to Flutter

Document type literals are also exported for use in other schemas.
"""

from __future__ import annotations

# NOTE: this module uses `from __future__ import annotations`, so every
# annotation is stored as a lazily-evaluated string. Any typing name used in a
# field annotation MUST therefore be imported here — otherwise Pydantic cannot
# resolve it, the model stays "not fully defined", and /openapi.json fails with
# HTTP 500 even though the application starts and the endpoints work.
# `List` was missing and is required by OCRExtractResponse.
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------------------
# Supported document type literals
# ---------------------------------------------------------------------------

DocumentTypeLiteral = Literal[
    "National ID",
    "Passport",
    "Driving License",
    "Birth Certificate",
    "Educational Certificate",
]


# ---------------------------------------------------------------------------
# Core OCR extraction result — used internally and in the API response
# ---------------------------------------------------------------------------


class OCRResult(BaseModel):
    """
    Structured OCR extraction result.

    Only these fields are sent back to the Flutter application:
      - document_type   : auto-detected category of the document
      - owner_name      : full name of the document owner (English preferred)
      - document_number : the primary identifier printed on the document
      - confidence      : mean OCR confidence across detected text (0.0 – 1.0)

    Any field that could not be reliably extracted is set to ``None``.
    The Flutter client MUST treat ``None`` fields as "user must enter manually".
    """

    document_type: Optional[str] = Field(
        default=None,
        description="Auto-detected document category",
        examples=["National ID", "Passport"],
    )
    owner_name: Optional[str] = Field(
        default=None,
        description="Full name of the document owner",
        examples=["MD. RIMON ISLAM"],
    )
    document_number: Optional[str] = Field(
        default=None,
        description="Primary identifier printed on the document",
        examples=["6910383311"],
    )
    confidence: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Mean OCR confidence (0.0 = no text found, 1.0 = perfect)",
    )

    @field_validator("confidence", mode="before")
    @classmethod
    def _clamp_confidence(cls, v: float) -> float:
        """Ensure confidence is always within [0.0, 1.0]."""
        return max(0.0, min(1.0, float(v)))


# ---------------------------------------------------------------------------
# Internal request model — carries image bytes into the service layer
# ---------------------------------------------------------------------------


class OCRRequest(BaseModel):
    """
    Internal DTO passed from the API layer to :class:`~app.services.ocr_service.OCRService`.

    ``image_bytes`` is kept as raw bytes; the service is responsible for
    decoding and pre-processing the image before handing it to the engine.
    """

    image_bytes: bytes = Field(..., description="Raw image file bytes")
    filename: str = Field(
        default="upload.jpg",
        description="Original filename (used for format validation)",
    )

    model_config = {"arbitrary_types_allowed": True}


# ---------------------------------------------------------------------------
# Public API envelope — returned by POST /api/v1/document/extract
# ---------------------------------------------------------------------------


class OCRExtractResponse(BaseModel):
    """
    Standard success envelope wrapping an :class:`OCRResult`, with graceful degradation
    support (returning partial fields instead of failing).
    """

    success: bool = Field(default=True, description="Whether the request succeeded")
    confidence: float = Field(default=0.0, description="Mean OCR confidence")
    document_type: Optional[str] = Field(default=None, description="Auto-detected document category")
    
    recognized_fields: Dict[str, Any] = Field(
        default_factory=dict,
        description="Fields that were successfully extracted (e.g. full_name, document_number)"
    )
    missing_fields: List[str] = Field(
        default_factory=list,
        description="Fields that could not be extracted or fell below confidence threshold"
    )
    warnings: List[str] = Field(
        default_factory=list,
        description="Non-fatal issues encountered during processing"
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "success": True,
                "confidence": 0.81,
                "document_type": "National ID",
                "recognized_fields": {
                    "full_name": "MD. RIMON ISLAM",
                    "document_number": "6910383311"
                },
                "missing_fields": [],
                "warnings": ["Low confidence on some text regions"]
            }
        }
    }


# ---------------------------------------------------------------------------
# Error envelope — used in OpenAPI response declarations
# ---------------------------------------------------------------------------


class OCRErrorResponse(BaseModel):
    """
    Standard error envelope shape for the OCR endpoint.

    Matches the project-wide ``APIErrorEnvelope`` contract defined in
    :mod:`app.schemas.common`.
    """

    success: bool = Field(default=False)
    message: str = Field(..., description="Error description")
    details: Optional[Any] = Field(
        default=None,
        description="Optional extended error context",
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "success": False,
                "message": "No readable text detected in the image.",
                "details": None,
            }
        }
    }


# ---------------------------------------------------------------------------
# Legacy schema stubs — kept to avoid import errors in other existing modules
# that import these names from app.schemas.document
# ---------------------------------------------------------------------------


class DocumentCreateRequest(BaseModel):
    """Stub retained for backwards compatibility with app/routers/documents.py."""

    doc_id: Optional[str] = None


class DocumentProcessResponse(BaseModel):
    """Stub retained for backwards compatibility with app/routers/documents.py."""

    status: str = "processing_queued"
    doc_id: Optional[str] = None
    message: str = ""


class DocumentSearchRequest(BaseModel):
    """Stub retained for backwards compatibility with app/routers/documents.py."""

    query: str = ""


class DocumentSearchResponse(BaseModel):
    """Stub retained for backwards compatibility with app/routers/documents.py."""

    matches: list = Field(default_factory=list)
    query_processed: bool = False
    keywords_used: list = Field(default_factory=list)
    message: str = ""
