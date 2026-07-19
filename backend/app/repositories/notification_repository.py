"""
Notification Repository
Handles database access and CRUD operations for notifications.
Communicates strictly with Supabase. Does not implement push notifications or email logic.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from postgrest.exceptions import APIError

from app.core.exceptions import (
    DatabaseConnectionException,
    FinderException,
    RepositoryException,
    RecordNotFoundException,
    InvalidUUIDException,
    InvalidParameterException,
)
from app.core.logger import get_logger
from app.services.supabase_service import SupabaseService

logger = get_logger(__name__)


class NotificationRepository:
    """
    Repository for interacting with the notifications table.
    """
    TABLE_NAME = "notifications"

    def __init__(self, supabase_service: SupabaseService):
        self.db = supabase_service.get_client()

    # -------------------------------------------------------------------------
    # VALIDATION HELPERS
    # -------------------------------------------------------------------------

    def _validate_uuid(self, val: str, field_name: str = "ID") -> None:
        try:
            uuid.UUID(val)
        except ValueError:
            raise InvalidUUIDException(f"Invalid UUID provided for {field_name}: {val}")

    def _validate_pagination(self, page: int, limit: int) -> None:
        if page < 1:
            raise InvalidParameterException(f"Page must be >= 1. Got: {page}")
        if limit < 1:
            raise InvalidParameterException(f"Limit must be >= 1. Got: {limit}")

    def _handle_api_error(self, exc: Exception, operation: str) -> None:
        """Centralized error handling for Supabase API exceptions."""
        logger.exception("Database error during %s", operation)
        if isinstance(exc, APIError):
            raise RepositoryException(f"Supabase API Error during {operation}: {exc.message}") from exc
        raise RepositoryException(f"Unexpected error during {operation}: {exc}") from exc

    # -------------------------------------------------------------------------
    # CRUD OPERATIONS
    # -------------------------------------------------------------------------

    async def create(
        self,
        user_id: str,
        title: str,
        message: str,
        notification_type: str,
        match_id: Optional[str] = None,
        match_type: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Inserts a new notification into Supabase.
        """
        logger.info("Create notification - table: %s, user_id: %s", self.TABLE_NAME, user_id)
        self._validate_uuid(user_id, "user_id")
        
        data = {
            "user_id": user_id,
            "title": title,
            "body": message,
            "notification_type": notification_type,
        }
        
        if match_id:
            data["match_id"] = match_id
        if match_type:
            data["match_type"] = match_type
        if metadata:
            data["data"] = metadata
        else:
            data["data"] = {}

        try:
            # Upsert using unique constraint, ignoring duplicates
            result = (
                self.db.table(self.TABLE_NAME)
                .upsert(
                    data,
                    # No spaces — PostgREST forwards this verbatim as the
                    # conflict-target column list.
                    on_conflict="user_id,match_id,notification_type",
                    ignore_duplicates=True
                )
                .execute()
            )
            return result.data[0] if result.data else None
        except Exception as exc:
            self._handle_api_error(exc, "create")

    async def get_by_id(self, notification_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieves one notification by UUID.
        """
        logger.info("Fetch notification - table: %s, id: %s", self.TABLE_NAME, notification_id)
        self._validate_uuid(notification_id)
        
        try:
            result = self.db.table(self.TABLE_NAME).select("*").eq("id", notification_id).execute()
            return result.data[0] if result.data else None
        except Exception as exc:
            self._handle_api_error(exc, "get_by_id")

    async def get_all(
        self,
        page: int = 1,
        limit: int = 20,
        unread_only: bool = False,
        notification_type: Optional[str] = None,
        sort_by: str = "createdAt",
        sort_order: str = "desc"
    ) -> List[Dict[str, Any]]:
        """
        Returns paginated notifications across all users.
        """
        logger.info("Fetch all notifications - page: %d", page)
        self._validate_pagination(page, limit)
        
        offset = (page - 1) * limit
        is_desc = sort_order.lower() == "desc"
        
        try:
            query = self.db.table(self.TABLE_NAME).select("*")
            
            if unread_only:
                query = query.eq("is_read", False)
                
            result = query.order(sort_by, desc=is_desc).range(offset, offset + limit - 1).execute()
            return result.data or []
        except Exception as exc:
            self._handle_api_error(exc, "get_all")

    async def get_by_user(
        self,
        user_id: str,
        unread_only: bool = False,
        page: int = 1,
        limit: int = 20,
        sort_by: str = "createdAt",
        sort_order: str = "desc"
    ) -> List[Dict[str, Any]]:
        """
        Returns notifications for a specific user.
        """
        logger.info("Fetch notifications for user - user_id: %s, page: %d", user_id, page)
        self._validate_uuid(user_id, "user_id")
        self._validate_pagination(page, limit)
        
        offset = (page - 1) * limit
        is_desc = sort_order.lower() == "desc"
        
        try:
            query = self.db.table(self.TABLE_NAME).select("*").eq("user_id", user_id)
            
            if unread_only:
                query = query.eq("is_read", False)
                
            result = query.order(sort_by, desc=is_desc).range(offset, offset + limit - 1).execute()
            return result.data or []
        except Exception as exc:
            self._handle_api_error(exc, "get_by_user")

    async def mark_as_read(self, notification_id: str) -> Dict[str, Any]:
        """
        Marks a specific notification as read.
        """
        logger.info("Mark notification read - id: %s", notification_id)
        self._validate_uuid(notification_id)
        
        updates = {
            "is_read": True
        }
        
        try:
            result = self.db.table(self.TABLE_NAME).update(updates).eq("id", notification_id).execute()
            if not result.data:
                raise RecordNotFoundException(f"Notification {notification_id} not found.")
            return result.data[0]
        except RecordNotFoundException:
            raise
        except Exception as exc:
            self._handle_api_error(exc, "mark_as_read")

    async def mark_all_as_read(self, user_id: str) -> int:
        """
        Marks all unread notifications for a specific user as read.
        Returns the number of updated records.
        """
        logger.info("Mark all notifications read for user - user_id: %s", user_id)
        self._validate_uuid(user_id, "user_id")
        
        updates = {
            "is_read": True
        }
        
        try:
            result = (
                self.db.table(self.TABLE_NAME)
                .update(updates)
                .eq("user_id", user_id)
                .eq("is_read", False)
                .execute()
            )
            return len(result.data) if result.data else 0
        except Exception as exc:
            self._handle_api_error(exc, "mark_all_as_read")

    async def update(self, notification_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Updates editable fields of a notification.
        """
        logger.info("Update notification - id: %s", notification_id)
        self._validate_uuid(notification_id)
        
        if not data:
            raise InvalidParameterException("No fields provided for update.")
            
        try:
            result = self.db.table(self.TABLE_NAME).update(data).eq("id", notification_id).execute()
            if not result.data:
                raise RecordNotFoundException(f"Notification {notification_id} not found.")
            return result.data[0]
        except RecordNotFoundException:
            raise
        except Exception as exc:
            self._handle_api_error(exc, "update")

    async def soft_delete(self, notification_id: str) -> bool:
        """
        Permanently deletes a notification.

        NOTE: despite the method name (kept for caller compatibility), this is
        a HARD delete — the notifications table has no deleted_at/status
        columns, so rows are physically removed and cannot be restored.
        """
        logger.info("Delete notification (permanent) - id: %s", notification_id)
        self._validate_uuid(notification_id)
        try:
            result = self.db.table(self.TABLE_NAME).delete().eq("id", notification_id).execute()
            if not result.data:
                raise RecordNotFoundException(f"Notification {notification_id} not found.")
            return True
        except RecordNotFoundException:
            raise
        except Exception as exc:
            self._handle_api_error(exc, "soft_delete")

    async def delete_all_for_user(self, user_id: str) -> int:
        """
        Soft deletes all notifications belonging to a user.
        """
        logger.info("Delete all notifications for user - user_id: %s", user_id)
        self._validate_uuid(user_id, "user_id")
        
        try:
            result = (
                self.db.table(self.TABLE_NAME)
                .delete()
                .eq("user_id", user_id)
                .execute()
            )
            return len(result.data) if result.data else 0
        except Exception as exc:
            self._handle_api_error(exc, "delete_all_for_user")

    async def get_unread_count(self, user_id: str) -> int:
        """
        Returns the total number of unread active notifications for a user.
        """
        logger.info("Get unread count for user - user_id: %s", user_id)
        self._validate_uuid(user_id, "user_id")
        
        try:
            # Using count parameter in Supabase
            result = (
                self.db.table(self.TABLE_NAME)
                .select("id", count="exact")
                .eq("user_id", user_id)
                .eq("is_read", False)
                .execute()
            )
            return result.count if result.count is not None else 0
        except Exception as exc:
            self._handle_api_error(exc, "get_unread_count")
