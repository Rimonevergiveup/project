"""
Found Report Pydantic schemas.
"""
from pydantic import BaseModel, Field
from typing import Optional

class FoundReportCreate(BaseModel):
    """
    Schema for creating a found report.
    """
    title: str = Field(..., max_length=100)
    description: str = Field(..., max_length=2000)
    location_name: str
    latitude: float
    longitude: float
    category: str


class FoundReportResponse(BaseModel):
    """
    Schema representing a found report response model.
    """
    id: str
    title: str
    description: str
    location_name: str
    latitude: float
    longitude: float
    category: str
    reporter_id: str
    status: str
