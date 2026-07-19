"""
Standardized JSON responses generator module.
"""
from typing import Any, Optional
from fastapi.responses import JSONResponse

def success_response(data: Any, message: str = "Success", status_code: int = 200) -> JSONResponse:
    """
    Standard envelope format for successful responses.
    """
    return JSONResponse(
        status_code=status_code,
        content={
            "success": True,
            "message": message,
            "data": data
        }
    )


def error_response(message: str, error_details: Optional[Any] = None, status_code: int = 400) -> JSONResponse:
    """
    Standard envelope format for error responses.
    """
    return JSONResponse(
        status_code=status_code,
        content={
            "success": False,
            "message": message,
            "details": error_details
        }
    )
