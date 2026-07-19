"""
Face verification and extraction engine wrapper.
Interfaces with DeepFace (ArcFace) for 512-dimensional face embeddings.

Behaviour
---------
* DeepFace is imported lazily on first use (guarded by a lock) so importing
  this module stays cheap and app startup is unaffected.
* Every failure path (DeepFace not installed, unreadable image, no face,
  model error, wrong dimensionality) returns a 512-dim zero vector instead
  of raising, preserving the previous contract: report creation must never
  fail because of the face pipeline. The matching engine already treats
  zero vectors as "no face data" (face similarity contributes 0.0).
"""

from __future__ import annotations

import logging
import threading

import numpy as np

logger = logging.getLogger(__name__)

_deepface_lock = threading.Lock()

# Serialises DeepFace inference across worker threads. Callers now invoke
# extract_face_embeddings via asyncio.to_thread, so without this lock two
# requests could run model inference concurrently.
_inference_lock = threading.Lock()


class FaceEngine:
    """
    Engine wrapper for processing facial images, detecting faces, and
    generating embedding vectors.
    """

    #: Must match the ``posts.face_embedding vector(512)`` column.
    EMBEDDING_DIM: int = 512

    # Class-level cache so every per-request FaceEngine() instance shares
    # the same loaded model.
    _deepface = None
    _deepface_unavailable = False

    def __init__(self) -> None:
        pass

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @classmethod
    def _get_deepface(cls):
        """Lazily import DeepFace once; mark unavailable on failure."""
        if cls._deepface is not None or cls._deepface_unavailable:
            return cls._deepface

        with _deepface_lock:
            if cls._deepface is None and not cls._deepface_unavailable:
                try:
                    from deepface import DeepFace  # noqa: PLC0415 — heavy import

                    cls._deepface = DeepFace
                    logger.info("DeepFace loaded for face embedding extraction.")
                except Exception as exc:  # ImportError or backend init errors
                    cls._deepface_unavailable = True
                    logger.warning(
                        "DeepFace unavailable — face embeddings will be zero "
                        "vectors (face similarity disabled): %s",
                        exc,
                    )
        return cls._deepface

    def _zero(self) -> np.ndarray:
        return np.zeros((self.EMBEDDING_DIM,), dtype=np.float32)

    # ------------------------------------------------------------------
    # Public API (signatures unchanged)
    # ------------------------------------------------------------------

    def extract_face_embeddings(self, image_bytes: bytes) -> np.ndarray:
        """
        Detects a face in an image and extracts a 512-dimensional ArcFace
        embedding. Returns a zero vector on any failure.
        """
        if not image_bytes:
            return self._zero()

        DeepFace = self._get_deepface()
        if DeepFace is None:
            return self._zero()

        try:
            import cv2  # already a project dependency (opencv-python-headless)

            arr = np.frombuffer(image_bytes, dtype=np.uint8)
            img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
            if img is None:
                logger.warning("Face embedding: could not decode image bytes.")
                return self._zero()

            from app.core.settings import get_settings

            settings = get_settings()
            model_name = getattr(settings, "DEEPFACE_MODEL_NAME", "ArcFace") or "ArcFace"
            detector = getattr(settings, "FACE_DETECTOR_BACKEND", "opencv") or "opencv"

            with _inference_lock:
                try:
                    representations = DeepFace.represent(
                        img_path=img,
                        model_name=model_name,
                        detector_backend=detector,
                        enforce_detection=False,
                    )
                except Exception as exc:
                    # Detector backends like retinaface may be missing — retry
                    # once with the always-available OpenCV detector.
                    logger.warning(
                        "DeepFace.represent failed with detector '%s' (%s); "
                        "retrying with 'opencv'.",
                        detector,
                        exc,
                    )
                    representations = DeepFace.represent(
                        img_path=img,
                        model_name=model_name,
                        detector_backend="opencv",
                        enforce_detection=False,
                    )

            if not representations:
                logger.info("Face embedding: no face representation returned.")
                return self._zero()

            embedding = np.asarray(
                representations[0].get("embedding", []), dtype=np.float32
            ).ravel()

            if embedding.shape[0] != self.EMBEDDING_DIM:
                logger.warning(
                    "Face embedding: unexpected dimension %d (expected %d) — "
                    "returning zero vector to stay pgvector-compatible.",
                    embedding.shape[0],
                    self.EMBEDDING_DIM,
                )
                return self._zero()

            return embedding

        except Exception as exc:  # noqa: BLE001 — never break report creation
            logger.warning("Face embedding extraction failed: %s", exc)
            return self._zero()

    def calculate_similarity(
        self, embedding_a: np.ndarray, embedding_b: np.ndarray
    ) -> float:
        """
        Calculates cosine similarity between two embeddings.
        Returns 0.0 for missing/zero vectors.
        """
        try:
            from app.ai.utils import cosine_similarity

            a = np.asarray(embedding_a, dtype=np.float32).ravel()
            b = np.asarray(embedding_b, dtype=np.float32).ravel()
            if a.shape != b.shape or np.all(a == 0.0) or np.all(b == 0.0):
                return 0.0
            return float(np.clip(cosine_similarity(a, b), 0.0, 1.0))
        except Exception:  # noqa: BLE001
            return 0.0
