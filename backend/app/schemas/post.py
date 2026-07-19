"""
Post Schemas
Request / Response Pydantic models for person-post endpoints.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------

class PostCreateRequest(BaseModel):
    """Payload sent when a new person post is created and queued for AI."""

    post_id: str = Field(..., alias="postId")
    image_url: str = Field(..., alias="imageUrl")
    description: str = ""
    type: str  # "lost" | "found"
    name: str
    age: Optional[str] = None
    gender: Optional[str] = None
    location: Optional[str] = None
    phone: Optional[str] = None
    author_id: str = Field(..., alias="authorId")

    model_config = {"populate_by_name": True}


class FaceSearchRequest(BaseModel):
    """Face-similarity search by image URL."""

    image_url: str = Field(..., alias="imageUrl")
    threshold: float = Field(default=0.5, ge=0.0, le=1.0)
    limit: int = Field(default=5, ge=1, le=50)

    model_config = {"populate_by_name": True}


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------

class PostProcessResponse(BaseModel):
    status: str
    post_id: str = Field(..., alias="postId")
    face_detected: bool = False
    keywords_extracted: int = 0
    message: str = ""

    model_config = {"populate_by_name": True}


class FaceMatchItem(BaseModel):
    id: str
    similarity: float
    data: Dict[str, Any] = Field(default_factory=dict)


class FaceSearchResponse(BaseModel):
    matches: List[FaceMatchItem] = Field(default_factory=list)
    query_processed: bool
    message: str = ""
