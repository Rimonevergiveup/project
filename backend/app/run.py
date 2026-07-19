"""
Finder Backend – Entry Point
Run with:  python -m app.run   OR   uvicorn app.run:app --reload

NOTE: the canonical entrypoint is ``backend/run.py`` (used by the
Dockerfile). This module is kept as a working alternative.
"""

from __future__ import annotations

import uvicorn

from app.core.settings import get_settings

# The FastAPI application is defined at module level in ``app.main`` —
# there is no ``create_app`` factory. Re-exported here so that
# ``uvicorn app.run:app`` works.
from app.main import app  # noqa: F401


if __name__ == "__main__":
    settings = get_settings()
    uvicorn.run(
        "app.run:app",
        host=settings.HOST,
        port=settings.PORT,
        # Settings defines APP_ENV (no RELOAD/WORKERS/LOG_LEVEL fields).
        reload=settings.APP_ENV == "development",
    )
