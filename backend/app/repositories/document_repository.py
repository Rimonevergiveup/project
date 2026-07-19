"""
Document Repository handling Supabase interactions for the 'documents' table.
"""
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
import json

from app.core.exceptions import DatabaseConnectionException, RecordNotFoundException, InvalidParameterException
from app.services.supabase_service import SupabaseService
from app.core.logger import get_logger

logger = get_logger(__name__)

class DocumentRepository:
    TABLE_NAME = "documents"

    def __init__(self, db: SupabaseService) -> None:
        self.db = db.get_client()

    def _validate_uuid(self, uuid_str: str) -> None:
        if not uuid_str or not isinstance(uuid_str, str) or len(uuid_str) < 30:
            raise InvalidParameterException(f"Invalid UUID: {uuid_str}")

    def _handle_api_error(self, exc: Exception, operation: str) -> None:
        logger.error(f"Supabase API error during Document {operation}: {exc}")
        if "timeout" in str(exc).lower():
            raise DatabaseConnectionException(f"Supabase timeout during {operation}")
        raise DatabaseConnectionException(f"Supabase error during {operation}: {exc}")

    async def create(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Inserts a new document report into the database.
        """
        logger.info("Create document report - table: %s", self.TABLE_NAME)
        try:
            result = self.db.table(self.TABLE_NAME).insert(payload).execute()
            if not result.data:
                raise DatabaseConnectionException("Failed to insert document report. No data returned.")
            return result.data[0]
        except Exception as exc:
            self._handle_api_error(exc, "create")

    async def get_by_id(self, report_id: str) -> Dict[str, Any]:
        """
        Fetches a document report by ID.
        """
        self._validate_uuid(report_id)
        try:
            result = self.db.table(self.TABLE_NAME).select("*").eq("id", report_id).execute()
            if not result.data:
                raise RecordNotFoundException(f"Document report with ID {report_id} not found.")
            return result.data[0]
        except RecordNotFoundException:
            raise
        except Exception as exc:
            self._handle_api_error(exc, "get_by_id")

    async def get_all(
        self,
        page: int = 1,
        limit: int = 20,
        type_filter: Optional[str] = None,
        sort_by: str = "createdAt",
        sort_order: str = "desc"
    ) -> List[Dict[str, Any]]:
        logger.info("Get all document reports - table: %s, page: %d", self.TABLE_NAME, page)
        try:
            offset = (page - 1) * limit
            query = self.db.table(self.TABLE_NAME).select("*")
            
            if type_filter:
                query = query.eq("type", type_filter)
                
            query = query.is_("deleted_at", "null")
            
            if sort_by == "created_at":
                sort_by = "createdAt"
                
            query = query.order(sort_by, desc=(sort_order.lower() == "desc"))
            query = query.range(offset, offset + limit - 1)
            
            result = query.execute()
            return result.data or []
        except Exception as exc:
            self._handle_api_error(exc, "get_all")

    async def update(self, report_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        logger.info("Update document report - table: %s, id: %s", self.TABLE_NAME, report_id)
        self._validate_uuid(report_id)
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
        logger.info("Delete document report (soft) - id: %s", report_id)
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
        doc_type: Optional[str] = None,
        owner_name: Optional[str] = None,
        doc_number: Optional[str] = None,
        location: Optional[str] = None,
        description: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        logger.info("Search document reports - table: %s", self.TABLE_NAME)
        try:
            query = self.db.table(self.TABLE_NAME).select("*")
            if doc_type:
                query = query.ilike("doc_type", f"%{doc_type}%")
            if owner_name:
                query = query.ilike("owner_name", f"%{owner_name}%")
            if doc_number:
                query = query.ilike("doc_number", f"%{doc_number}%")
            if location:
                query = query.ilike("location", f"%{location}%")
            if description:
                query = query.ilike("description", f"%{description}%")
                
            query = query.is_("deleted_at", "null")
            result = query.execute()
            return result.data or []
        except Exception as exc:
            self._handle_api_error(exc, "search")

    async def get_matching_candidates(self, doc_type: str, type_filter: str, location: Optional[str], limit: int = 100) -> List[Dict[str, Any]]:
        """
        Retrieves matching candidates.
        Filters by opposite type (lost/found), same doc_type, and optionally location.
        """
        logger.info("Fetch matching candidates - table: %s, doc_type: %s, type_filter: %s", self.TABLE_NAME, doc_type, type_filter)
        try:
            query = self.db.table(self.TABLE_NAME).select("*").eq("type", type_filter).eq("doc_type", doc_type).is_("deleted_at", "null")
            if location:
                query = query.ilike("location", f"%{location}%")
            
            result = query.order("createdAt", desc=True).limit(limit).execute()
            return result.data or []
        except Exception as exc:
            self._handle_api_error(exc, "get_matching_candidates")
