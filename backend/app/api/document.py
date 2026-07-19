"""
Document OCR API Router
=======================
Exposes the OCR extraction endpoint consumed by the Flutter application.

Registered by :mod:`app.api.api` under the prefix ``/document``, which
(combined with the global ``/api/v1`` prefix in :mod:`app.main`) yields:

    POST /api/v1/document/extract

Workflow
--------
1. Flutter uploads a document image as ``multipart/form-data``.
2. FastAPI validates the ``UploadFile`` (content type, filename present).
3. The raw bytes are read and passed to :class:`~app.services.ocr_service.OCRService`.
4. The service validates size/extension, pre-processes the image, and runs EasyOCR.
5. The extracted :class:`~app.schemas.document.OCRResult` is wrapped in a
   success envelope and returned as JSON.

Error mapping
-------------
================================================  ========
Exception                                         HTTP code
================================================  ========
:class:`~app.services.ocr_service.EmptyImageError`          400
:class:`~app.services.ocr_service.ImageTooLargeError`       400
:class:`~app.services.ocr_service.UnsupportedFileTypeError` 422
:class:`~app.services.ocr_service.NoTextDetectedError`      404
:class:`~app.services.ocr_service.OCRServiceError`          500
Any unexpected exception                          500
================================================  ========
"""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import JSONResponse

from app.schemas.document import (
    OCRErrorResponse,
    OCRExtractResponse,
    OCRResult,
)
from app.services.ocr_service import (
    EmptyImageError,
    ImageTooLargeError,
    NoTextDetectedError,
    OCRService,
    OCRServiceError,
    UnsupportedFileTypeError,
    ocr_service as _default_ocr_service,
)

logger = logging.getLogger(__name__)

router = APIRouter()

# ---------------------------------------------------------------------------
# Dependency: OCR service injection
# ---------------------------------------------------------------------------


def get_ocr_service() -> OCRService:
    """
    Dependency provider that returns the module-level :class:`OCRService`
    singleton.

    Overridable in tests via ``app.dependency_overrides``::

        app.dependency_overrides[get_ocr_service] = lambda: MockOCRService()
    """
    return _default_ocr_service


# Shorthand type alias used in the route signature
_OCRServiceDep = Annotated[OCRService, Depends(get_ocr_service)]


# ---------------------------------------------------------------------------
# Allowed MIME types for early rejection before bytes are read
# ---------------------------------------------------------------------------

_ALLOWED_CONTENT_TYPES: frozenset[str] = frozenset(
    {
        "image/jpeg",
        "image/jpg",
        "image/png",
        "image/bmp",
        "image/webp",
        "image/tiff",
    }
)

# ---------------------------------------------------------------------------
# Helper: build standard JSON envelopes
# ---------------------------------------------------------------------------


def _success_envelope(result: OCRResult, message: str = "OCR completed") -> JSONResponse:
    """Wrap an :class:`OCRResult` in the standard success envelope with graceful degradation."""
    recognized_fields = {}
    missing_fields = []
    warnings = []

    if result.owner_name:
        recognized_fields["full_name"] = result.owner_name
    else:
        missing_fields.append("full_name")

    if result.document_number:
        recognized_fields["document_number"] = result.document_number
    else:
        missing_fields.append("document_number")

    if not result.document_type:
        warnings.append("Could not auto-detect document type")

    if result.confidence < 0.6:
        warnings.append("Low confidence on extracted text, please verify fields manually")

    if missing_fields:
        warnings.append("Some fields could not be extracted")

    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "success": True,
            "confidence": round(result.confidence, 4),
            "document_type": result.document_type,
            "recognized_fields": recognized_fields,
            "missing_fields": missing_fields,
            "warnings": warnings,
        },
    )


def _error_envelope(
    message: str,
    http_status: int,
    details: object = None,
) -> JSONResponse:
    """Return a standard error envelope JSON response."""
    return JSONResponse(
        status_code=http_status,
        content={
            "success": False,
            "message": message,
            "details": details,
        },
    )


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------


@router.post(
    "/extract",
    summary="Extract document fields via OCR",
    description=(
        "Upload a document image (JPG, JPEG, PNG) as multipart/form-data. "
        "The OCR engine auto-detects the document type and extracts the "
        "owner's name and document number. "
        "Returns the three fields required to auto-fill the Flutter form."
    ),
    response_model=OCRExtractResponse,
    responses={
        200: {
            "description": "OCR completed successfully",
            "model": OCRExtractResponse,
        },
        400: {
            "description": "Invalid or empty image / file too large",
            "model": OCRErrorResponse,
        },
        404: {
            "description": "No readable text detected in the image",
            "model": OCRErrorResponse,
        },
        422: {
            "description": "Unsupported file type",
            "model": OCRErrorResponse,
        },
        500: {
            "description": "Internal OCR processing error",
            "model": OCRErrorResponse,
        },
    },
    tags=["Document Parsing"],
)
async def extract_document(
    image: UploadFile = File(
        ...,
        description=(
            "Document image to extract fields from. "
            "Supported formats: JPG, JPEG, PNG."
        ),
    ),
    service: _OCRServiceDep = None,  # type: ignore[assignment]
) -> JSONResponse:
    """
    **POST /api/v1/document/extract**

    Extract structured information from a document image.

    - **image** *(required)*: multipart file upload (JPG / JPEG / PNG)

    **Success response** ``200``::

        {
            "success": true,
            "message": "OCR completed",
            "data": {
                "document_type": "National ID",
                "owner_name": "MD. RIMON ISLAM",
                "document_number": "6910383311",
                "confidence": 0.95
            }
        }

    Fields that could not be reliably extracted are returned as ``null``.
    The Flutter client should prompt the user to fill in ``null`` fields
    manually.
    """
    # ── 1. Validate upload presence ───────────────────────────────────
    if image is None or not image.filename:
        logger.warning("OCR extract called with no file attached")
        return _error_envelope(
            message="No image file provided. Please upload a document image.",
            http_status=status.HTTP_400_BAD_REQUEST,
        )

    filename: str = image.filename or "upload.jpg"

    # ── 2. Early MIME type check (before reading bytes) ───────────────
    content_type: str = (image.content_type or "").lower().split(";")[0].strip()
    if content_type and content_type not in _ALLOWED_CONTENT_TYPES:
        logger.warning(
            "OCR extract rejected — unsupported content-type: %s", content_type
        )
        return _error_envelope(
            message=(
                f"Unsupported file type '{content_type}'. "
                "Please upload a JPG, JPEG, or PNG image."
            ),
            http_status=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )

    # ── 3. Read file bytes ────────────────────────────────────────────
    try:
        image_bytes: bytes = await image.read()
    except Exception as exc:
        logger.exception("Failed to read uploaded file bytes")
        return _error_envelope(
            message="Failed to read the uploaded file.",
            http_status=status.HTTP_400_BAD_REQUEST,
            details=str(exc),
        )
    finally:
        await image.close()

    logger.info(
        "OCR extract request | filename=%s | size=%d bytes | content_type=%s",
        filename,
        len(image_bytes),
        content_type,
    )

    # ── 4. Delegate to the OCR service ────────────────────────────────
    try:
        result: OCRResult = await service.process_image(
            image_bytes=image_bytes,
            filename=filename,
        )

    except EmptyImageError as exc:
        logger.warning("OCR extract | empty/too-small image: %s", exc)
        return _error_envelope(
            message=str(exc),
            http_status=status.HTTP_400_BAD_REQUEST,
        )

    except ImageTooLargeError as exc:
        logger.warning("OCR extract | image too large: %s", exc)
        return _error_envelope(
            message=str(exc),
            http_status=status.HTTP_400_BAD_REQUEST,
        )

    except UnsupportedFileTypeError as exc:
        logger.warning("OCR extract | unsupported file type: %s", exc)
        return _error_envelope(
            message=str(exc),
            http_status=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )

    except NoTextDetectedError as exc:
        logger.warning("OCR extract | no text detected: %s", exc)
        return _error_envelope(
            message=str(exc),
            http_status=status.HTTP_404_NOT_FOUND,
        )

    except OCRServiceError as exc:
        logger.error("OCR extract | service error: %s", exc)
        return _error_envelope(
            message="OCR processing failed. Please try again with a clearer image.",
            http_status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            details=str(exc),
        )

    except Exception as exc:  # noqa: BLE001
        logger.exception("OCR extract | unexpected error")
        return _error_envelope(
            message="An unexpected error occurred during OCR processing.",
            http_status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            details=str(exc),
        )

    # ── 5. Return success envelope ────────────────────────────────────
    return _success_envelope(result)


# ---------------------------------------------------------------------------
# Legacy /parse endpoint — kept for backwards compatibility
# (was the previous stub in this file)
# ---------------------------------------------------------------------------


@router.post(
    "/parse",
    include_in_schema=False,  # hidden from Swagger; redirects to /extract
    deprecated=True,
)
async def parse_document_legacy(
    file: UploadFile = File(...),
    service: _OCRServiceDep = None,  # type: ignore[assignment]
) -> JSONResponse:
    """
    **Deprecated** — use ``POST /api/v1/document/extract`` instead.

    This stub is retained so any existing Flutter code hitting ``/parse``
    continues to work while the client is updated to use ``/extract``.
    """
    return await extract_document(image=file, service=service)
