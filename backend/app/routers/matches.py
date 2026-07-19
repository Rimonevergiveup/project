"""
Match Router
Endpoints for viewing and responding to AI matches.
"""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends
from supabase import Client as SupabaseClient

from app.dependencies.deps import get_current_user_id, get_supabase
from app.schemas.match import MatchListResponse, MatchRespondRequest
from app.services.match_service import MatchService
from app.services.notification_service import NotificationService

router = APIRouter(prefix="/matches", tags=["Matches"])


def _get_match_service(
    db: SupabaseClient = Depends(get_supabase),
) -> MatchService:
    return MatchService(db)


def _get_notification_service(
    db: SupabaseClient = Depends(get_supabase),
) -> NotificationService:
    return NotificationService(db)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get(
    "/",
    response_model=MatchListResponse,
    summary="List my matches",
)
async def list_my_matches(
    user_id: str = Depends(get_current_user_id),
    service: MatchService = Depends(_get_match_service),
) -> MatchListResponse:
    """Return all AI matches (person + document) for the authenticated user."""
    matches = await service.list_user_matches(user_id)
    return MatchListResponse(matches=matches, total=len(matches))


@router.post(
    "/{match_id}/respond",
    summary="Confirm or reject a match",
)
async def respond_to_match(
    match_id: str,
    body: MatchRespondRequest,
    service: MatchService = Depends(_get_match_service),
    notif_service: NotificationService = Depends(_get_notification_service),
) -> Dict[str, Any]:
    """
    Accept ``{"user_id": "...", "response": "confirmed"|"rejected"}``
    to confirm or reject a match.
    """
    match_data = await service.respond_to_match(match_id, body.user_id, body.response)

    # Notify the other party
    other_user_id = (
        match_data["user_id_2"]
        if match_data["user_id_1"] == body.user_id
        else match_data["user_id_1"]
    )

    if body.response == "confirmed":
        await notif_service.create(
            other_user_id,
            "✅ Match Confirmed!",
            "The other person confirmed this match. Contact information is now shared.",
            {"type": "match_confirmed", "match_id": match_id},
        )
    else:
        await notif_service.create(
            other_user_id,
            "❌ Match Declined",
            "The other person declined this match.",
            {"type": "match_rejected", "match_id": match_id},
        )

    return {"status": "success", "message": f"Match {body.response}"}


@router.post(
    "/{match_id}/enable-chat",
    summary="Enable chat and share contact",
)
async def enable_chat(
    match_id: str,
    user_id: str = Depends(get_current_user_id),
    service: MatchService = Depends(_get_match_service),
    notif_service: NotificationService = Depends(_get_notification_service),
) -> Dict[str, Any]:
    """Enable chat and share contact information for a match."""
    match_data = await service.enable_chat(match_id, user_id)

    other_user_id = (
        match_data["user_id_2"]
        if match_data["user_id_1"] == user_id
        else match_data["user_id_1"]
    )

    await notif_service.create(
        other_user_id,
        "📱 Contact Information Shared!",
        "The other person shared their contact. You can now communicate directly.",
        {"type": "contact_shared", "match_id": match_id},
    )

    return {"status": "success", "message": "Chat enabled and contact shared"}
