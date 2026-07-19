"""
Notification API Router
=======================
Handles HTTP requests for retrieving and managing in-app notifications.
Delegates all business logic to NotificationService.
"""

from __future__ import annotations

import logging
from typing import Annotated, Optional

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
)
from fastapi.responses import JSONResponse

from app.core.responses import success_response
from app.dependencies.deps import get_current_user_id, get_supabase
from app.repositories.notification_repository import NotificationRepository
from app.services.notification_service import (
    NotificationNotFoundException,
    NotificationService,
)
from app.services.supabase_service import SupabaseService

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Notifications"])

# ---------------------------------------------------------------------------
# Dependencies
# ---------------------------------------------------------------------------

def get_notification_service(db=Depends(get_supabase)) -> NotificationService:
    """
    Dependency provider for NotificationService.
    Wraps the DI-injected Supabase client instead of creating a second
    client per request (same pattern as api/lost.py / api/found.py).
    """
    supabase_wrapper = SupabaseService.__new__(SupabaseService)
    supabase_wrapper.client = db
    repo = NotificationRepository(supabase_wrapper)
    return NotificationService(repo)

_NotificationServiceDep = Annotated[NotificationService, Depends(get_notification_service)]
_UserIdDep = Annotated[str, Depends(get_current_user_id)]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _verify_ownership(
    notification_id: str, 
    user_id: str, 
    service: NotificationService
) -> None:
    """
    Verifies that the requested notification belongs to the authenticated user.
    Raises 403 Forbidden or 404 Not Found if verification fails.
    """
    try:
        notification = await service.get_notification(notification_id)
        if notification.user_id != user_id:
            logger.warning("User %s attempted to access notification %s belonging to %s", 
                           user_id, notification_id, notification.user_id)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden: You cannot access this notification."
            )
    except NotificationNotFoundException:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found."
        )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get(
    "/",
    status_code=status.HTTP_200_OK,
    summary="List User Notifications",
)
async def list_notifications(
    user_id: _UserIdDep,
    service: _NotificationServiceDep,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    unread_only: bool = Query(False),
    notification_type: Optional[str] = Query(None),
    sort_by: str = Query("created_at"),
    sort_order: str = Query("desc"),
) -> JSONResponse:
    """
    Returns a paginated list of notifications for the authenticated user.
    """
    logger.info("Notification list requested by user %s", user_id)
    results = await service.get_user_notifications(
        user_id=user_id,
        unread_only=unread_only,
        notification_type=notification_type,
        page=page,
        limit=limit,
        sort=sort_order,
    )
    
    # ``mode="json"`` converts datetime fields to ISO strings — plain
    # ``model_dump()`` would put a datetime into JSONResponse and crash.
    return success_response(
        data=[r.model_dump(mode="json") for r in results],
        message="Notifications fetched successfully.",
    )


@router.put(
    "/read-all",
    status_code=status.HTTP_200_OK,
    summary="Mark All Notifications as Read",
)
async def mark_all_as_read(
    user_id: _UserIdDep,
    service: _NotificationServiceDep,
) -> JSONResponse:
    """
    Marks all unread notifications belonging to the authenticated user as read.
    """
    logger.info("All notifications marked as read requested by user %s", user_id)
    await service.mark_all_as_read(user_id)
    
    return success_response(
        data={},
        message="All notifications marked as read."
    )


@router.get(
    "/unread-count",
    status_code=status.HTTP_200_OK,
    summary="Get Unread Notification Count",
)
async def get_unread_count(
    user_id: _UserIdDep,
    service: _NotificationServiceDep,
) -> JSONResponse:
    """
    Retrieves the total count of unread notifications for the authenticated user.
    """
    logger.info("Unread count requested by user %s", user_id)
    result = await service.get_unread_count(user_id)
    
    # NotificationService.get_unread_count returns {"unread_count": int}
    return success_response(
        data={"count": result.get("unread_count", 0)},
        message="Unread count fetched successfully."
    )


@router.get(
    "/{notification_id}",
    status_code=status.HTTP_200_OK,
    summary="Get a Single Notification",
)
async def get_notification(
    notification_id: str,
    user_id: _UserIdDep,
    service: _NotificationServiceDep,
) -> JSONResponse:
    """
    Retrieves a single notification by its ID.
    Validates ownership to ensure users can only access their own notifications.
    """
    await _verify_ownership(notification_id, user_id, service)
    
    logger.info("Notification retrieved: %s by user %s", notification_id, user_id)
    # Re-fetch is cheap since we just verified it (could optimize by returning from verify)
    notification = await service.get_notification(notification_id)
    
    return success_response(
        data=notification.model_dump(mode="json"),
        message="Notification fetched successfully."
    )


@router.put(
    "/{notification_id}/read",
    status_code=status.HTTP_200_OK,
    summary="Mark Notification as Read",
)
async def mark_notification_as_read(
    notification_id: str,
    user_id: _UserIdDep,
    service: _NotificationServiceDep,
) -> JSONResponse:
    """
    Marks a single notification as read.
    """
    await _verify_ownership(notification_id, user_id, service)
    
    logger.info("Notification marked as read: %s by user %s", notification_id, user_id)
    updated_notification = await service.mark_as_read(notification_id)
    
    return success_response(
        data=updated_notification.model_dump(mode="json"),
        message="Notification marked as read successfully."
    )


@router.delete(
    "/{notification_id}",
    status_code=status.HTTP_200_OK,
    summary="Soft Delete a Notification",
)
async def delete_notification(
    notification_id: str,
    user_id: _UserIdDep,
    service: _NotificationServiceDep,
) -> JSONResponse:
    """
    Soft deletes a single notification belonging to the authenticated user.
    """
    await _verify_ownership(notification_id, user_id, service)
    
    logger.info("Notification deleted: %s by user %s", notification_id, user_id)
    await service.delete_notification(notification_id)
    
    return success_response(
        data={},
        message="Notification deleted successfully."
    )
