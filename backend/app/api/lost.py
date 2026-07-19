"""
Lost Reports API Router
=======================
Handles HTTP requests for Lost Person Reports.
Delegates all business logic to PostService.
"""

from __future__ import annotations

from typing import Annotated, Optional

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
    BackgroundTasks,
)
from fastapi.responses import JSONResponse

from app.core.responses import success_response
from app.dependencies.deps import get_current_user_id, get_supabase
from app.services.post_service import PostService

# Internal dependencies for initializing PostService
from app.services.storage_service import StorageService
from app.ai.face_engine import FaceEngine
from app.ai.description_engine import DescriptionEngine
from app.repositories.lost_repository import LostRepository
from app.repositories.found_repository import FoundRepository
from app.repositories.notification_repository import NotificationRepository
from app.services.match_service import MatchService
from app.services.notification_service import NotificationService
from app.services.supabase_service import SupabaseService
from app.core.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(tags=["Lost Person Reports"])

# ---------------------------------------------------------------------------
# Dependencies
# ---------------------------------------------------------------------------

def get_post_service(db=Depends(get_supabase)) -> PostService:
    """
    Dependency provider for PostService. 
    Initializes all required service and repository singletons.
    Uses the centralized Supabase client from the dependency injection system.
    """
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


_PostServiceDep = Annotated[PostService, Depends(get_post_service)]
_UserIdDep = Annotated[str, Depends(get_current_user_id)]


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post(
    "/",
    status_code=status.HTTP_201_CREATED,
    summary="Create Lost Person Report",
)
async def create_lost_report(
    user_id: _UserIdDep,
    service: _PostServiceDep,
    full_name: str = Form(..., min_length=1),
    age: int = Form(..., ge=0, le=120),
    gender: str = Form(...),
    division: str = Form(..., min_length=1),
    district: str = Form(..., min_length=1),
    description: str = Form(..., min_length=1),
    last_seen_location: Optional[str] = Form(""),
    last_seen_date: Optional[str] = Form(""),
    contact_number: Optional[str] = Form(None),
    image: UploadFile = File(...),
    background_tasks: BackgroundTasks = BackgroundTasks(),
) -> JSONResponse:
    """
    Creates a new Lost Person Report.
    The photo is uploaded and processed by AI engines via the Service Layer.
    """
    photo_bytes = await image.read()
    
    # Optionally embed last_seen_date into description if provided
    final_description = description
    if last_seen_date:
        final_description = f"{description} (Last seen on: {last_seen_date})"

    result = await service.create_lost_report(
        reporter_id=user_id,
        photo=photo_bytes,
        photo_filename=image.filename or "upload.jpg",
        full_name=full_name,
        age=age,
        gender=gender,
        division=division,
        district=district,
        description=final_description,
        last_seen_location=last_seen_location,
        phone=contact_number,
        email=None,
    )
    
    # Trigger AI matching asynchronously
    if result and "id" in result:
        background_tasks.add_task(
            service.match_service.find_matches_for_person,
            report_id=result["id"],
            is_lost=True
        )
    
    return success_response(
        data=result,
        message="Lost report created successfully.",
        status_code=status.HTTP_201_CREATED,
    )


@router.get(
    "/",
    status_code=status.HTTP_200_OK,
    summary="List Lost Reports",
)
async def list_lost_reports(
    user_id: _UserIdDep,
    service: _PostServiceDep,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None),
    division: Optional[str] = Query(None),
    district: Optional[str] = Query(None),
    gender: Optional[str] = Query(None),
    report_status: Optional[str] = Query(None, alias="status"),
    sort_by: str = Query("created_at"),
    sort_order: str = Query("desc"),
) -> JSONResponse:
    """
    Returns a paginated list of lost reports with optional filtering.
    """
    results = await service.get_all_lost_reports(
        page=page,
        limit=limit,
        search=search,
        division=division,
        district=district,
        gender=gender,
        status=report_status,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    
    return success_response(
        data=results, 
        message="Reports fetched successfully."
    )


@router.get(
    "/{report_id}",
    status_code=status.HTTP_200_OK,
    summary="Get Lost Report",
)
async def get_lost_report(
    report_id: str,
    user_id: _UserIdDep,
    service: _PostServiceDep,
) -> JSONResponse:
    """
    Returns a single lost report by ID.
    """
    report = await service.get_lost_report(report_id)
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lost report not found."
        )
        
    return success_response(
        data=report, 
        message="Report fetched successfully."
    )


@router.put(
    "/{report_id}",
    status_code=status.HTTP_200_OK,
    summary="Update Lost Report",
)
async def update_lost_report(
    report_id: str,
    user_id: _UserIdDep,
    service: _PostServiceDep,
    full_name: Optional[str] = Form(None),
    age: Optional[int] = Form(None, ge=0, le=120),
    gender: Optional[str] = Form(None),
    division: Optional[str] = Form(None),
    district: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    last_seen_location: Optional[str] = Form(None),
    contact_number: Optional[str] = Form(None),
    image: Optional[UploadFile] = File(None),
    background_tasks: BackgroundTasks = BackgroundTasks(),
) -> JSONResponse:
    """
    Updates an existing lost report. Re-runs face embedding if photo changes.
    """
    # Ownership check: only the author may update their report.
    existing = await service.get_lost_report(report_id)
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lost report not found."
        )
    if str(existing.get("authorId")) != str(user_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this report."
        )

    photo_bytes = None
    photo_filename = None
    if image:
        photo_bytes = await image.read()
        photo_filename = image.filename

    # Build update payload containing only provided fields.
    # NOTE: the posts table has no division/district/last_seen_location
    # columns — location is stored combined (same as the create flow), and
    # age is a text column.
    location_value = None
    if division and district:
        location_value = f"{division}, {district}"
    elif last_seen_location:
        location_value = last_seen_location

    payload = {
        "name": full_name,
        "age": str(age) if age is not None else None,
        "gender": gender,
        "location": location_value,
        "description": description,
        "phone": contact_number,
    }
    payload = {k: v for k, v in payload.items() if v is not None}

    # The service will throw a RepositoryError if the record is missing, 
    # but we can let the global exception handler map that to 404, or catch it manually.
    try:
        updated = await service.update_lost_report(
            report_id=report_id,
            payload=payload,
            photo=photo_bytes,
            photo_filename=photo_filename
        )
        
        # Trigger AI matching asynchronously if description or image might have changed
        if description or image:
            background_tasks.add_task(
                service.match_service.find_matches_for_person,
                report_id=report_id,
                is_lost=True
            )
            
        return success_response(
            data=updated, 
            message="Lost report updated successfully."
        )
    except Exception as e:
        # Assuming we bubble it up, but if we want to ensure 404 on missing record:
        if "not found" in str(e).lower():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Lost report not found."
            )
        raise e


@router.delete(
    "/{report_id}",
    status_code=status.HTTP_200_OK,
    summary="Soft Delete Lost Report",
)
async def delete_lost_report(
    report_id: str,
    user_id: _UserIdDep,
    service: _PostServiceDep,
) -> JSONResponse:
    """
    Soft deletes a lost report.
    """
    # Ownership check: only the author may delete their report.
    existing = await service.get_lost_report(report_id)
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lost report not found."
        )
    if str(existing.get("authorId")) != str(user_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this report."
        )

    try:
        await service.delete_lost_report(report_id)
        return success_response(
            data={}, 
            message="Lost report deleted successfully."
        )
    except Exception as e:
        if "not found" in str(e).lower():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Lost report not found."
            )
        raise e
