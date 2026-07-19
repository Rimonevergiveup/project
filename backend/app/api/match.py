"""
Match Confirmation API Router
=============================
Handles HTTP requests for user review of potential matches.
Users can confirm or reject existing matches.
"""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.api.notification import get_notification_service
from app.core.exceptions import RecordNotFoundException
from app.core.responses import success_response
from app.dependencies.deps import get_current_user_id, get_supabase
from app.services.match_service import MatchService, MatchServiceError
from app.services.notification_service import NotificationService

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Matches"])

# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class MatchConfirmRequest(BaseModel):
    """Payload for confirming or rejecting a match."""
    status: str  # "confirmed" or "rejected"


# ---------------------------------------------------------------------------
# Dependencies
# ---------------------------------------------------------------------------

def get_match_service(db=Depends(get_supabase)) -> MatchService:
    """Dependency provider for MatchService."""
    return MatchService(db=db)


_MatchServiceDep = Annotated[MatchService, Depends(get_match_service)]
_NotificationServiceDep = Annotated[NotificationService, Depends(get_notification_service)]
_UserIdDep = Annotated[str, Depends(get_current_user_id)]


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post(
    "/confirm/{match_id}",
    status_code=status.HTTP_200_OK,
    summary="Confirm or Reject Match",
)
async def confirm_match(
    match_id: str,
    payload: MatchConfirmRequest,
    user_id: _UserIdDep,
    match_service: _MatchServiceDep,
    notification_service: _NotificationServiceDep,
) -> JSONResponse:
    """
    Confirms or rejects a potential match.
    Updates the match status and dispatches an in-app notification.
    """
    logger.info(
        "Match confirmation requested | match_id=%s | status=%s | user_id=%s",
        match_id, payload.status, user_id
    )

    try:
        updated_match = await match_service.confirm_match(
            match_id=match_id,
            user_id=user_id,
            status=payload.status,
            notification_service=notification_service,
        )
        
        # Prepare success response according to instruction format
        action_msg = "confirmed" if payload.status == "confirmed" else "rejected"
        return success_response(
            data=updated_match,
            message=f"Match {action_msg}"
        )

    except ValueError as ve:
        # Status validation error from service
        logger.warning("Invalid match status provided: %s", ve)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(ve)
        )
        
    except RecordNotFoundException:
        logger.warning("Match not found | match_id=%s", match_id)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Match not found."
        )
        
    except MatchServiceError as mse:
        error_msg = str(mse).lower()
        if "already" in error_msg:
            # 409 Conflict if already confirmed/rejected
            logger.warning("Match conflict | match_id=%s | error=%s", match_id, mse)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=str(mse)
            )
        else:
            # General MatchService error
            logger.error("MatchServiceError: %s", mse)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(mse)
            )
    except Exception as e:
        logger.exception("Unexpected error confirming match.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error while processing match."
        )

@router.get(
    "/{match_id}",
    status_code=status.HTTP_200_OK,
    summary="Get Match Details (Validation)",
)
async def get_match(
    match_id: str,
    user_id: _UserIdDep,
    match_service: _MatchServiceDep,
) -> JSONResponse:
    """
    Retrieves match details for validation before navigating to Connect Screen.
    Returns 404 if the match has been deleted, expired, or rejected.
    """
    logger.info("Match validation requested | match_id=%s | user_id=%s", match_id, user_id)
    
    # We use a repository call to fetch the match.
    # match_service doesn't currently expose a direct get_by_id, so we can fetch via repo
    try:
        # Assuming MatchRepository has get_by_id or similar.
        # But wait, match_service has `match_repo`. We can do `match_service.repo.get_by_id(match_id)`
        # or better yet, since we don't have the exact method signature here, I should add a wrapper to match_service.
        # I'll call a new method `get_valid_match_for_user(match_id, user_id)` on match_service.
        
        match_data = await match_service.get_full_match_details(match_id, user_id)
        
        if not match_data:
            # We explicitly want to fail with 404 here
            logger.warning("Match validation failed (not found or invalid) | match_id=%s", match_id)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="This match is no longer available."
            )
            
        return success_response(
            data=match_data,
            message="Match is valid."
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error validating match: %s", match_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to validate match."
        )
