"""
Database Module
Manages async Supabase client lifecycle (initialisation, health-check, teardown).
"""

from __future__ import annotations

from typing import Optional

from supabase import Client as SupabaseClient, create_client

from app.core.logger import get_logger
from app.core.settings import get_settings

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Module-level client reference
# ---------------------------------------------------------------------------

_supabase_client: Optional[SupabaseClient] = None
_is_initialized: bool = False


# ---------------------------------------------------------------------------
# Lifecycle
# ---------------------------------------------------------------------------

async def init_db() -> bool:
    """
    Initialise the Supabase client.
    Called once during application lifespan startup.
    Returns ``True`` on success.
    """
    global _supabase_client, _is_initialized

    if _is_initialized and _supabase_client is not None:
        return True

    settings = get_settings()

    if not settings.SUPABASE_URL:
        logger.error("SUPABASE_URL is not set – database will be unavailable")
        return False

    key = settings.supabase_key
    if not key:
        logger.error("No Supabase key available (SUPABASE_SERVICE_KEY / SUPABASE_ANON_KEY)")
        return False

    try:
        _supabase_client = create_client(settings.SUPABASE_URL, key)

        if key == settings.SUPABASE_SERVICE_KEY:
            logger.info("Supabase initialised with SERVICE_ROLE key (full access)")
        else:
            logger.warning(
                "Supabase initialised with ANON key – some operations may be restricted by RLS"
            )

        _is_initialized = True
        logger.info("Database connection established successfully")
        return True

    except Exception as exc:
        logger.exception("Failed to initialise Supabase client: %s", exc)
        return False


async def close_db() -> None:
    """
    Tear down the Supabase client on application shutdown.
    """
    global _supabase_client, _is_initialized

    _supabase_client = None
    _is_initialized = False
    logger.info("Database connection closed")


# ---------------------------------------------------------------------------
# Accessors
# ---------------------------------------------------------------------------

def get_db() -> SupabaseClient:
    """
    Return a fresh Supabase client for each request to avoid httpx ConnectionTerminated issues.
    """
    settings = get_settings()
    return create_client(settings.SUPABASE_URL, settings.supabase_key)


def is_db_connected() -> bool:
    """Quick flag for health-check endpoints."""
    return _is_initialized and _supabase_client is not None
