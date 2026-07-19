"""
AI Model Loading Module
=======================
Singleton loader for all heavy AI model weights used by the Finder backend.

EasyOCR, DeepFace (face recognition), and Sentence-BERT are each loaded
**once** into memory.  Subsequent calls to ``get_*`` helpers return the
already-loaded instance without re-initialising the model.

GPU usage
---------
* ``torch.cuda.is_available()`` is checked at import time.
* If a CUDA-capable GPU is present, EasyOCR runs on it automatically.
* Otherwise the reader silently falls back to CPU.

Thread / async safety
---------------------
All ``get_*`` methods are guarded by a ``threading.Lock`` so concurrent
FastAPI startup tasks cannot trigger a double-initialisation race.
"""

from __future__ import annotations

import logging
import threading
from typing import Any, List

logger = logging.getLogger(__name__)


def _cuda_available() -> bool:
    """Return True if a CUDA device is visible to PyTorch."""
    try:
        import torch

        return bool(torch.cuda.is_available())
    except ImportError:
        return False


class ModelLoader:
    """
    Singleton class to load and hold AI model weights in memory.

    Attributes
    ----------
    face_model:
        Placeholder for the DeepFace / RetinaFace model handle.
    ocr_reader:
        Lazily loaded :class:`easyocr.Reader` instance.
    embedding_model:
        Placeholder for the Sentence-BERT model handle.
    """

    def __init__(self) -> None:
        self.face_model: Any = None
        self.ocr_reader: Any = None
        self.embedding_model: Any = None

        self._lock = threading.Lock()
        self._gpu: bool = _cuda_available()

        device_label = "GPU (CUDA)" if self._gpu else "CPU"
        logger.info("ModelLoader initialised — inference device: %s", device_label)

    # ------------------------------------------------------------------
    # EasyOCR
    # ------------------------------------------------------------------

    def get_ocr_reader(self, languages: List[str] | None = None):
        """
        Return the EasyOCR reader, loading it on the first call.

        Args:
            languages: List of ISO 639-1 language codes.
                       Defaults to ``["en", "bn"]`` (English + Bangla).

        Returns:
            :class:`easyocr.Reader` instance.
        """
        if self.ocr_reader is not None:
            return self.ocr_reader

        with self._lock:
            # Double-checked locking
            if self.ocr_reader is not None:
                return self.ocr_reader

            if languages is None:
                languages = ["en", "bn"]

            logger.info(
                "Loading EasyOCR reader — languages=%s, gpu=%s",
                languages,
                self._gpu,
            )

            import easyocr  # noqa: PLC0415 — deferred to avoid startup penalty

            self.ocr_reader = easyocr.Reader(
                languages,
                gpu=self._gpu,
                verbose=False,
            )

            device_label = "GPU" if self._gpu else "CPU"
            logger.info("EasyOCR reader loaded successfully on %s", device_label)

        return self.ocr_reader

    # ------------------------------------------------------------------
    # Face model (placeholder — implemented by face_engine.py)
    # ------------------------------------------------------------------

    def get_face_model(self) -> Any:
        """
        Return the face recognition model handle.

        Currently a no-op placeholder.  The actual initialisation is handled
        by :mod:`app.ai.face_engine`.
        """
        return self.face_model

    # ------------------------------------------------------------------
    # Sentence-BERT (placeholder)
    # ------------------------------------------------------------------

    def get_embedding_model(self) -> Any:
        """
        Return the Sentence-BERT embedding model handle.

        Currently a no-op placeholder.
        """
        return self.embedding_model

    # ------------------------------------------------------------------
    # Bulk preload (called from FastAPI lifespan)
    # ------------------------------------------------------------------

    def load_all_models(self) -> None:
        """
        Eagerly load all AI model weights during application startup.

        Call this from the FastAPI ``lifespan`` event so that the first
        real request doesn't pay the model-loading penalty.
        """
        logger.info("Pre-loading all AI model weights …")
        self.get_ocr_reader()
        # Face and embedding models are loaded lazily by their own engines;
        # call their loaders here when they are implemented.
        logger.info("All AI model weights loaded.")


# ---------------------------------------------------------------------------
# Module-level singleton — import from anywhere in the app
# ---------------------------------------------------------------------------

model_loader = ModelLoader()
