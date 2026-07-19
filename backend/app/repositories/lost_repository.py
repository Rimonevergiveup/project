"""
Lost Repository
Handles database access and CRUD operations for lost_person_reports.
Communicates strictly with Supabase. Does not implement business logic.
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


class LostRepository:
    """
    Repository for interacting with the lost_person_reports table.
    """
    TABLE_NAME = "posts"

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

    def _validate_sort_order(self, sort_order: str) -> None:
        if sort_order.lower() not in {"asc", "desc"}:
            raise InvalidParameterException(f"Sort order must be 'asc' or 'desc'. Got: {sort_order}")

    def _handle_api_error(self, exc: Exception, operation: str) -> None:
        """Centralized error handling for Supabase API exceptions."""
        logger.exception("Database error during %s", operation)
        if isinstance(exc, APIError):
            raise RepositoryException(f"Supabase API Error during {operation}: {exc.message}") from exc
        raise RepositoryException(f"Unexpected error during {operation}: {exc}") from exc

    # -------------------------------------------------------------------------
    # CRUD OPERATIONS
    # -------------------------------------------------------------------------

    async def create(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Inserts a new lost person report into Supabase.
        """
        logger.info("Create report - table: %s", self.TABLE_NAME)
        try:
            result = self.db.table(self.TABLE_NAME).insert(data).execute()
            if not result.data:
                raise RepositoryException("Failed to insert record: No data returned.")
            return result.data[0]
        except Exception as exc:
            self._handle_api_error(exc, "create")

    async def get_by_id(self, report_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieves one report by UUID.
        """
        logger.info("Fetch report - table: %s, id: %s", self.TABLE_NAME, report_id)
        self._validate_uuid(report_id)
        
        try:
            result = self.db.table(self.TABLE_NAME).select("*").eq("id", report_id).eq("type", "lost").execute()
            if not result.data:
                return None
            return result.data[0]
        except Exception as exc:
            self._handle_api_error(exc, "get_by_id")

    async def get_all(
        self,
        page: int = 1,
        limit: int = 20,
        search: Optional[str] = None,
        division: Optional[str] = None,
        district: Optional[str] = None,
        gender: Optional[str] = None,
        status: Optional[str] = None,
        sort_by: str = "createdAt",
        sort_order: str = "desc"
    ) -> List[Dict[str, Any]]:
        """
        Returns paginated lost person reports with filtering and sorting.
        """
        logger.info("Fetch all reports - table: %s, page: %d", self.TABLE_NAME, page)
        self._validate_pagination(page, limit)
        self._validate_sort_order(sort_order)
        
        offset = (page - 1) * limit
        is_desc = sort_order.lower() == "desc"
        
        # In FINAL_SETUP.sql, createdAt is camelCase. Handle created_at fallback.
        if sort_by == "created_at":
            sort_by = "createdAt"
        
        try:
            # Exclude soft-deleted reports (soft_delete sets deleted_at).
            query = (
                self.db.table(self.TABLE_NAME)
                .select("*")
                .eq("type", "lost")
                .is_("deleted_at", "null")
            )

            # Apply filters
            if search:
                query = query.or_(f"name.ilike.%{search}%,description.ilike.%{search}%")
            if division:
                pass # location field combines these now
            if district:
                query = query.ilike("location", f"%{district}%")
            if gender:
                query = query.eq("gender", gender)
                
            # Apply pagination and sorting
            result = query.order(sort_by, desc=is_desc).range(offset, offset + limit - 1).execute()
            return result.data or []
        except Exception as exc:
            self._handle_api_error(exc, "get_all")

    async def update(self, report_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        """
        Updates an existing report with only the provided fields.
        """
        logger.info("Update report - table: %s, id: %s", self.TABLE_NAME, report_id)
        self._validate_uuid(report_id)
        
        # Prevent updates to empty dict
        if not updates:
            raise InvalidParameterException("No fields provided for update.")
            
        try:
            result = self.db.table(self.TABLE_NAME).update(updates).eq("id", report_id).execute()
            if not result.data:
                raise RecordNotFoundException(f"Record {report_id} not found or no changes made.")
            return result.data[0]
        except RecordNotFoundException:
            raise
        except Exception as exc:
            self._handle_api_error(exc, "update")

    async def soft_delete(self, report_id: str) -> bool:
        """
        Soft deletes a report by setting status='deleted' and deleted_at to current UTC time.
        """
        logger.info("Delete report (soft) - table: %s, id: %s", self.TABLE_NAME, report_id)
        self._validate_uuid(report_id)
        
        now_iso = datetime.now(timezone.utc).isoformat()
        updates = {
            "status": "deleted",
            "deleted_at": now_iso
        }
        
        try:
            result = self.db.table(self.TABLE_NAME).update(updates).eq("id", report_id).execute()
            if not result.data:
                raise RecordNotFoundException(f"Record {report_id} not found for deletion.")
            return True
        except RecordNotFoundException:
            raise
        except Exception as exc:
            self._handle_api_error(exc, "soft_delete")

    async def search(
        self,
        full_name: Optional[str] = None,
        division: Optional[str] = None,
        district: Optional[str] = None,
        gender: Optional[str] = None,
        description: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Searches for reports matching the specific criteria.
        Returns all matching active reports.
        """
        logger.info("Search report - table: %s", self.TABLE_NAME)
        
        try:
            query = self.db.table(self.TABLE_NAME).select("*")
            
            if full_name:
                query = query.ilike("name", f"%{full_name}%")
            if division:
                query = query.ilike("division", f"%{division}%")
            if district:
                query = query.ilike("district", f"%{district}%")
            if gender:
                query = query.ilike("gender", f"%{gender}%")
            if description:
                query = query.ilike("description", f"%{description}%")
                
            query = query.is_("deleted_at", "null")
            
            result = query.execute()
            return result.data or []
        except Exception as exc:
            self._handle_api_error(exc, "search")

    async def get_matching_candidates(self, location: Optional[str], limit: int = 100) -> List[Dict[str, Any]]:
        """
        Retrieves matching candidates.
        Filters to only 'lost' type active posts.
        """
        logger.info("Fetch matching candidates - table: %s, location: %s", self.TABLE_NAME, location)
        try:
            query = self.db.table(self.TABLE_NAME).select("*").eq("type", "lost").is_("deleted_at", "null")
            if location:
                query = query.ilike("location", f"%{location}%")
            
            result = query.order("createdAt", desc=True).limit(limit).execute()
            return result.data or []
        except Exception as exc:
            self._handle_api_error(exc, "get_matching_candidates")
