"""
Domain Models
Python representations of the Supabase/PostgreSQL tables.
These are *not* Pydantic schemas – they are plain dataclasses
used inside services/business logic.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional


# ---------------------------------------------------------------------------
# User
# ---------------------------------------------------------------------------

@dataclass
class User:
    id: str
    uid: str
    email: str
    full_name: Optional[str] = None
    phone_number: Optional[str] = None
    district: Optional[str] = None
    profile_image_url: Optional[str] = None
    created_at: Optional[datetime] = None


# ---------------------------------------------------------------------------
# Post (person lost/found)
# ---------------------------------------------------------------------------

@dataclass
class Post:
    id: str
    type: str  # "lost" | "found"
    name: str
    location: str
    author_id: str
    age: Optional[str] = None
    gender: Optional[str] = None
    date: Optional[str] = None
    phone: Optional[str] = None
    description: Optional[str] = None
    image_url: Optional[str] = None
    support_count: int = 0
    supporters: List[str] = field(default_factory=list)
    face_embedding: Optional[List[float]] = None
    nlp_keywords: Optional[List[str]] = None
    ai_processed: bool = False
    ai_processed_at: Optional[datetime] = None
    status: str = "published"
    created_at: Optional[datetime] = None


# ---------------------------------------------------------------------------
# Document
# ---------------------------------------------------------------------------

@dataclass
class Document:
    id: str
    type: str  # "lost" | "found"
    doc_type: str  # "nid", "passport", "student_id", etc.
    location: str
    author_id: str
    owner_name: Optional[str] = None
    doc_number: Optional[str] = None
    date: Optional[str] = None
    phone: Optional[str] = None
    description: Optional[str] = None
    image_url: Optional[str] = None
    support_count: int = 0
    supporters: List[str] = field(default_factory=list)
    nlp_keywords: Optional[List[str]] = None
    ai_processed: bool = False
    ai_processed_at: Optional[datetime] = None
    status: str = "published"
    created_at: Optional[datetime] = None


# ---------------------------------------------------------------------------
# Notification
# ---------------------------------------------------------------------------

@dataclass
class Notification:
    id: str
    user_id: str
    title: str
    body: str
    data: Optional[Dict[str, Any]] = None
    is_read: bool = False
    created_at: Optional[datetime] = None


# ---------------------------------------------------------------------------
# PostMatch
# ---------------------------------------------------------------------------

@dataclass
class PostMatch:
    id: str
    post_id_1: str
    post_id_2: str
    user_id_1: str
    user_id_2: str
    match_score: float
    face_similarity: Optional[float] = None
    nlp_similarity: Optional[float] = None
    status: str = "pending"
    user_1_contact_shared: bool = False
    user_2_contact_shared: bool = False
    chat_enabled: bool = False
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


# ---------------------------------------------------------------------------
# DocumentMatch
# ---------------------------------------------------------------------------

@dataclass
class DocumentMatch:
    id: str
    doc_id_1: str
    doc_id_2: str
    user_id_1: str
    user_id_2: Optional[str] = None
    match_score: float = 0.0
    nlp_similarity: Optional[float] = None
    status: str = "pending"
    created_at: Optional[datetime] = None


# ---------------------------------------------------------------------------
# FailedAIProcessing
# ---------------------------------------------------------------------------

@dataclass
class FailedAIProcessing:
    id: str
    post_id: str
    image_url: str
    type: str
    name: str
    author_id: str
    description: Optional[str] = None
    age: Optional[str] = None
    gender: Optional[str] = None
    location: Optional[str] = None
    phone: Optional[str] = None
    retry_count: int = 0
    error_message: Optional[str] = None
    created_at: Optional[datetime] = None
    last_retry_at: Optional[datetime] = None
