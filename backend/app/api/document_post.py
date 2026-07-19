"""
Document Post API Router
Handles HTTP requests for Lost and Found Documents.
"""
from __future__ import annotations

from typing import Annotated, Optional

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Query,
    UploadFile,
    status,
    BackgroundTasks,
)
from fastapi.responses import JSONResponse

from app.core.responses import success_response
from app.dependencies.deps import get_current_user_id, get_supabase
from app.repositories.document_repository import DocumentRepository
from app.services.storage_service import StorageService
from app.services.match_service import MatchService
from app.services.supabase_service import SupabaseService
from app.core.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(tags=["Document Posts"])

def get_document_repo(db=Depends(get_supabase)) -> DocumentRepository:
    supabase_wrapper = SupabaseService.__new__(SupabaseService)
    supabase_wrapper.client = db
    return DocumentRepository(supabase_wrapper)

def get_storage_service() -> StorageService:
    return StorageService()

def get_match_service(db=Depends(get_supabase)) -> MatchService:
    return MatchService(db)

_DocRepoDep = Annotated[DocumentRepository, Depends(get_document_repo)]
_StorageDep = Annotated[StorageService, Depends(get_storage_service)]
_MatchDep = Annotated[MatchService, Depends(get_match_service)]
_UserIdDep = Annotated[str, Depends(get_current_user_id)]

@router.post(
    "/lost",
    status_code=status.HTTP_201_CREATED,
    summary="Create Lost Document Report",
)
async def create_lost_document(
    user_id: _UserIdDep,
    repo: _DocRepoDep,
    storage: _StorageDep,
    doc_type: str = Form(..., min_length=1),
    owner_name: Optional[str] = Form(""),
    doc_number: Optional[str] = Form(""),
    location: str = Form(..., min_length=1),
    date: Optional[str] = Form(""),
    phone: Optional[str] = Form(""),
    description: Optional[str] = Form(""),
    image: UploadFile = File(...),
    match_service: MatchService = Depends(get_match_service),
    background_tasks: BackgroundTasks = BackgroundTasks(),
) -> JSONResponse:
    upload_result = await storage.upload_image(
        file=image,
        bucket="finder-images",
        user_id=user_id
    )
    image_url = upload_result.public_url
    
    payload = {
        "type": "lost",
        "doc_type": doc_type,
        "owner_name": owner_name,
        "doc_number": doc_number,
        "location": location,
        "date": date,
        "phone": phone,
        "description": description,
        "imageUrl": image_url,
        "authorId": user_id
    }
    
    result = await repo.create(payload)
    
    if result and "id" in result:
        background_tasks.add_task(
            match_service.find_matches_for_document,
            doc_id=result["id"],
            is_lost=True
        )
        
    return success_response(
        data=result,
        message="Lost document report created successfully.",
        status_code=status.HTTP_201_CREATED,
    )

@router.post(
    "/found",
    status_code=status.HTTP_201_CREATED,
    summary="Create Found Document Report",
)
async def create_found_document(
    user_id: _UserIdDep,
    repo: _DocRepoDep,
    storage: _StorageDep,
    doc_type: str = Form(..., min_length=1),
    owner_name: Optional[str] = Form(""),
    doc_number: Optional[str] = Form(""),
    location: str = Form(..., min_length=1),
    date: Optional[str] = Form(""),
    phone: Optional[str] = Form(""),
    description: Optional[str] = Form(""),
    image: UploadFile = File(...),
    match_service: MatchService = Depends(get_match_service),
    background_tasks: BackgroundTasks = BackgroundTasks(),
) -> JSONResponse:
    upload_result = await storage.upload_image(
        file=image,
        bucket="finder-images",
        user_id=user_id
    )
    image_url = upload_result.public_url
    
    payload = {
        "type": "found",
        "doc_type": doc_type,
        "owner_name": owner_name,
        "doc_number": doc_number,
        "location": location,
        "date": date,
        "phone": phone,
        "description": description,
        "imageUrl": image_url,
        "authorId": user_id
    }
    
    result = await repo.create(payload)
    
    if result and "id" in result:
        background_tasks.add_task(
            match_service.find_matches_for_document,
            doc_id=result["id"],
            is_lost=False
        )
        
    return success_response(
        data=result,
        message="Found document report created successfully.",
        status_code=status.HTTP_201_CREATED,
    )

@router.get(
    "/lost",
    status_code=status.HTTP_200_OK,
    summary="List Lost Documents",
)
async def list_lost_documents(
    user_id: _UserIdDep,
    repo: _DocRepoDep,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
) -> JSONResponse:
    reports = await repo.get_all(page=page, limit=limit, type_filter="lost")
    return success_response(data=reports)

@router.get(
    "/found",
    status_code=status.HTTP_200_OK,
    summary="List Found Documents",
)
async def list_found_documents(
    user_id: _UserIdDep,
    repo: _DocRepoDep,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
) -> JSONResponse:
    reports = await repo.get_all(page=page, limit=limit, type_filter="found")
    return success_response(data=reports)

@router.delete(
    "/{report_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete Document Report",
)
async def delete_document_report(
    report_id: str,
    user_id: _UserIdDep,
    repo: _DocRepoDep,
) -> JSONResponse:
    report = await repo.get_by_id(report_id)
    if report.get("authorId") != user_id:
        return JSONResponse(
            status_code=403,
            content={"success": False, "error": {"message": "Not authorized to delete this document"}}
        )
    
    await repo.soft_delete(report_id)
    return success_response(
        data=None,
        message="Document report deleted successfully."
    )
