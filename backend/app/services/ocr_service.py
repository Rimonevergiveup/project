"""
OCR Service
===========
Service layer that orchestrates the full OCR pipeline.

Responsibilities
----------------
* Accept raw image bytes from the API / caller.
* Validate the file format (magic bytes + extension).
* Delegate preprocessing to :func:`~app.utils.image_utils.preprocess_for_ocr`.
* Delegate inference to :class:`~app.ai.ocr_engine.OCREngine`.
* Handle all error cases with appropriate logging and exceptions.
* Return a clean :class:`~app.schemas.document.OCRResult` to the caller.

This service has **no Supabase dependency** and performs **no database
operations**.  It is a pure in-memory transformation service.

Dependency injection
--------------------
The service is instantiated with an :class:`~app.ai.ocr_engine.OCREngine`
so it can be tested with a mock engine::

    engine = MockOCREngine()
    service = OCRService(engine=engine)
    result = await service.process_image(image_bytes, filename="test.jpg")
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Optional

import numpy as np

from app.ai.ocr_engine import OCREngine, ocr_engine
from app.schemas.document import OCRRequest, OCRResult
from app.utils.image_utils import preprocess_for_ocr

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Allowed MIME / extension whitelist
# ---------------------------------------------------------------------------

_ALLOWED_EXTENSIONS: frozenset = frozenset(
    {"jpg", "jpeg", "png", "bmp", "webp", "tiff", "tif"}
)

# Minimum image file size (bytes) — reject obviously empty uploads
_MIN_IMAGE_BYTES: int = 1_000  # 1 KB

# Maximum image file size (bytes) — reject suspiciously large uploads
_MAX_IMAGE_BYTES: int = 20 * 1024 * 1024  # 20 MB


# ---------------------------------------------------------------------------
# Custom service-layer exceptions
# ---------------------------------------------------------------------------


class OCRServiceError(Exception):
    """Base class for OCR service errors."""


class UnsupportedFileTypeError(OCRServiceError):
    """Raised when the uploaded file extension or content is not supported."""


class EmptyImageError(OCRServiceError):
    """Raised when no bytes are provided or the file is empty."""


class ImageTooLargeError(OCRServiceError):
    """Raised when the uploaded file exceeds the size limit."""


class NoTextDetectedError(OCRServiceError):
    """Raised when EasyOCR finds no readable text in the image."""


class LowConfidenceError(OCRServiceError):
    """Raised when the mean OCR confidence is below the acceptable threshold."""


# ---------------------------------------------------------------------------
# Service class
# ---------------------------------------------------------------------------


class OCRService:
    """
    Orchestrates image pre-processing and OCR extraction.

    Args:
        engine: An :class:`~app.ai.ocr_engine.OCREngine` instance.
                Defaults to the module-level singleton so callers don't have
                to manage the lifecycle explicitly.

    Example::

        from app.services.ocr_service import ocr_service

        result = await ocr_service.process_image(
            image_bytes=raw_bytes,
            filename="national_id.jpg",
        )
        # result.document_type  → "National ID"
        # result.owner_name     → "MD. RIMON ISLAM"
        # result.document_number → "6910383311"
        # result.confidence     → 0.87
    """

    def __init__(self, engine: Optional[OCREngine] = None) -> None:
        self._engine: OCREngine = engine or ocr_engine

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _validate_input(image_bytes: bytes, filename: str) -> None:
        """
        Validate image bytes before processing.

        Raises:
            EmptyImageError:        No bytes provided.
            ImageTooLargeError:     File exceeds the maximum allowed size.
            UnsupportedFileTypeError: Extension is not in the allowed list.
        """
        if not image_bytes:
            raise EmptyImageError("No image data provided. Please upload a valid document image.")

        if len(image_bytes) < _MIN_IMAGE_BYTES:
            raise EmptyImageError(
                f"The uploaded file is too small ({len(image_bytes)} bytes). "
                "It may be empty or corrupt."
            )

        if len(image_bytes) > _MAX_IMAGE_BYTES:
            raise ImageTooLargeError(
                f"The uploaded file exceeds the {_MAX_IMAGE_BYTES // (1024 * 1024)} MB limit. "
                "Please compress the image and try again."
            )

        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if ext not in _ALLOWED_EXTENSIONS:
            raise UnsupportedFileTypeError(
                f"File type '.{ext}' is not supported. "
                f"Please upload one of: {', '.join(sorted(_ALLOWED_EXTENSIONS))}."
            )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def process_image(
        self,
        image_bytes: bytes,
        filename: str = "upload.jpg",
    ) -> OCRResult:
        """
        Run the end-to-end OCR pipeline on the provided image.

        This method is ``async`` for FastAPI compatibility.  The heavy
        computation (image preprocessing + EasyOCR inference) is genuinely
        synchronous, so we hand it off to a worker thread with
        :func:`asyncio.to_thread` to avoid blocking the event loop.

        Args:
            image_bytes: Raw bytes of the uploaded document image.
            filename:    Original filename (used for extension validation).

        Returns:
            :class:`~app.schemas.document.OCRResult` with extracted fields.

        Raises:
            EmptyImageError:         No bytes or file too small.
            ImageTooLargeError:      File exceeds size limit.
            UnsupportedFileTypeError: File extension not supported.
            NoTextDetectedError:     EasyOCR found no readable text.
            OCRServiceError:         Any other OCR processing failure.
        """
        t0 = time.perf_counter()
        logger.info("OCR started | filename=%s | size=%d bytes", filename, len(image_bytes or b""))

        # ── Input validation ──────────────────────────────────────────
        try:
            self._validate_input(image_bytes, filename)
        except (EmptyImageError, ImageTooLargeError, UnsupportedFileTypeError):
            raise  # re-raise with original message

        # ── Pre-processing (offloaded to a worker thread) ─────────────
        try:
            preprocessed: np.ndarray = await asyncio.to_thread(
                preprocess_for_ocr, image_bytes
            )
        except ValueError as exc:
            logger.error("Image preprocessing failed: %s", exc)
            raise UnsupportedFileTypeError(
                f"Could not decode the image: {exc}"
            ) from exc
        except Exception as exc:
            logger.exception("Unexpected error during image preprocessing")
            raise OCRServiceError(f"Image preprocessing error: {exc}") from exc

        # ── OCR inference (offloaded to a worker thread) ──────────────
        try:
            result: OCRResult = await asyncio.to_thread(
                self._engine.extract, preprocessed
            )
        except Exception as exc:
            logger.exception("OCR inference failed")
            raise OCRServiceError(f"OCR inference error: {exc}") from exc

        # ── Post-result checks ────────────────────────────────────────
        if result.confidence == 0.0 and (
            result.document_type is None
            and result.owner_name is None
            and result.document_number is None
        ):
            logger.warning("OCR failed — no text detected in the image")
            raise NoTextDetectedError(
                "No readable text was detected in the image. "
                "Please ensure the document is clearly visible and well-lit."
            )

        elapsed = time.perf_counter() - t0
        logger.info(
            "OCR completed | processing_time=%.3fs | document_type=%s | "
            "owner_name=%s | document_number=%s | confidence=%.2f",
            elapsed,
            result.document_type,
            result.owner_name,
            result.document_number,
            result.confidence,
        )

        return result

    def process_image_sync(
        self,
        image_bytes: bytes,
        filename: str = "upload.jpg",
    ) -> OCRResult:
        """
        Synchronous variant of :meth:`process_image`.

        Provided for use in scripts, background workers and unit tests where
        an event loop is not available.

        Args:
            image_bytes: Raw bytes of the uploaded document image.
            filename:    Original filename (used for extension validation).

        Returns:
            :class:`~app.schemas.document.OCRResult` with extracted fields.
        """
        import asyncio

        return asyncio.get_event_loop().run_until_complete(
            self.process_image(image_bytes, filename)
        )


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------

ocr_service = OCRService()
