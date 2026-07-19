"""
Unit Tests — OCR Module
========================
Tests cover all five document types specified in the requirements:

  1. National ID (Bangladesh)
  2. Passport
  3. Driving License
  4. Birth Certificate
  5. Educational Certificate

Architecture
------------
* EasyOCR is **mocked** — tests never call the real model.
  This keeps tests fast, offline, and deterministic.
* The OCREngine is initialised with the mock reader injected.
* OCRService is initialised with the mock engine.
* Image preprocessing functions are tested with synthetic NumPy arrays.

Running
-------
From the ``backend/`` directory::

    pytest tests/test_ocr.py -v

Or with coverage::

    pytest tests/test_ocr.py -v --tb=short
"""

from __future__ import annotations

import io
from typing import Any, Dict, List, Optional, Tuple
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

# ---------------------------------------------------------------------------
# Helpers — fake image bytes (valid JPEG header)
# ---------------------------------------------------------------------------

def _make_fake_jpeg(width: int = 800, height: int = 600) -> bytes:
    """
    Generate valid JPEG bytes using OpenCV so that cv2.imdecode succeeds.
    Uses a larger image so it exceeds the minimum file-size threshold.
    """
    import cv2

    # Add random noise so JPEG compression doesn't compress too aggressively
    rng = np.random.default_rng(seed=42)
    img = (rng.random((height, width, 3)) * 255).astype(np.uint8)
    _, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 95])
    return buf.tobytes()


def _make_fake_png() -> bytes:
    """Generate valid PNG bytes large enough to pass the size check."""
    import cv2

    rng = np.random.default_rng(seed=7)
    img = (rng.random((600, 800, 3)) * 255).astype(np.uint8)
    _, buf = cv2.imencode(".png", img)
    return buf.tobytes()


# ---------------------------------------------------------------------------
# EasyOCR mock factory
# ---------------------------------------------------------------------------


def _make_mock_reader(words: List[Tuple[str, float]]):
    """
    Create a mock EasyOCR reader whose ``readtext`` returns the supplied words.

    Args:
        words: List of ``(text, confidence)`` pairs.

    Returns:
        MagicMock with a ``readtext`` method.
    """
    mock = MagicMock()
    # EasyOCR readtext returns list of (bbox, text, prob)
    fake_bbox = [[0, 0], [10, 0], [10, 10], [0, 10]]
    mock.readtext.return_value = [(fake_bbox, text, prob) for text, prob in words]
    return mock


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def fake_jpeg() -> bytes:
    return _make_fake_jpeg()


@pytest.fixture()
def fake_png() -> bytes:
    return _make_fake_png()


# ---------------------------------------------------------------------------
# Tests: image_utils preprocessing
# ---------------------------------------------------------------------------


class TestImageUtils:
    """Verify preprocessing functions don't crash and return correct types."""

    def test_decode_image_jpeg(self, fake_jpeg: bytes) -> None:
        from app.utils.image_utils import decode_image

        img = decode_image(fake_jpeg)
        assert isinstance(img, np.ndarray)
        assert img.ndim == 3  # BGR

    def test_decode_image_invalid_bytes_raises(self) -> None:
        from app.utils.image_utils import decode_image

        with pytest.raises(ValueError, match="Could not decode"):
            decode_image(b"not an image")

    def test_to_grayscale(self, fake_jpeg: bytes) -> None:
        from app.utils.image_utils import decode_image, to_grayscale

        img = decode_image(fake_jpeg)
        gray = to_grayscale(img)
        assert gray.ndim == 2  # H × W only

    def test_to_grayscale_already_gray(self, fake_jpeg: bytes) -> None:
        from app.utils.image_utils import decode_image, to_grayscale

        img = decode_image(fake_jpeg)
        import cv2

        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        result = to_grayscale(gray)
        assert result.ndim == 2

    def test_resize_image_downscale(self) -> None:
        from app.utils.image_utils import resize_image

        large = np.zeros((3000, 4000, 3), dtype=np.uint8)
        small = resize_image(large, max_width=1600, max_height=1200)
        h, w = small.shape[:2]
        assert w <= 1600
        assert h <= 1200

    def test_remove_noise_returns_same_shape(self, fake_jpeg: bytes) -> None:
        from app.utils.image_utils import decode_image, remove_noise, to_grayscale

        img = to_grayscale(decode_image(fake_jpeg))
        denoised = remove_noise(img)
        assert denoised.shape == img.shape

    def test_enhance_contrast_returns_same_shape(self, fake_jpeg: bytes) -> None:
        from app.utils.image_utils import decode_image, enhance_contrast, to_grayscale

        img = to_grayscale(decode_image(fake_jpeg))
        enhanced = enhance_contrast(img)
        assert enhanced.shape == img.shape

    def test_adaptive_threshold_is_binary(self, fake_jpeg: bytes) -> None:
        from app.utils.image_utils import (
            adaptive_threshold,
            decode_image,
            to_grayscale,
        )

        img = to_grayscale(decode_image(fake_jpeg))
        binary = adaptive_threshold(img)
        unique_values = np.unique(binary)
        assert set(unique_values).issubset({0, 255})

    def test_deskew_returns_same_shape(self, fake_jpeg: bytes) -> None:
        from app.utils.image_utils import decode_image, deskew, to_grayscale

        img = to_grayscale(decode_image(fake_jpeg))
        deskewed = deskew(img)
        assert deskewed.shape == img.shape

    def test_sharpen_returns_same_shape(self, fake_jpeg: bytes) -> None:
        from app.utils.image_utils import decode_image, sharpen, to_grayscale

        img = to_grayscale(decode_image(fake_jpeg))
        sharpened = sharpen(img)
        assert sharpened.shape == img.shape

    def test_correct_rotation_returns_ndarray(self, fake_jpeg: bytes) -> None:
        from app.utils.image_utils import correct_rotation, decode_image, to_grayscale

        img = to_grayscale(decode_image(fake_jpeg))
        rotated = correct_rotation(img)
        assert isinstance(rotated, np.ndarray)

    def test_preprocess_for_ocr_pipeline(self, fake_jpeg: bytes) -> None:
        from app.utils.image_utils import preprocess_for_ocr

        result = preprocess_for_ocr(fake_jpeg)
        assert isinstance(result, np.ndarray)
        assert result.ndim == 2  # grayscale output

    def test_preprocess_for_ocr_invalid_bytes(self) -> None:
        from app.utils.image_utils import preprocess_for_ocr

        with pytest.raises(ValueError):
            preprocess_for_ocr(b"\x00\x01\x02")

    def test_encode_to_bytes(self, fake_jpeg: bytes) -> None:
        from app.utils.image_utils import decode_image, encode_to_bytes, to_grayscale

        img = to_grayscale(decode_image(fake_jpeg))
        encoded = encode_to_bytes(img)
        assert isinstance(encoded, bytes)
        assert len(encoded) > 100


# ---------------------------------------------------------------------------
# Tests: OCR engine — document-type detection
# ---------------------------------------------------------------------------


class TestOCREngineDocumentTypeDetection:
    """Verify that keyword-based document-type detection works correctly."""

    def _make_engine_with_words(self, words: List[Tuple[str, float]]) -> Any:
        from app.ai.ocr_engine import OCREngine

        engine = OCREngine()
        engine._reader = _make_mock_reader(words)
        return engine

    def _preprocess_blank(self) -> np.ndarray:
        """Return a blank grayscale ndarray (no actual OCR needed)."""
        return np.ones((100, 200), dtype=np.uint8) * 128

    # --- National ID ---

    def test_detect_national_id_english_keyword(self) -> None:
        engine = self._make_engine_with_words([
            ("National", 0.95),
            ("ID", 0.95),
            ("Card", 0.90),
            ("MD.", 0.88),
            ("RIMON", 0.92),
            ("ISLAM", 0.91),
            ("6910383311", 0.93),
        ])
        result = engine.extract(self._preprocess_blank())
        assert result.document_type == "National ID"

    def test_detect_national_id_bangla_keyword(self) -> None:
        engine = self._make_engine_with_words([
            ("জাতীয় পরিচয় পত্র", 0.90),
            ("MD. RIMON ISLAM", 0.88),
            ("6910383311", 0.92),
        ])
        result = engine.extract(self._preprocess_blank())
        assert result.document_type == "National ID"

    def test_national_id_owner_name(self) -> None:
        engine = self._make_engine_with_words([
            ("National ID", 0.95),
            ("MD. RIMON ISLAM", 0.92),
            ("6910383311", 0.93),
        ])
        result = engine.extract(self._preprocess_blank())
        assert result.owner_name is not None
        assert "RIMON" in result.owner_name

    def test_national_id_document_number_10digit(self) -> None:
        engine = self._make_engine_with_words([
            ("National ID", 0.95),
            ("MD. RIMON ISLAM", 0.92),
            ("6910383311", 0.93),
        ])
        result = engine.extract(self._preprocess_blank())
        assert result.document_number == "6910383311"

    def test_national_id_document_number_13digit(self) -> None:
        engine = self._make_engine_with_words([
            ("National ID", 0.95),
            ("FARIDA BEGUM", 0.91),
            ("1234567890123", 0.93),
        ])
        result = engine.extract(self._preprocess_blank())
        assert result.document_number == "1234567890123"

    # --- Passport ---

    def test_detect_passport(self) -> None:
        engine = self._make_engine_with_words([
            ("PASSPORT", 0.97),
            ("REPUBLIC OF BANGLADESH", 0.95),
            ("JOHN DOE", 0.90),
            ("A12345678", 0.94),
        ])
        result = engine.extract(self._preprocess_blank())
        assert result.document_type == "Passport"

    def test_passport_document_number(self) -> None:
        engine = self._make_engine_with_words([
            ("PASSPORT", 0.97),
            ("MD. RIMON ISLAM", 0.90),
            ("A12345678", 0.94),
        ])
        result = engine.extract(self._preprocess_blank())
        assert result.document_number == "A12345678"

    def test_passport_confidence_populated(self) -> None:
        engine = self._make_engine_with_words([
            ("PASSPORT", 0.97),
            ("JOHN DOE", 0.90),
            ("B87654321", 0.94),
        ])
        result = engine.extract(self._preprocess_blank())
        assert 0.0 < result.confidence <= 1.0

    # --- Driving License ---

    def test_detect_driving_license(self) -> None:
        engine = self._make_engine_with_words([
            ("DRIVING", 0.93),
            ("LICENCE", 0.93),
            ("BRTA", 0.90),
            ("KARIM HOSSAIN", 0.88),
            ("1234567890", 0.91),
        ])
        result = engine.extract(self._preprocess_blank())
        assert result.document_type == "Driving License"

    def test_driving_license_owner_name(self) -> None:
        engine = self._make_engine_with_words([
            ("Driving License", 0.94),
            ("KARIM HOSSAIN", 0.88),
            ("1234567890", 0.91),
        ])
        result = engine.extract(self._preprocess_blank())
        assert result.owner_name is not None

    # --- Birth Certificate ---

    def test_detect_birth_certificate_english(self) -> None:
        engine = self._make_engine_with_words([
            ("Birth", 0.92),
            ("Certificate", 0.91),
            ("AMINA KHATUN", 0.88),
            ("12345678901234567", 0.93),
        ])
        result = engine.extract(self._preprocess_blank())
        assert result.document_type == "Birth Certificate"

    def test_detect_birth_certificate_bangla(self) -> None:
        engine = self._make_engine_with_words([
            ("জন্ম নিবন্ধন", 0.90),
            ("AMINA KHATUN", 0.87),
            ("12345678901234567", 0.92),
        ])
        result = engine.extract(self._preprocess_blank())
        assert result.document_type == "Birth Certificate"

    def test_birth_certificate_number_17digit(self) -> None:
        engine = self._make_engine_with_words([
            ("Birth Certificate", 0.92),
            ("AMINA KHATUN", 0.88),
            ("19991231654321098", 0.93),
        ])
        result = engine.extract(self._preprocess_blank())
        assert result.document_number == "19991231654321098"

    # --- Educational Certificate ---

    def test_detect_educational_certificate_ssc(self) -> None:
        engine = self._make_engine_with_words([
            ("SSC", 0.94),
            ("Certificate", 0.92),
            ("Board of Education", 0.90),
            ("SALMA AKTER", 0.88),
            ("2023123456", 0.91),
        ])
        result = engine.extract(self._preprocess_blank())
        assert result.document_type == "Educational Certificate"

    def test_detect_educational_certificate_hsc(self) -> None:
        engine = self._make_engine_with_words([
            ("HSC", 0.94),
            ("Certificate", 0.92),
            ("TARIQ HASAN", 0.88),
            ("2022098765", 0.91),
        ])
        result = engine.extract(self._preprocess_blank())
        assert result.document_type == "Educational Certificate"

    def test_detect_educational_certificate_university(self) -> None:
        engine = self._make_engine_with_words([
            ("University", 0.93),
            ("of Dhaka", 0.91),
            ("Certificate", 0.90),
            ("DR KHALED MAHMUD", 0.87),
            ("BSC2019045", 0.89),
        ])
        result = engine.extract(self._preprocess_blank())
        assert result.document_type == "Educational Certificate"

    # --- Confidence edge cases ---

    def test_low_confidence_returns_none_fields(self) -> None:
        """Mean confidence below threshold should yield None fields."""
        engine = self._make_engine_with_words([
            ("National", 0.10),  # all below threshold
            ("ID", 0.12),
        ])
        # All words are below the per-word threshold so no words are accepted
        result = engine.extract(self._preprocess_blank())
        assert result.document_type is None
        assert result.owner_name is None
        assert result.document_number is None

    def test_no_words_returns_zero_confidence(self) -> None:
        engine = self._make_engine_with_words([])
        result = engine.extract(self._preprocess_blank())
        assert result.confidence == 0.0


# ---------------------------------------------------------------------------
# Tests: schemas
# ---------------------------------------------------------------------------


class TestOCRResultSchema:
    """Verify Pydantic model behaviour."""

    def test_valid_result(self) -> None:
        from app.schemas.document import OCRResult

        r = OCRResult(
            document_type="National ID",
            owner_name="MD. RIMON ISLAM",
            document_number="6910383311",
            confidence=0.96,
        )
        assert r.document_type == "National ID"
        assert r.confidence == pytest.approx(0.96)

    def test_none_fields_allowed(self) -> None:
        from app.schemas.document import OCRResult

        r = OCRResult(confidence=0.3)
        assert r.document_type is None
        assert r.owner_name is None
        assert r.document_number is None

    def test_confidence_clamped_above_one(self) -> None:
        from app.schemas.document import OCRResult

        r = OCRResult(confidence=1.5)
        assert r.confidence == pytest.approx(1.0)

    def test_confidence_clamped_below_zero(self) -> None:
        from app.schemas.document import OCRResult

        r = OCRResult(confidence=-0.5)
        assert r.confidence == pytest.approx(0.0)

    def test_json_output_keys(self) -> None:
        from app.schemas.document import OCRResult

        r = OCRResult(
            document_type="Passport",
            owner_name="JOHN DOE",
            document_number="A12345678",
            confidence=0.9,
        )
        data = r.model_dump()
        assert set(data.keys()) == {
            "document_type", "owner_name", "document_number", "confidence"
        }


# ---------------------------------------------------------------------------
# Tests: OCR service — error handling
# ---------------------------------------------------------------------------


class TestOCRService:
    """Verify the service layer error handling without hitting real OCR."""

    def _make_service(self, words: Optional[List[Tuple[str, float]]] = None) -> Any:
        from app.ai.ocr_engine import OCREngine
        from app.services.ocr_service import OCRService

        if words is None:
            words = [
                ("National ID", 0.95),
                ("MD. RIMON ISLAM", 0.92),
                ("6910383311", 0.93),
            ]

        engine = OCREngine()
        engine._reader = _make_mock_reader(words)
        return OCRService(engine=engine)

    def _run(self, coro):
        """Run a coroutine synchronously — compatible with any pytest version."""
        import asyncio
        return asyncio.run(coro)

    def test_process_image_national_id(self, fake_jpeg: bytes) -> None:
        service = self._make_service([
            ("National ID", 0.95),
            ("MD. RIMON ISLAM", 0.92),
            ("6910383311", 0.93),
        ])
        result = self._run(service.process_image(fake_jpeg, filename="nid.jpg"))
        assert result.document_type == "National ID"

    def test_process_image_passport(self, fake_jpeg: bytes) -> None:
        service = self._make_service([
            ("PASSPORT", 0.97),
            ("JOHN DOE", 0.91),
            ("A12345678", 0.94),
        ])
        result = self._run(service.process_image(fake_jpeg, filename="passport.jpg"))
        assert result.document_type == "Passport"

    def test_process_image_driving_license(self, fake_jpeg: bytes) -> None:
        service = self._make_service([
            ("Driving Licence", 0.93),
            ("KARIM HOSSAIN", 0.88),
            ("1234567890", 0.91),
        ])
        result = self._run(service.process_image(fake_jpeg, filename="dl.jpg"))
        assert result.document_type == "Driving License"

    def test_process_image_birth_certificate(self, fake_jpeg: bytes) -> None:
        service = self._make_service([
            ("Birth Certificate", 0.92),
            ("AMINA KHATUN", 0.88),
            ("12345678901234567", 0.93),
        ])
        result = self._run(service.process_image(fake_jpeg, filename="birth.jpg"))
        assert result.document_type == "Birth Certificate"

    def test_process_image_educational_certificate(self, fake_jpeg: bytes) -> None:
        service = self._make_service([
            ("SSC Certificate", 0.93),
            ("Board of Education", 0.91),
            ("SALMA AKTER", 0.88),
            ("2023123456", 0.90),
        ])
        result = self._run(service.process_image(fake_jpeg, filename="ssc.jpg"))
        assert result.document_type == "Educational Certificate"

    def test_empty_bytes_raises_error(self) -> None:
        from app.services.ocr_service import EmptyImageError, OCRService

        service = OCRService()
        with pytest.raises(EmptyImageError):
            self._run(service.process_image(b"", filename="test.jpg"))

    def test_unsupported_extension_raises_error(self, fake_jpeg: bytes) -> None:
        from app.services.ocr_service import OCRService, UnsupportedFileTypeError

        service = OCRService()
        with pytest.raises(UnsupportedFileTypeError):
            self._run(service.process_image(fake_jpeg, filename="document.pdf"))

    def test_too_large_raises_error(self) -> None:
        from app.services.ocr_service import ImageTooLargeError, OCRService

        service = OCRService()
        large_bytes = b"\xff\xd8\xff" + b"X" * (21 * 1024 * 1024)  # 21 MB
        with pytest.raises(ImageTooLargeError):
            self._run(service.process_image(large_bytes, filename="big.jpg"))

    def test_invalid_image_bytes_raises_unsupported(self) -> None:
        from app.services.ocr_service import OCRService, UnsupportedFileTypeError

        service = OCRService()
        # 2 KB of garbage data — valid size, valid extension, invalid image
        garbage = b"\x00\x01\x02\x03" * 512
        with pytest.raises(UnsupportedFileTypeError):
            self._run(service.process_image(garbage, filename="test.jpg"))

    def test_png_accepted(self, fake_png: bytes) -> None:
        service = self._make_service([
            ("National ID", 0.95),
            ("MD. RIMON ISLAM", 0.92),
            ("6910383311", 0.93),
        ])
        result = self._run(service.process_image(fake_png, filename="doc.png"))
        assert result is not None

    def test_result_has_all_required_keys(self, fake_jpeg: bytes) -> None:
        """Ensure the returned OCRResult always carries the four required fields."""
        service = self._make_service([
            ("Passport", 0.97),
            ("JANE DOE", 0.91),
            ("B99887766", 0.94),
        ])
        result = self._run(service.process_image(fake_jpeg, filename="pp.jpg"))
        data = result.model_dump()
        for key in ("document_type", "owner_name", "document_number", "confidence"):
            assert key in data

    def test_confidence_within_bounds(self, fake_jpeg: bytes) -> None:
        service = self._make_service([
            ("National ID", 0.80),
            ("RIMON", 0.85),
            ("6910383311", 0.90),
        ])
        result = self._run(service.process_image(fake_jpeg, filename="nid.jpg"))
        assert 0.0 <= result.confidence <= 1.0


