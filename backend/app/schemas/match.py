"""
Match Schemas
Pydantic models for match-related endpoints.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class MatchRespondRequest(BaseModel):
    """Body for confirming/rejecting a match."""

    user_id: str
    response: str = Field(..., pattern="^(confirmed|rejected)$")


class MatchItem(BaseModel):
    match_id: str
    match_type: str  # "person" | "document"
    match_score: float
    face_similarity: Optional[float] = None
    nlp_similarity: Optional[float] = None
    status: str = "pending"
    chat_enabled: bool = False
    my_post: Optional[Dict[str, Any]] = None
    matched_post: Optional[Dict[str, Any]] = None
    other_user: Optional[Dict[str, Any]] = None
    contact_shared: bool = False
    created_at: Optional[datetime] = None


class MatchListResponse(BaseModel):
    matches: List[MatchItem] = Field(default_factory=list)
    total: int = 0
