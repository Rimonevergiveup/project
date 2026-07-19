"""
Application Configuration Module
Re-exports settings and provides app-level configuration helpers.
"""

from __future__ import annotations

# ``Environment`` was previously re-exported here but was never defined in
# ``app.core.settings`` (which is itself a thin re-exporter of ``app.config``).
# Importing a non-existent symbol crashes ``app.core.config`` on load, so
# only re-export what actually exists.
from app.core.settings import Settings, get_settings

__all__ = [
    "Settings",
    "get_settings",
]
