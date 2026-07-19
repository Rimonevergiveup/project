import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from fastapi import UploadFile
import io

from app.services.storage_service import (
    StorageService,
    FileValidationException,
    FileTooLargeException,
    UnsupportedFileTypeException,
    StorageConnectionException,
    UploadResult
)
from app.services.supabase_service import SupabaseService

@pytest.fixture
def mock_supabase_client():
    client = MagicMock()
    client.storage.from_.return_value.get_public_url.return_value = "https://supabase.co/storage/v1/object/public/bucket/path.jpg"
    client.storage.from_.return_value.upload.return_value = MagicMock(error=None)
    client.storage.from_.return_value.remove.return_value = None
    client.storage.from_.return_value.list.return_value = [{"name": "path.jpg"}]
    return client

@pytest.fixture
def mock_supabase_service(mock_supabase_client):
    service = MagicMock(spec=SupabaseService)
    service.get_client.return_value = mock_supabase_client
    return service

@pytest.fixture
def storage_service(mock_supabase_service):
    return StorageService(supabase_service=mock_supabase_service)

@pytest.mark.asyncio
async def test_upload_file_valid(storage_service, mock_supabase_client):
    file_bytes = b"fake image content"
    result = await storage_service.upload_file("lost-persons", "user123/path.jpg", file_bytes)
    
    assert isinstance(result, UploadResult)
    assert isinstance(result, str)
    assert result == "https://supabase.co/storage/v1/object/public/bucket/path.jpg"
    assert result["bucket"] == "lost-persons"
    assert result["path"] == "user123/path.jpg"
    assert result["public_url"] == "https://supabase.co/storage/v1/object/public/bucket/path.jpg"
    assert result["file_size"] == len(file_bytes)
    
    mock_supabase_client.storage.from_.assert_called_with("lost-persons")
    mock_supabase_client.storage.from_().upload.assert_called_once()

@pytest.mark.asyncio
async def test_validate_image_invalid_extension(storage_service):
    with pytest.raises(UnsupportedFileTypeException):
        storage_service.validate_image(b"data", "file.gif", "image/gif")

@pytest.mark.asyncio
async def test_validate_image_invalid_mime(storage_service):
    with pytest.raises(UnsupportedFileTypeException):
        storage_service.validate_image(b"data", "file.jpg", "application/pdf")

@pytest.mark.asyncio
async def test_validate_image_oversized(storage_service):
    oversized_data = b"0" * (10 * 1024 * 1024 + 1)
    with pytest.raises(FileTooLargeException):
        storage_service.validate_image(oversized_data, "file.jpg", "image/jpeg")

@pytest.mark.asyncio
async def test_delete_existing_file(storage_service, mock_supabase_client):
    result = await storage_service.delete_file("lost-persons", "user123/path.jpg")
    assert result["success"] is True
    mock_supabase_client.storage.from_().remove.assert_called_with(["user123/path.jpg"])

@pytest.mark.asyncio
async def test_delete_non_existing_file(storage_service, mock_supabase_client):
    # Mock list to return empty
    mock_supabase_client.storage.from_().list.return_value = []
    
    result = await storage_service.delete_file("lost-persons", "user123/path.jpg")
    assert result["success"] is False
    # remove should not be called
    mock_supabase_client.storage.from_().remove.assert_not_called()

def test_extract_bucket_from_url(storage_service):
    url = "https://supabase.co/storage/v1/object/public/found-persons/user/123.jpg"
    assert storage_service.extract_bucket_from_url(url) == "found-persons"

def test_extract_object_path_from_url(storage_service):
    url = "https://supabase.co/storage/v1/object/public/found-persons/user/123.jpg"
    assert storage_service.extract_object_path_from_url(url) == "user/123.jpg"

def test_generate_unique_filename(storage_service):
    filename = storage_service.generate_unique_filename("test.png")
    assert filename.endswith(".png")
    assert len(filename) > 30

def test_generate_file_path(storage_service):
    path = storage_service.generate_file_path("user-id", "file.jpg")
    assert path == "user-id/file.jpg"
