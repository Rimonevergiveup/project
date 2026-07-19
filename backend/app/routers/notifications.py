"""
Notification Router
Endpoints for listing and managing user notifications.
"""

from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from supabase import Client as SupabaseClient

from app.dependencies.deps import PaginationParams, get_current_user_id, get_supabase
from app.services.notification_service import NotificationService

router = APIRouter(prefix="/notifications", tags=["Notifications"])


def _get_service(
    db: SupabaseClient = Depends(get_supabase),
) -> NotificationService:
    return NotificationService(db)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get(
    "/",
    summary="List my notifications",
)
async def list_notifications(
    unread_only: bool = False,
    pagination: PaginationParams = Depends(),
    user_id: str = Depends(get_current_user_id),
    service: NotificationService = Depends(_get_service),
) -> Dict[str, Any]:
    """List notifications for the authenticated user."""
    notifications = await service.list_for_user(
        user_id,
        limit=pagination.limit,
        offset=pagination.offset,
        unread_only=unread_only,
    )
    return {"notifications": notifications, "count": len(notifications)}


@router.post(
    "/{notification_id}/read",
    summary="Mark a notification as read",
)
async def mark_read(
    notification_id: str,
    user_id: str = Depends(get_current_user_id),
    service: NotificationService = Depends(_get_service),
) -> Dict[str, str]:
    """Mark a single notification as read."""
    await service.mark_read(notification_id)
    return {"status": "success", "message": "Notification marked as read"}


@router.post(
    "/read-all",
    summary="Mark all notifications as read",
)
async def mark_all_read(
    user_id: str = Depends(get_current_user_id),
    service: NotificationService = Depends(_get_service),
) -> Dict[str, str]:
    """Mark all notifications for the authenticated user as read."""
    await service.mark_all_read(user_id)
    return {"status": "success", "message": "All notifications marked as read"}
