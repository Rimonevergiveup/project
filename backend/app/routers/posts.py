"""
Post Router
Endpoints for person lost/found posts and face search.
All business logic is delegated to ``PostService``.
"""

from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from supabase import Client as SupabaseClient

from app.dependencies.deps import get_current_user_id, get_supabase
from app.schemas.post import (
    FaceSearchRequest,
    FaceSearchResponse,
    PostCreateRequest,
    PostProcessResponse,
)
from app.services.post_service import PostService
from app.services.storage_service import StorageService
from app.ai.face_engine import FaceEngine
from app.ai.description_engine import DescriptionEngine
from app.repositories.lost_repository import LostRepository
from app.repositories.found_repository import FoundRepository
from app.repositories.notification_repository import NotificationRepository
from app.services.match_service import MatchService
from app.services.notification_service import NotificationService
from app.services.supabase_service import SupabaseService

router = APIRouter(prefix="/posts", tags=["Posts"])


def _get_post_service(
    db: SupabaseClient = Depends(get_supabase),
) -> PostService:
    # Create a lightweight wrapper around the already-initialised client
    supabase_wrapper = SupabaseService.__new__(SupabaseService)
    supabase_wrapper.client = db

    notification_repo = NotificationRepository(supabase_wrapper)

    return PostService(
        storage_service=StorageService(),
        face_engine=FaceEngine(),
        description_engine=DescriptionEngine(),
        lost_repository=LostRepository(supabase_wrapper),
        found_repository=FoundRepository(supabase_wrapper),
        match_service=MatchService(db),
        notification_service=NotificationService(notification_repo),
    )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post(
    "/analyze",
    response_model=PostProcessResponse,
    summary="Queue a person post for AI processing",
)
async def analyze_post(
    payload: PostCreateRequest,
    service: PostService = Depends(_get_post_service),
    user_id: str = Depends(get_current_user_id),
) -> PostProcessResponse:
    """
    Accept a new person post and enqueue it for background AI processing
    (face embedding + NLP keyword extraction).
    """
    # NOTE: actual background processing will be added in the AI module phase
    return PostProcessResponse(
        status="processing_queued",
        post_id=payload.post_id,
        face_detected=False,
        keywords_extracted=0,
        message="Post queued for AI processing",
    )


@router.post(
    "/search-face",
    response_model=FaceSearchResponse,
    summary="Search for similar faces by image URL",
)
async def search_face(
    payload: FaceSearchRequest,
    service: PostService = Depends(_get_post_service),
    user_id: str = Depends(get_current_user_id),
) -> FaceSearchResponse:
    """
    Vector-similarity face search using pgvector.
    Requires an image URL containing a detectable face.
    """
    # NOTE: actual AI face extraction will be added in the AI module phase
    return FaceSearchResponse(
        matches=[],
        query_processed=False,
        message="AI module not yet connected – face search placeholder",
    )


@router.get(
    "/unprocessed",
    summary="List posts pending AI processing",
)
async def list_unprocessed(
    service: PostService = Depends(_get_post_service),
    user_id: str = Depends(get_current_user_id),
) -> Dict[str, Any]:
    """Return all posts that have not yet been processed by the AI pipeline."""
    posts = await service.get_unprocessed_posts()
    return {"posts": posts, "count": len(posts)}
