"""
Storage Service coordinates asset uploads to Supabase Storage.
"""

import uuid
import time
import mimetypes
from typing import Optional, Dict, Any
from fastapi import UploadFile

from app.core.logger import get_logger
from app.services.supabase_service import SupabaseService

logger = get_logger(__name__)

# Constants
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png"}
ALLOWED_MIME_TYPES = {"image/jpeg", "image/jpg", "image/png"}
ALLOWED_BUCKETS = {"lost-persons", "found-persons", "documents", "finder-images"}

class StorageServiceException(Exception):
    pass

class FileValidationException(StorageServiceException):
    pass

class FileTooLargeException(FileValidationException):
    pass

class UnsupportedFileTypeException(FileValidationException):
    pass

class StorageConnectionException(StorageServiceException):
    pass

class UploadResult(str):
    """
    String subclass that acts as a URL string for backward compatibility
    with existing modules, while exposing dictionary keys for new clients.
    """
    def __new__(cls, public_url: str, bucket: str, path: str, file_size: int, content_type: str):
        obj = str.__new__(cls, public_url)
        obj.bucket = bucket
        obj.path = path
        obj.public_url = public_url
        obj.file_size = file_size
        obj.content_type = content_type
        return obj

    def keys(self):
        return ["bucket", "path", "public_url", "file_size", "content_type"]

    def __getitem__(self, key):
        if key == "bucket": return self.bucket
        if key == "path": return self.path
        if key == "public_url": return self.public_url
        if key == "file_size": return self.file_size
        if key == "content_type": return self.content_type
        if isinstance(key, slice) or isinstance(key, int):
            return super().__getitem__(key)
        raise KeyError(key)

    def get(self, key, default=None):
        try:
            return self[key]
        except KeyError:
            return default

class StorageService:
    """
    Coordinates file uploads, downloads, and link generation for Supabase storage buckets.
    """
    def __init__(self, supabase_service: Optional[SupabaseService] = None) -> None:
        self.supabase_service = supabase_service or SupabaseService()
        self.client = self.supabase_service.get_client()

    def sanitize_filename(self, filename: str) -> str:
        if not filename:
            return ""
        filename = filename.replace("../", "").replace("..\\", "")
        return "".join(c for c in filename if c.isalnum() or c in ".-_")

    def get_file_extension(self, filename: str) -> str:
        if not filename or "." not in filename:
            return ""
        return filename.rsplit(".", 1)[-1].lower()

    def generate_unique_filename(self, original_filename: str) -> str:
        ext = self.get_file_extension(original_filename)
        unique_id = str(uuid.uuid4())
        if ext:
            return f"{unique_id}.{ext}"
        return f"{unique_id}.jpg"

    def generate_file_path(self, user_id: str, unique_filename: str) -> str:
        return f"{user_id}/{unique_filename}"

    def extract_bucket_from_url(self, public_url: str) -> Optional[str]:
        if not public_url:
            return None
        parts = public_url.split("/public/")
        if len(parts) != 2:
            return None
        bucket_and_path = parts[1].split("/", 1)
        if len(bucket_and_path) > 0:
            return bucket_and_path[0]
        return None

    def extract_object_path_from_url(self, public_url: str) -> Optional[str]:
        if not public_url:
            return None
        parts = public_url.split("/public/")
        if len(parts) != 2:
            return None
        bucket_and_path = parts[1].split("/", 1)
        if len(bucket_and_path) == 2:
            return bucket_and_path[1]
        return None

    def validate_file(self, file_bytes: bytes, filename: str, content_type: str) -> None:
        if not file_bytes:
            raise FileValidationException("File is empty or missing.")
        
        file_size = len(file_bytes)
        if file_size > MAX_FILE_SIZE:
            raise FileTooLargeException(f"File size {file_size} exceeds {MAX_FILE_SIZE} bytes.")
            
        ext = self.get_file_extension(filename)
        if ext not in ALLOWED_EXTENSIONS:
            raise UnsupportedFileTypeException(f"Unsupported extension: {ext}")
            
        if content_type not in ALLOWED_MIME_TYPES:
            raise UnsupportedFileTypeException(f"Unsupported MIME type: {content_type}")

    def validate_image(self, file_bytes: bytes, filename: str, content_type: str) -> None:
        self.validate_file(file_bytes, filename, content_type)

    def validate_document(self, file_bytes: bytes, filename: str, content_type: str) -> None:
        self.validate_file(file_bytes, filename, content_type)

    def get_public_url(self, bucket_name: str, file_path: str) -> str:
        try:
            return self.client.storage.from_(bucket_name).get_public_url(file_path)
        except Exception as e:
            logger.error("Failed to generate public URL for %s/%s: %s", bucket_name, file_path, e)
            raise StorageConnectionException("Failed to generate public URL") from e

    async def file_exists(self, bucket_name: str, file_path: str) -> bool:
        try:
            directory = file_path.rsplit("/", 1)[0] if "/" in file_path else ""
            filename = file_path.rsplit("/", 1)[-1]
            files = self.client.storage.from_(bucket_name).list(directory)
            for f in files:
                if f.get("name") == filename:
                    return True
            return False
        except Exception:
            return False

    async def upload_file(self, bucket_name: str, file_path: str, file_data: bytes, content_type: str = "image/jpeg") -> UploadResult:
        """
        Uploads raw bytes to a Supabase bucket and returns an UploadResult (str/dict hybrid).
        Used by existing services.
        """
        start_time = time.time()
        logger.info("Upload started | bucket=%s | path=%s | size=%d", bucket_name, file_path, len(file_data))

        if bucket_name not in ALLOWED_BUCKETS:
            raise StorageServiceException(f"Invalid bucket: {bucket_name}")

        try:
            res = self.client.storage.from_(bucket_name).upload(
                path=file_path,
                file=file_data,
                file_options={"content-type": content_type, "upsert": "false"}
            )
            
            if hasattr(res, "error") and res.error:
                raise StorageServiceException(f"Upload failed: {res.error}")

            public_url = self.get_public_url(bucket_name, file_path)
            duration = time.time() - start_time
            logger.info("Upload completed | bucket=%s | path=%s | time=%.2fs", bucket_name, file_path, duration)

            return UploadResult(
                public_url=public_url,
                bucket=bucket_name,
                path=file_path,
                file_size=len(file_data),
                content_type=content_type
            )
        except Exception as e:
            logger.error("Upload failed | bucket=%s | path=%s | error=%s", bucket_name, file_path, str(e))
            raise StorageConnectionException(f"Failed to upload file to storage: {str(e)}") from e

    async def upload_image(self, file: UploadFile, bucket: str, user_id: str) -> UploadResult:
        """
        New workflow method that accepts a FastAPI UploadFile.
        """
        file_bytes = await file.read()
        filename = self.sanitize_filename(file.filename or "upload.jpg")
        content_type = file.content_type or mimetypes.guess_type(filename)[0] or "application/octet-stream"
        
        self.validate_image(file_bytes, filename, content_type)
        
        unique_filename = self.generate_unique_filename(filename)
        file_path = self.generate_file_path(user_id, unique_filename)
        
        return await self.upload_file(bucket, file_path, file_bytes, content_type)

    async def delete_file(self, bucket_name: str, file_path: str) -> Dict[str, bool]:
        """
        Removes file asset from storage bucket. Idempotent.
        """
        start_time = time.time()
        logger.info("Delete started | bucket=%s | path=%s", bucket_name, file_path)

        if bucket_name not in ALLOWED_BUCKETS:
            logger.warning("Delete failed | invalid bucket=%s", bucket_name)
            return {"success": False}

        try:
            exists = await self.file_exists(bucket_name, file_path)
            if not exists:
                logger.info("Delete completed | Object not found (idempotent success) | bucket=%s | path=%s", bucket_name, file_path)
                return {"success": False}

            self.client.storage.from_(bucket_name).remove([file_path])
            
            duration = time.time() - start_time
            logger.info("Delete completed | bucket=%s | path=%s | time=%.2fs", bucket_name, file_path, duration)
            return {"success": True}
        except Exception as e:
            logger.error("Delete failed | bucket=%s | path=%s | error=%s", bucket_name, file_path, str(e))
            raise StorageConnectionException(f"Failed to delete file from storage: {str(e)}") from e

    async def delete_by_public_url(self, public_url: str) -> Dict[str, bool]:
        bucket = self.extract_bucket_from_url(public_url)
        path = self.extract_object_path_from_url(public_url)
        if not bucket or not path:
            logger.warning("Delete failed | Invalid URL=%s", public_url)
            return {"success": False}
            
        return await self.delete_file(bucket, path)
