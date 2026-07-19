"""
Document Router
Endpoints for lost/found document posts and text search.
"""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends
from supabase import Client as SupabaseClient

from app.dependencies.deps import get_current_user_id, get_supabase
from app.schemas.document import (
    DocumentCreateRequest,
    DocumentProcessResponse,
    DocumentSearchRequest,
    DocumentSearchResponse,
)
from app.services.document_service import DocumentService

router = APIRouter(prefix="/documents", tags=["Documents"])


def _get_doc_service(
    db: SupabaseClient = Depends(get_supabase),
) -> DocumentService:
    return DocumentService(db)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post(
    "/analyze",
    response_model=DocumentProcessResponse,
    summary="Queue a document for AI processing",
)
async def analyze_document(
    payload: DocumentCreateRequest,
    service: DocumentService = Depends(_get_doc_service),
    user_id: str = Depends(get_current_user_id),
) -> DocumentProcessResponse:
    """
    Accept a new document post and enqueue it for background AI processing
    (OCR + NLP keyword extraction).
    """
    # NOTE: actual background processing will be added in the AI module phase
    return DocumentProcessResponse(
        status="processing_queued",
        doc_id=payload.doc_id,
        message="Document queued for AI processing",
    )


@router.post(
    "/search",
    response_model=DocumentSearchResponse,
    summary="Search for matching documents by text",
)
async def search_documents(
    payload: DocumentSearchRequest,
    service: DocumentService = Depends(_get_doc_service),
    user_id: str = Depends(get_current_user_id),
) -> DocumentSearchResponse:
    """
    Text-based document search using NLP keyword matching.
    """
    # NOTE: actual keyword extraction will be added in the AI module phase
    return DocumentSearchResponse(
        matches=[],
        query_processed=False,
        keywords_used=[],
        message="AI module not yet connected – document search placeholder",
    )
