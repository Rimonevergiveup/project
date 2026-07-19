"""
Repository wrapper for managing user profile database tables.
"""
from typing import Any, Dict, Optional

from app.core.logger import get_logger
from app.models.profile import Profile

logger = get_logger(__name__)


class ProfileRepository:
    """
    Handles CRUD operations for user Profile entity.

    NOTE: The full Profile ORM mapping is a placeholder (see app/models/profile.py).
    This repository now accepts a Supabase client so that consumers such as
    ChatService can look up basic profile information from the ``users`` table.
    """

    # Column name used for the primary key on the `users` table (see
    # LostRepository/FoundRepository usage of ``authorId``).
    USERS_TABLE = "users"
    USER_ID_COLUMN = "uid"

    def __init__(self, db: Any = None) -> None:
        # ``db`` may be a raw supabase Client or a SupabaseService wrapper.
        # Accepting Any keeps this backward compatible with the placeholder
        # signature (no argument) that legacy tests may still rely on.
        if db is None:
            self.db = None
        elif hasattr(db, "get_client"):
            self.db = db.get_client()
        else:
            self.db = db

    async def get_by_id(self, user_id: str) -> Optional[Profile]:
        """
        Retrieves user Profile by user identity ID.
        """
        # TODO: Query database profiles table
        return None

    async def get_profile(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Fetch a minimal profile dict for the given user id from the ``users``
        table. Returns ``None`` if the user cannot be found or if the client is
        not configured.
        """
        if not self.db or not user_id:
            return None
        try:
            response = (
                self.db.table(self.USERS_TABLE)
                .select("*")
                .eq(self.USER_ID_COLUMN, user_id)
                .limit(1)
                .execute()
            )
            data = response.data or []
            if not data:
                return None
            row = dict(data[0])
            # Normalise a couple of fields ChatService reads.
            row.setdefault("id", row.get(self.USER_ID_COLUMN))
            row.setdefault("full_name", row.get("name") or row.get("full_name"))
            row.setdefault("profile_image", row.get("profile_image") or row.get("avatar_url"))
            return row
        except Exception as exc:  # pragma: no cover - defensive
            logger.warning("ProfileRepository.get_profile failed for %s: %s", user_id, exc)
            return None

    async def update(self, user_id: str, profile_data: dict) -> Optional[Profile]:
        """
        Updates profile columns in database.
        """
        # TODO: Update profile table
        return None
