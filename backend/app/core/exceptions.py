"""
Custom application-level exception classes.
"""
from fastapi import HTTPException, status

class FinderException(Exception):
    """
    Base exception class for all custom finder app errors.
    """
    pass


class DatabaseConnectionException(FinderException):
    """
    Exception raised when the application fails to connect to Supabase database.
    """
    pass


class AIServiceException(FinderException):
    """
    Exception raised when face extraction, OCR, or embedding models fail.
    """
    pass


class AuthenticationException(HTTPException):
    """
    Exception raised for auth token validation failures.
    """
    def __init__(self, detail: str = "Invalid credentials"):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=detail,
            headers={"WWW-Authenticate": "Bearer"},
        )


class RepositoryException(FinderException):
    """Base exception for repository layer."""
    pass


class RecordNotFoundException(RepositoryException):
    """Raised when a specific record cannot be found."""
    pass


class InvalidUUIDException(RepositoryException):
    """Raised when an invalid UUID string is provided."""
    pass


class InvalidParameterException(RepositoryException):
    """Raised when pagination or sort parameters are invalid."""
    pass


class DuplicateMatchException(RepositoryException):
    """Raised when attempting to insert a match that already exists."""
    pass
