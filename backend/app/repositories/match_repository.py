"""
Match Repository
Handles database access and CRUD operations for person_matches and document_matches.
Communicates strictly with Supabase. Does not implement AI logic or calculations.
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
    DuplicateMatchException,
)
from app.core.logger import get_logger
from app.services.supabase_service import SupabaseService

logger = get_logger(__name__)


class MatchRepository:
    """
    Repository for interacting with person_matches and document_matches tables.
    """
    PERSON_TABLE = "person_matches"
    DOCUMENT_TABLE = "document_matches"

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
            if "duplicate key value violates unique constraint" in exc.message:
                raise DuplicateMatchException(f"Match already exists: {exc.message}") from exc
            raise RepositoryException(f"Supabase API Error during {operation}: {exc.message}") from exc
        raise RepositoryException(f"Unexpected error during {operation}: {exc}") from exc

    def _get_table(self, match_type: str) -> str:
        return self.PERSON_TABLE if match_type == "person" else self.DOCUMENT_TABLE

    # -------------------------------------------------------------------------
    # PERSON MATCHES CRUD
    # -------------------------------------------------------------------------

    async def create_person_match(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Inserts or updates a Person Match into person_matches.
        """
        logger.info("Upsert match - table: %s", self.PERSON_TABLE)
        try:
            result = self.db.table(self.PERSON_TABLE).upsert(data, on_conflict="lost_post_id,found_post_id").execute()
            if not result.data:
                raise RepositoryException("Failed to upsert record: No data returned.")
            return result.data[0]
        except Exception as exc:
            self._handle_api_error(exc, "create_person_match")

    async def get_person_match(self, match_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieves one Person Match by UUID.
        """
        logger.info("Fetch match - table: %s, id: %s", self.PERSON_TABLE, match_id)
        self._validate_uuid(match_id)
        try:
            result = self.db.table(self.PERSON_TABLE).select("*").eq("id", match_id).execute()
            return result.data[0] if result.data else None
        except Exception as exc:
            self._handle_api_error(exc, "get_person_match")

    async def get_match(self, match_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieves a match by ID from either person_matches or document_matches.

        Convenience helper for callers (e.g. ChatService) that only know the
        match id and not its type. Person matches take precedence.
        """
        person_match = await self.get_person_match(match_id)
        if person_match:
            return person_match
        return await self.get_document_match(match_id)

    async def get_person_matches(
        self,
        page: int = 1,
        limit: int = 20,
        status: Optional[str] = None,
        min_score: Optional[float] = None,
        sort_by_score: bool = False,
        sort_by_created_at: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Returns paginated person matches with optional status and score filters.
        """
        logger.info("Fetch person matches - page: %d", page)
        self._validate_pagination(page, limit)
        offset = (page - 1) * limit
        
        try:
            query = self.db.table(self.PERSON_TABLE).select("*")
            if status:
                query = query.eq("status", status)
            if min_score is not None:
                query = query.gte("final_score", min_score)
            
            # Sort applied based on params (prioritize score if both are set to true conceptually)
            if sort_by_score:
                query = query.order("final_score", desc=True)
            elif sort_by_created_at:
                query = query.order("matched_at", desc=True)
                
            result = query.range(offset, offset + limit - 1).execute()
            return result.data or []
        except Exception as exc:
            self._handle_api_error(exc, "get_person_matches")

    # -------------------------------------------------------------------------
    # DOCUMENT MATCHES CRUD
    # -------------------------------------------------------------------------

    async def create_document_match(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Inserts or updates a Document Match into document_matches.
        """
        logger.info("Upsert match - table: %s", self.DOCUMENT_TABLE)
        try:
            result = self.db.table(self.DOCUMENT_TABLE).upsert(data, on_conflict="doc_id_1,doc_id_2").execute()
            if not result.data:
                raise RepositoryException("Failed to upsert record: No data returned.")
            return result.data[0]
        except Exception as exc:
            self._handle_api_error(exc, "create_document_match")

    async def get_document_match(self, match_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieves one Document Match by UUID.
        """
        logger.info("Fetch match - table: %s, id: %s", self.DOCUMENT_TABLE, match_id)
        self._validate_uuid(match_id)
        try:
            result = self.db.table(self.DOCUMENT_TABLE).select("*").eq("id", match_id).execute()
            return result.data[0] if result.data else None
        except Exception as exc:
            self._handle_api_error(exc, "get_document_match")

    async def get_document_matches(
        self,
        page: int = 1,
        limit: int = 20,
        status: Optional[str] = None,
        sort: str = "desc"
    ) -> List[Dict[str, Any]]:
        """
        Returns paginated document matches with optional status filter.
        """
        logger.info("Fetch document matches - page: %d", page)
        self._validate_pagination(page, limit)
        offset = (page - 1) * limit
        is_desc = sort.lower() == "desc"
        
        try:
            query = self.db.table(self.DOCUMENT_TABLE).select("*")
            if status:
                query = query.eq("status", status)
                
            # document_matches has no matched_at column — order by created_at.
            result = query.order("created_at", desc=is_desc).range(offset, offset + limit - 1).execute()
            return result.data or []
        except Exception as exc:
            self._handle_api_error(exc, "get_document_matches")

    # -------------------------------------------------------------------------
    # SHARED MATCH LOGIC
    # -------------------------------------------------------------------------

    async def get_top_matches(
        self,
        match_type: str = "person",
        top_n: int = 5,
        min_score: float = 0.0
    ) -> List[Dict[str, Any]]:
        """
        Returns the Top N matching candidates based on descending final_score.
        """
        table = self._get_table(match_type)
        logger.info("Fetch top %d matches - table: %s, min_score: %f", top_n, table, min_score)
        
        if top_n < 1:
            raise InvalidParameterException("top_n must be >= 1.")

        # person_matches stores the score in final_score;
        # document_matches stores it in match_score.
        score_col = "final_score" if match_type == "person" else "match_score"

        try:
            result = (
                self.db.table(table)
                .select("*")
                .gte(score_col, min_score)
                .order(score_col, desc=True)
                .limit(top_n)
                .execute()
            )
            return result.data or []
        except Exception as exc:
            self._handle_api_error(exc, "get_top_matches")

    async def confirm_match(self, match_id: str, match_type: str = "person") -> Dict[str, Any]:
        """
        Confirms a match by updating status to 'confirmed' and setting confirmed_at timestamp.
        """
        table = self._get_table(match_type)
        logger.info("Confirm match - table: %s, id: %s", table, match_id)
        self._validate_uuid(match_id)
        
        updates = {"status": "confirmed"}
        # Timestamp columns exist only on person_matches (document_matches
        # has just id/doc ids/user ids/scores/status/created_at).
        if match_type == "person":
            updates["confirmed_at"] = datetime.now(timezone.utc).isoformat()
        
        try:
            result = self.db.table(table).update(updates).eq("id", match_id).execute()
            if not result.data:
                raise RecordNotFoundException(f"Match {match_id} not found in {table}.")
            return result.data[0]
        except RecordNotFoundException:
            raise
        except Exception as exc:
            self._handle_api_error(exc, "confirm_match")

    async def reject_match(self, match_id: str, match_type: str = "person") -> Dict[str, Any]:
        """
        Rejects a match by updating status to 'rejected'.
        """
        table = self._get_table(match_type)
        logger.info("Reject match - table: %s, id: %s", table, match_id)
        self._validate_uuid(match_id)
        
        updates = {"status": "rejected"}
        if match_type == "person":
            updates["rejected_at"] = datetime.now(timezone.utc).isoformat()
        
        try:
            result = self.db.table(table).update(updates).eq("id", match_id).execute()
            if not result.data:
                raise RecordNotFoundException(f"Match {match_id} not found in {table}.")
            return result.data[0]
        except RecordNotFoundException:
            raise
        except Exception as exc:
            self._handle_api_error(exc, "reject_match")

    async def update_match_status(self, match_id: str, status: str, match_type: str = "person") -> Dict[str, Any]:
        """
        Updates the status of a match.
        Supported statuses: pending, confirmed, rejected, resolved
        """
        table = self._get_table(match_type)
        logger.info("Update match status - table: %s, id: %s, status: %s", table, match_id, status)
        self._validate_uuid(match_id)
        
        valid_statuses = {"pending", "matched", "confirmed", "rejected", "resolved", "expired"}
        if status.lower() not in valid_statuses:
            raise InvalidParameterException(f"Invalid status: {status}. Must be one of {valid_statuses}")
            
        updates = {"status": status.lower()}
        
        try:
            result = self.db.table(table).update(updates).eq("id", match_id).execute()
            if not result.data:
                raise RecordNotFoundException(f"Match {match_id} not found in {table}.")
            return result.data[0]
        except RecordNotFoundException:
            raise
        except Exception as exc:
            self._handle_api_error(exc, "update_match_status")

    async def delete_match(self, match_id: str, match_type: str = "person") -> bool:
        """
        Soft deletes a match by updating status to 'deleted' and setting deleted_at.
        """
        table = self._get_table(match_type)
        logger.info("Delete match (soft) - table: %s, id: %s", table, match_id)
        self._validate_uuid(match_id)
        
        # Neither person_matches nor document_matches has a deleted_at column;
        # soft delete is expressed via status only.
        updates = {"status": "deleted"}
        
        try:
            result = self.db.table(table).update(updates).eq("id", match_id).execute()
            if not result.data:
                raise RecordNotFoundException(f"Match {match_id} not found in {table}.")
            return True
        except RecordNotFoundException:
            raise
        except Exception as exc:
            self._handle_api_error(exc, "delete_match")
