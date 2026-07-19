"""
Dependency Injection Module
Re-usable FastAPI ``Depends(...)`` callables.
"""

from __future__ import annotations

from typing import Optional

from fastapi import Depends, Header, HTTPException, Request, status
from supabase import Client as SupabaseClient

from app.core.database import get_db, is_db_connected
from app.core.exceptions import AuthenticationException as AuthenticationError, DatabaseConnectionException as ServiceUnavailableError
from app.core.logger import get_logger
from app.core.settings import Settings, get_settings
from app.schemas.auth import AuthenticatedUser

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

def get_app_settings() -> Settings:
    """Inject application settings."""
    return get_settings()


# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------

def get_supabase(
    settings: Settings = Depends(get_app_settings),
) -> SupabaseClient:
    """
    Inject an initialised Supabase client.
    Raises 503 if the database is not available.
    """
    if not is_db_connected():
        raise ServiceUnavailableError("Database")
    return get_db()


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------

async def get_current_user(request: Request) -> AuthenticatedUser:
    """
    Extract the full AuthenticatedUser from ``request.state``
    (set by ``AuthMiddleware``).
    """
    user: Optional[AuthenticatedUser] = getattr(request.state, "user", None)
    if not user:
        raise AuthenticationError("Authentication required")
    return user

async def get_current_user_id(request: Request) -> str:
    """
    Extract the authenticated user's ID from ``request.state``.
    """
    user = await get_current_user(request)
    return user.user_id


async def get_current_user_id_optional(request: Request) -> Optional[str]:
    """
    Returns ``None`` instead of raising when no token is present.
    """
    user: Optional[AuthenticatedUser] = getattr(request.state, "user", None)
    return user.user_id if user else None


async def get_token_from_header(
    authorization: str = Header(default=""),
) -> str:
    """
    Extract the raw Bearer token from the Authorization header.
    Useful when you need the token itself (e.g. to forward to Supabase).
    """
    if not authorization.startswith("Bearer "):
        raise AuthenticationError("Missing or malformed Authorization header")
    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        raise AuthenticationError("Empty bearer token")
    return token


# ---------------------------------------------------------------------------
# Pagination
# ---------------------------------------------------------------------------

class PaginationParams:
    """Common pagination query parameters."""

    def __init__(
        self,
        page: int = 1,
        page_size: int = 20,
    ) -> None:
        self.page = max(1, page)
        self.page_size = min(max(1, page_size), 100)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size

    @property
    def limit(self) -> int:
        return self.page_size
