"""
Image Pre-processing Utilities
===============================
All image manipulation needed by the OCR pipeline lives here.

Every function accepts a NumPy ``ndarray`` (BGR, as loaded by OpenCV) and
returns a transformed ``ndarray`` so they can be freely composed.

The ``preprocess_for_ocr`` convenience wrapper chains the individual steps in
the recommended order for document images.
"""

from __future__ import annotations

import logging
import math
from typing import Optional, Tuple

import cv2
import numpy as np

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Individual preprocessing steps
# ---------------------------------------------------------------------------


def decode_image(image_bytes: bytes) -> np.ndarray:
    """
    Decode raw bytes → OpenCV BGR ndarray.

    Args:
        image_bytes: Raw image file content (JPEG / PNG / BMP / WebP …).

    Returns:
        BGR image as ``np.ndarray``.

    Raises:
        ValueError: If the bytes cannot be decoded as an image.
    """
    buf = np.frombuffer(image_bytes, dtype=np.uint8)
    img = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(
            "Could not decode image bytes. "
            "Ensure the file is a valid JPEG/PNG/BMP/WebP image."
        )
    return img


def resize_image(
    image: np.ndarray,
    max_width: int = 1600,
    max_height: int = 1200,
) -> np.ndarray:
    """
    Resize *down* to a maximum bounding box while preserving aspect ratio.

    Very small images are scaled *up* to ``min(max_width, max_height)`` so
    EasyOCR has enough resolution to recognise characters.

    Args:
        image:      BGR or grayscale ndarray.
        max_width:  Maximum pixel width after resize.
        max_height: Maximum pixel height after resize.

    Returns:
        Resized ndarray.
    """
    h, w = image.shape[:2]

    # Scale-up tiny images
    if w < 400 or h < 300:
        scale = max(400 / w, 300 / h)
        new_w, new_h = int(w * scale), int(h * scale)
        image = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_CUBIC)
        h, w = new_h, new_w

    scale = min(max_width / w, max_height / h, 1.0)  # never upscale in this branch
    if scale < 1.0:
        new_w = int(w * scale)
        new_h = int(h * scale)
        image = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_AREA)

    return image


def to_grayscale(image: np.ndarray) -> np.ndarray:
    """
    Convert BGR image to grayscale.

    If the image is already single-channel the input is returned unchanged.

    Args:
        image: BGR ndarray.

    Returns:
        Grayscale (H, W) ndarray.
    """
    if len(image.shape) == 2:
        return image  # already grayscale
    return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)


def remove_noise(image: np.ndarray) -> np.ndarray:
    """
    Apply non-local means denoising to suppress sensor/compression noise.

    Uses a moderate ``h`` value that removes noise without blurring thin
    strokes in Bangla/Arabic glyphs.

    Args:
        image: Grayscale ndarray.

    Returns:
        Denoised grayscale ndarray.
    """
    return cv2.fastNlMeansDenoising(image, h=10, templateWindowSize=7, searchWindowSize=21)


def enhance_contrast(image: np.ndarray) -> np.ndarray:
    """
    Apply CLAHE (Contrast Limited Adaptive Histogram Equalisation).

    CLAHE outperforms global histogram equalisation for documents because it
    adapts to local illumination variations (shadows, glare, creases).

    Args:
        image: Grayscale ndarray.

    Returns:
        Contrast-enhanced grayscale ndarray.
    """
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    return clahe.apply(image)


def adaptive_threshold(image: np.ndarray) -> np.ndarray:
    """
    Binarise with Gaussian adaptive thresholding.

    Works well for documents with uneven illumination where a global
    threshold would wash out text near bright edges.

    Args:
        image: Grayscale ndarray.

    Returns:
        Binary (0/255) ndarray.
    """
    return cv2.adaptiveThreshold(
        image,
        maxValue=255,
        adaptiveMethod=cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        thresholdType=cv2.THRESH_BINARY,
        blockSize=11,
        C=2,
    )


def sharpen(image: np.ndarray) -> np.ndarray:
    """
    Unsharp-mask sharpening to crisp up character edges.

    Args:
        image: Grayscale ndarray (before or after threshold).

    Returns:
        Sharpened grayscale ndarray.
    """
    blurred = cv2.GaussianBlur(image, (0, 0), sigmaX=3)
    sharpened = cv2.addWeighted(image, 1.5, blurred, -0.5, 0)
    return sharpened


def deskew(image: np.ndarray) -> np.ndarray:
    """
    Automatically correct small skew angles (≤ 45 °) using projection profiles.

    Finds the angle that maximises the variance of horizontal row sums —
    equivalent to maximising the "crispness" of text lines when the image is
    aligned.

    Args:
        image: Grayscale ndarray.

    Returns:
        Deskewed grayscale ndarray.
    """
    # Invert so text is white on black (needed for moment computation)
    inverted = cv2.bitwise_not(image)

    # Find moments of the white pixels
    coords = np.column_stack(np.where(inverted > 0))
    if coords.shape[0] < 10:
        return image  # not enough content to measure skew

    angle = cv2.minAreaRect(coords)[-1]

    # minAreaRect returns angle in [-90, 0); map to [-45, 45)
    if angle < -45:
        angle = 90 + angle
    elif angle > 45:
        angle = angle - 90

    # Skip trivial corrections (< 0.5 °)
    if abs(angle) < 0.5:
        return image

    (h, w) = image.shape[:2]
    center = (w // 2, h // 2)
    rot_mat = cv2.getRotationMatrix2D(center, angle, 1.0)
    deskewed = cv2.warpAffine(
        image,
        rot_mat,
        (w, h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE,
    )
    return deskewed


def correct_rotation(image: np.ndarray) -> np.ndarray:
    """
    Coarse rotation correction for 90 °/180 °/270 ° mis-orientations.

    Uses text-line density analysis: the orientation with the highest
    variance of horizontal projection scores is considered upright.

    For documents photographed in portrait orientation this reliably corrects
    phone-camera 90 ° rotations.

    Args:
        image: Grayscale ndarray.

    Returns:
        Rotation-corrected ndarray (same shape unless transposed).
    """
    best_score = -1.0
    best_img = image
    best_angle = 0

    for angle in (0, 90, 180, 270):
        if angle == 0:
            rotated = image
        elif angle == 90:
            rotated = cv2.rotate(image, cv2.ROTATE_90_CLOCKWISE)
        elif angle == 180:
            rotated = cv2.rotate(image, cv2.ROTATE_180)
        else:
            rotated = cv2.rotate(image, cv2.ROTATE_90_COUNTERCLOCKWISE)

        # Compute horizontal projection variance
        row_sums = rotated.sum(axis=1).astype(float)
        score = float(np.var(row_sums))

        if score > best_score:
            best_score = score
            best_img = rotated
            best_angle = angle

    if best_angle != 0:
        logger.debug("Rotation correction applied: %d°", best_angle)

    return best_img


def encode_to_bytes(image: np.ndarray, ext: str = ".jpg") -> bytes:
    """
    Encode a NumPy ndarray back to bytes.

    Useful when the downstream consumer (e.g. EasyOCR) expects raw bytes
    rather than an ndarray.

    Args:
        image: Grayscale or BGR ndarray.
        ext:   File extension including dot (e.g. ``".jpg"``, ``".png"``).

    Returns:
        Encoded image bytes.
    """
    success, buf = cv2.imencode(ext, image)
    if not success:
        raise RuntimeError(f"cv2.imencode failed for extension {ext!r}")
    return buf.tobytes()


# ---------------------------------------------------------------------------
# Convenience pipeline
# ---------------------------------------------------------------------------


def preprocess_for_ocr(image_bytes: bytes) -> np.ndarray:
    """
    Full preprocessing pipeline optimised for Bangladeshi identity documents.

    Pipeline order
    --------------
    1. Decode bytes → BGR ndarray
    2. Resize to working resolution
    3. Convert to grayscale
    4. Coarse rotation correction (0/90/180/270 °)
    5. Deskew (fine angle correction)
    6. Noise removal
    7. Contrast enhancement (CLAHE)
    8. Sharpening

    The binary adaptive-threshold step is intentionally omitted from the
    default pipeline because EasyOCR performs better on greyscale images
    than on harshly binarised ones for scripts with thin strokes (Bangla).
    It is however exposed as a standalone function for experimentation.

    Args:
        image_bytes: Raw image file content.

    Returns:
        Preprocessed grayscale ndarray ready for EasyOCR.

    Raises:
        ValueError: Propagated from :func:`decode_image` if bytes are invalid.
    """
    img = decode_image(image_bytes)
    img = resize_image(img)
    img = to_grayscale(img)
    img = correct_rotation(img)
    img = deskew(img)
    img = remove_noise(img)
    img = enhance_contrast(img)
    img = sharpen(img)
    return img
