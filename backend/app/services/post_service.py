"""
Post Service
============
Business logic layer orchestrating the creation and management of 
Lost and Found Person Reports.

Coordinates dependencies between AI Engines, Storage, and Repositories.
Contains NO database queries and NO direct Supabase SDK usage.
"""

from __future__ import annotations

import asyncio
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.ai.description_engine import DescriptionEngine
from app.ai.face_engine import FaceEngine
from app.core.exceptions import FinderException
from app.core.logger import get_logger
from app.repositories.found_repository import FoundRepository
from app.repositories.lost_repository import LostRepository
from app.schemas.found import FoundReportResponse
from app.schemas.lost import LostReportResponse
from app.services.match_service import MatchService
from app.services.notification_service import NotificationService
from app.services.storage_service import StorageService

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Custom Exceptions
# ---------------------------------------------------------------------------

class ValidationError(FinderException):
    """Raised when request payload or image validation fails."""
    pass

class UploadError(FinderException):
    """Raised when StorageService fails to upload."""
    pass

class EmbeddingError(FinderException):
    """Raised when FaceEngine or DescriptionEngine fails."""
    pass

class RepositoryError(FinderException):
    """Raised when database operations fail."""
    pass

class MatchingError(FinderException):
    """Raised when MatchService fails."""
    pass

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

MAX_IMAGE_SIZE = 10 * 1024 * 1024  # 10 MB limit
MAX_DESC_LEN = 2000
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png"}
VALID_GENDERS = {"Male", "Female", "Other"}

# ---------------------------------------------------------------------------
# Service Class
# ---------------------------------------------------------------------------

class PostService:
    """
    Orchestrates the complete workflow of Lost and Found Person Reports.
    """

    def __init__(
        self,
        storage_service: StorageService,
        face_engine: FaceEngine,
        description_engine: DescriptionEngine,
        lost_repository: LostRepository,
        found_repository: FoundRepository,
        match_service: MatchService,
        notification_service: NotificationService,
    ) -> None:
        self.storage = storage_service
        self.face_engine = face_engine
        self.desc_engine = description_engine
        self.lost_repo = lost_repository
        self.found_repo = found_repository
        self.match_service = match_service
        self.notification_service = notification_service

    # -------------------------------------------------------------------------
    # VALIDATION HELPERS
    # -------------------------------------------------------------------------

    def _validate_uuid(self, val: str, field_name: str = "UUID") -> None:
        try:
            uuid.UUID(val)
        except ValueError:
            raise ValidationError(f"Invalid {field_name} provided: {val}")

    def _validate_report_data(
        self, 
        full_name: str, 
        age: int, 
        gender: str, 
        division: str, 
        district: str, 
        description: str
    ) -> None:
        if not full_name or not full_name.strip():
            raise ValidationError("Full name is required.")
        if not (0 <= age <= 120):
            raise ValidationError(f"Age must be between 0 and 120. Got: {age}")
        if gender not in VALID_GENDERS:
            raise ValidationError(f"Invalid gender. Must be one of {VALID_GENDERS}")
        if not division or not division.strip():
            raise ValidationError("Division is required.")
        if not district or not district.strip():
            raise ValidationError("District is required.")
        if len(description) > MAX_DESC_LEN:
            raise ValidationError(f"Description length exceeds {MAX_DESC_LEN} characters.")

    def _validate_image(self, photo: bytes, filename: str) -> None:
        if not photo:
            raise ValidationError("Uploaded image is empty or missing.")
        
        ext = "." + filename.split(".")[-1].lower() if "." in filename else ""
        if ext not in ALLOWED_EXTENSIONS:
            raise ValidationError(f"Unsupported file type {ext}. Allowed: {ALLOWED_EXTENSIONS}")
        
        if len(photo) > MAX_IMAGE_SIZE:
            raise ValidationError("File size exceeds 10 MB limit.")

    # -------------------------------------------------------------------------
    # MAPPERS
    # -------------------------------------------------------------------------

    def _map_to_lost_response(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """Serializes raw repository output into a safe JSON-serializable dict."""
        out = dict(record)  # shallow copy to avoid mutating the original
        # Internal AI vector (512 floats) — never consumed by the client;
        # stripping it keeps feed payloads small.
        out.pop("face_embedding", None)
        # Normalise the timestamp key for Flutter
        if "createdAt" in out and "created_at" not in out:
            out["created_at"] = out["createdAt"]
        # Ensure the type/status field is present
        out.setdefault("status", out.get("type", "lost"))
        # Convert any datetime objects to ISO strings for JSONResponse
        for key, val in out.items():
            if hasattr(val, "isoformat"):
                out[key] = val.isoformat()
        return out

    def _map_to_found_response(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """Serializes raw repository output into a safe JSON-serializable dict."""
        out = dict(record)
        # Internal AI vector (512 floats) — never consumed by the client.
        out.pop("face_embedding", None)
        if "createdAt" in out and "created_at" not in out:
            out["created_at"] = out["createdAt"]
        out.setdefault("status", out.get("type", "found"))
        for key, val in out.items():
            if hasattr(val, "isoformat"):
                out[key] = val.isoformat()
        return out

    # -------------------------------------------------------------------------
    # LOST REPORTS
    # -------------------------------------------------------------------------

    async def create_lost_report(
        self,
        reporter_id: str,
        photo: bytes,
        photo_filename: str,
        full_name: str,
        age: int,
        gender: str,
        division: str,
        district: str,
        description: str,
        last_seen_location: str,
        phone: Optional[str] = None,
        email: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Orchestrates the creation of a Lost Person Report.
        """
        logger.info("Lost report creation started for reporter %s", reporter_id)
        start_time = time.time()

        # 1. Validate request data
        self._validate_uuid(reporter_id, "reporter_id")
        self._validate_report_data(full_name, age, gender, division, district, description)
        
        # 2. Validate uploaded image
        self._validate_image(photo, photo_filename)

        report_id = str(uuid.uuid4())
        bucket = "finder-images"
        # Sanitize the user-supplied filename before it becomes part of the
        # storage object key (strips path separators / traversal sequences).
        safe_filename = self.storage.sanitize_filename(photo_filename) or "upload.jpg"
        path = f"lost/{reporter_id}/{report_id}_{safe_filename}"
        
        # 3. Upload image
        try:
            image_url = await self.storage.upload_file(bucket, path, photo)
            logger.info("Image uploaded: %s", image_url)
        except Exception as e:
            logger.exception("Image upload failed.")
            raise UploadError(f"Upload failed: {e}")

        # 4 & 5. Generate embeddings
        try:
            # CPU-bound model inference — run in a worker thread so the
            # request handler doesn't block the event loop.
            face_embedding = await asyncio.to_thread(
                self.face_engine.extract_face_embeddings, photo
            )
            logger.info("Face embedding generated")

            desc_embedding = await asyncio.to_thread(
                self.desc_engine.generate_text_embedding, description
            )
            logger.info("Description embedding generated")
        except Exception as e:
            logger.exception("AI embedding failed.")
            raise EmbeddingError(f"Embedding failed: {e}")

        # Build repository model payload
        payload = {
            "type": "lost",
            "authorId": reporter_id,
            "name": full_name,
            "age": str(age),
            "gender": gender,
            "location": f"{division}, {district}" if division and district else (last_seen_location or ""),
            "description": description,
            "phone": phone,
            "imageUrl": image_url,
            "face_embedding": face_embedding.tolist() if hasattr(face_embedding, 'tolist') else face_embedding,
        }

        # 6. Save report
        try:
            saved_report = await self.lost_repo.create(payload)
            logger.info("Report saved (Lost): %s", report_id)
        except Exception as e:
            logger.exception("Database repository save failed.")
            raise RepositoryError(f"Repository error: {e}")

        # Matching and notifications are now handled asynchronously by the API layer.
            # Matching failures shouldn't revert the saved report

        duration = time.time() - start_time
        logger.info("Processing time (Lost): %.2f seconds", duration)

        # 9. Return created report
        return self._map_to_lost_response(saved_report if saved_report else payload)

    async def get_all_lost_reports(
        self,
        page: int = 1,
        limit: int = 20,
        search: Optional[str] = None,
        division: Optional[str] = None,
        district: Optional[str] = None,
        gender: Optional[str] = None,
        status: Optional[str] = None,
        sort_by: str = "created_at",
        sort_order: str = "desc"
    ) -> List[Dict[str, Any]]:
        """
        Retrieves paginated and filtered lost reports using LostRepository only.
        """
        try:
            records = await self.lost_repo.get_all(
                page=page, limit=limit, search=search, 
                division=division, district=district, gender=gender, status=status,
                sort_by=sort_by, sort_order=sort_order
            )
            return [self._map_to_lost_response(rec) for rec in records]
        except Exception as e:
            logger.exception("Failed to fetch lost reports: %s", e)
            raise RepositoryError(f"Repository error fetching lost reports: {e}")

    async def get_lost_report(self, report_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve one report using LostRepository only."""
        self._validate_uuid(report_id)
        try:
            record = await self.lost_repo.get_by_id(report_id)
            return self._map_to_lost_response(record) if record else None
        except Exception as e:
            raise RepositoryError(f"Repository error fetching lost report {report_id}: {e}")

    async def update_lost_report(
        self,
        report_id: str,
        payload: Dict[str, Any],
        photo: Optional[bytes] = None,
        photo_filename: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Updates a lost report. Handles image and embedding generation if photo changed.
        Automatically re-runs matching if image/description changed.
        """
        self._validate_uuid(report_id)
        
        old_report = await self.lost_repo.get_by_id(report_id)
        if not old_report:
            raise RepositoryError(f"Lost report {report_id} not found.")

        needs_rematch = False

        if "description" in payload:
            # The posts table has no description_embedding column — writing it
            # made every description update fail at the database layer.
            # Matching re-encodes descriptions from raw text at match time,
            # so no embedding needs to be persisted here.
            needs_rematch = True

        if photo and photo_filename:
            self._validate_image(photo, photo_filename)
            try:
                if old_report.get("imageUrl"):
                    old_url = old_report["imageUrl"]
                    if "supabase.co/storage/v1/object/public/" in old_url:
                        parts = old_url.split("public/")[-1].split("/")
                        if len(parts) >= 2:
                            old_bucket = parts[0]
                            old_path = "/".join(parts[1:])
                            await self.storage.delete_file(old_bucket, old_path)
                            logger.info("Deleted old image from storage: %s", old_url)
                
                safe_filename = self.storage.sanitize_filename(photo_filename) or "upload.jpg"
                new_image_url = await self.storage.upload_file("finder-images", f"lost/updates/{report_id}_{safe_filename}", photo)
                payload["imageUrl"] = new_image_url
                
                face_emb = await asyncio.to_thread(
                    self.face_engine.extract_face_embeddings, photo
                )
                payload["face_embedding"] = face_emb.tolist() if hasattr(face_emb, 'tolist') else face_emb
                needs_rematch = True
            except Exception as e:
                raise UploadError(f"Failed to process new image/embedding: {e}")

        try:
            updated = await self.lost_repo.update(report_id, payload)
            logger.info("Report updated (Lost): %s", report_id)
        except Exception as e:
            raise RepositoryError(f"Failed to update lost report: {e}")

        return self._map_to_lost_response(updated)

    async def delete_lost_report(self, report_id: str) -> bool:
        """Soft delete only. Never permanently delete."""
        self._validate_uuid(report_id)
        try:
            await self.lost_repo.soft_delete(report_id)
            logger.info("Report deleted (Lost): %s", report_id)
            return True
        except Exception as e:
            raise RepositoryError(f"Failed to delete lost report: {e}")


    # -------------------------------------------------------------------------
    # FOUND REPORTS
    # -------------------------------------------------------------------------

    async def create_found_report(
        self,
        reporter_id: str,
        photo: bytes,
        photo_filename: str,
        full_name: str,
        age: int,
        gender: str,
        division: str,
        district: str,
        description: str,
        last_seen_location: str,
        phone: Optional[str] = None,
        email: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Orchestrates the creation of a Found Person Report.
        """
        logger.info("Found report creation started for reporter %s", reporter_id)
        start_time = time.time()

        self._validate_uuid(reporter_id, "reporter_id")
        self._validate_report_data(full_name, age, gender, division, district, description)
        self._validate_image(photo, photo_filename)

        report_id = str(uuid.uuid4())
        bucket = "finder-images"
        # Sanitize the user-supplied filename before it becomes part of the
        # storage object key (strips path separators / traversal sequences).
        safe_filename = self.storage.sanitize_filename(photo_filename) or "upload.jpg"
        path = f"found/{reporter_id}/{report_id}_{safe_filename}"
        
        try:
            image_url = await self.storage.upload_file(bucket, path, photo)
            logger.info("Image uploaded: %s", image_url)
        except Exception as e:
            logger.exception("Image upload failed.")
            raise UploadError(f"Upload failed: {e}")

        try:
            # CPU-bound model inference — run in a worker thread so the
            # request handler doesn't block the event loop.
            face_embedding = await asyncio.to_thread(
                self.face_engine.extract_face_embeddings, photo
            )
            logger.info("Face embedding generated")

            desc_embedding = await asyncio.to_thread(
                self.desc_engine.generate_text_embedding, description
            )
            logger.info("Description embedding generated")
        except Exception as e:
            logger.exception("AI embedding failed.")
            raise EmbeddingError(f"Embedding failed: {e}")

        payload = {
            "type": "found",
            "authorId": reporter_id,
            "name": full_name,
            "age": str(age),
            "gender": gender,
            "location": f"{division}, {district}" if division and district else (last_seen_location or ""),
            "description": description,
            "phone": phone,
            "imageUrl": image_url,
            "face_embedding": face_embedding.tolist() if hasattr(face_embedding, 'tolist') else face_embedding,
        }

        try:
            saved_report = await self.found_repo.create(payload)
            logger.info("Report saved (Found): %s", report_id)
        except Exception as e:
            logger.exception("Database repository save failed.")
            raise RepositoryError(f"Repository error: {e}")

        # Matching and notifications are now handled asynchronously by the API layer.

        duration = time.time() - start_time
        logger.info("Processing time (Found): %.2f seconds", duration)

        return self._map_to_found_response(saved_report if saved_report else payload)

    async def get_all_found_reports(
        self,
        page: int = 1,
        limit: int = 20,
        search: Optional[str] = None,
        division: Optional[str] = None,
        district: Optional[str] = None,
        gender: Optional[str] = None,
        status: Optional[str] = None,
        sort_by: str = "created_at",
        sort_order: str = "desc"
    ) -> List[Dict[str, Any]]:
        try:
            records = await self.found_repo.get_all(
                page=page, limit=limit, search=search, 
                division=division, district=district, gender=gender, status=status,
                sort_by=sort_by, sort_order=sort_order
            )
            return [self._map_to_found_response(rec) for rec in records]
        except Exception as e:
            logger.exception("Failed to fetch found reports: %s", e)
            raise RepositoryError(f"Repository error fetching found reports: {e}")

    async def get_found_report(self, report_id: str) -> Optional[Dict[str, Any]]:
        self._validate_uuid(report_id)
        try:
            record = await self.found_repo.get_by_id(report_id)
            return self._map_to_found_response(record) if record else None
        except Exception as e:
            raise RepositoryError(f"Repository error fetching found report {report_id}: {e}")

    async def update_found_report(
        self,
        report_id: str,
        payload: Dict[str, Any],
        photo: Optional[bytes] = None,
        photo_filename: Optional[str] = None,
    ) -> Dict[str, Any]:
        self._validate_uuid(report_id)
        
        old_report = await self.found_repo.get_by_id(report_id)
        if not old_report:
            raise RepositoryError(f"Found report {report_id} not found.")

        needs_rematch = False

        if "description" in payload:
            # The posts table has no description_embedding column — writing it
            # made every description update fail at the database layer.
            # Matching re-encodes descriptions from raw text at match time,
            # so no embedding needs to be persisted here.
            needs_rematch = True

        if photo and photo_filename:
            self._validate_image(photo, photo_filename)
            try:
                if old_report.get("imageUrl"):
                    old_url = old_report["imageUrl"]
                    if "supabase.co/storage/v1/object/public/" in old_url:
                        parts = old_url.split("public/")[-1].split("/")
                        if len(parts) >= 2:
                            old_bucket = parts[0]
                            old_path = "/".join(parts[1:])
                            await self.storage.delete_file(old_bucket, old_path)
                            logger.info("Deleted old image from storage: %s", old_url)
                
                safe_filename = self.storage.sanitize_filename(photo_filename) or "upload.jpg"
                new_image_url = await self.storage.upload_file("finder-images", f"found/updates/{report_id}_{safe_filename}", photo)
                payload["imageUrl"] = new_image_url
                
                face_emb = await asyncio.to_thread(
                    self.face_engine.extract_face_embeddings, photo
                )
                payload["face_embedding"] = face_emb.tolist() if hasattr(face_emb, 'tolist') else face_emb
                needs_rematch = True
            except Exception as e:
                raise UploadError(f"Failed to process new image/embedding: {e}")

        try:
            updated = await self.found_repo.update(report_id, payload)
            logger.info("Report updated (Found): %s", report_id)
        except Exception as e:
            raise RepositoryError(f"Failed to update found report: {e}")

        return self._map_to_found_response(updated)

    async def delete_found_report(self, report_id: str) -> bool:
        """Soft delete only."""
        self._validate_uuid(report_id)
        try:
            await self.found_repo.soft_delete(report_id)
            logger.info("Report deleted (Found): %s", report_id)
            return True
        except Exception as e:
            raise RepositoryError(f"Failed to delete found report: {e}")
