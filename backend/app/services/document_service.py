"""
Document Service
Business logic for lost/found document posts.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from supabase import Client as SupabaseClient

from app.core.exceptions import DatabaseConnectionException, RecordNotFoundException
from app.core.logger import get_logger

logger = get_logger(__name__)


class DocumentService:
    """Encapsulates all document-related operations against Supabase."""

    def __init__(self, db: SupabaseClient) -> None:
        self._db = db

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    async def get_document(self, doc_id: str) -> Dict[str, Any]:
        """Fetch a single document by ID."""
        try:
            result = self._db.table("documents").select("*").eq("id", doc_id).single().execute()
            if not result.data:
                raise RecordNotFoundException(f"Document {doc_id} not found")
            return result.data
        except RecordNotFoundException:
            raise
        except Exception as exc:
            logger.exception("Failed to fetch document %s", doc_id)
            raise DatabaseConnectionException(f"Failed to fetch document: {exc}") from exc

    async def list_documents(
        self,
        *,
        doc_type: Optional[str] = None,
        category: Optional[str] = None,
        ai_processed: Optional[bool] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """List documents with optional filters."""
        try:
            query = self._db.table("documents").select("*", count="exact")

            if doc_type:
                query = query.eq("type", doc_type)
            if category:
                query = query.eq("doc_type", category)
            if ai_processed is not None:
                query = query.eq("ai_processed", ai_processed)

            result = (
                query
                .order("createdAt", desc=True)
                .range(offset, offset + limit - 1)
                .execute()
            )
            return result.data or []
        except Exception as exc:
            logger.exception("Failed to list documents")
            raise DatabaseConnectionException(f"Failed to list documents: {exc}") from exc

    # ------------------------------------------------------------------
    # Write
    # ------------------------------------------------------------------

    async def store_ai_results(
        self,
        doc_id: str,
        *,
        nlp_keywords: Optional[List[str]] = None,
    ) -> bool:
        """Persist AI-processing results for a document."""
        try:
            self._db.table("documents").update({
                "nlp_keywords": nlp_keywords or [],
                "ai_processed": True,
                "ai_processed_at": datetime.now(timezone.utc).isoformat(),
            }).eq("id", doc_id).execute()

            logger.info("AI results stored for document %s", doc_id)
            return True
        except Exception as exc:
            logger.exception("Failed to store AI results for document %s", doc_id)
            raise DatabaseConnectionException(f"Failed to store AI results: {exc}") from exc

    # ------------------------------------------------------------------
    # Search (keyword-based)
    # ------------------------------------------------------------------

    async def search_similar_documents(
        self,
        keywords: List[str],
        *,
        doc_type: Optional[str] = None,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """Search documents by NLP keyword similarity (Jaccard)."""
        try:
            query = self._db.table("documents").select("*").eq("ai_processed", True)
            if doc_type:
                query = query.eq("doc_type", doc_type)

            result = query.limit(100).execute()

            query_set = {k.lower() for k in keywords if k}
            matches = []

            for doc in result.data or []:
                doc_keywords = doc.get("nlp_keywords") or []
                doc_set = {k.lower() for k in doc_keywords if k}

                if not doc_set or not query_set:
                    continue

                intersection = len(query_set & doc_set)
                union = len(query_set | doc_set)
                similarity = intersection / union if union > 0 else 0.0

                if similarity > 0.1:
                    matches.append({
                        "id": str(doc["id"]),
                        "similarity": similarity,
                        "data": {
                            "type": doc.get("type"),
                            "doc_type": doc.get("doc_type"),
                            "owner_name": doc.get("owner_name"),
                            "doc_number": doc.get("doc_number"),
                            "location": doc.get("location"),
                            "imageUrl": doc.get("imageUrl"),
                            "description": doc.get("description"),
                            "phone": doc.get("phone"),
                            "authorId": doc.get("authorId"),
                        },
                    })

            matches.sort(key=lambda x: x["similarity"], reverse=True)
            return matches[:limit]
        except Exception as exc:
            logger.exception("Document search failed")
            raise DatabaseConnectionException(f"Document search failed: {exc}") from exc
