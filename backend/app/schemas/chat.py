from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class StartChatRequest(BaseModel):
    match_id: str
    notification_id: str


class SendMessageRequest(BaseModel):
    message_type: str = Field(default="TEXT", description="TEXT or IMAGE")
    message: Optional[str] = None
    image_url: Optional[str] = None


class MessageResponse(BaseModel):
    id: str
    conversation_id: str
    sender_id: str
    message_type: str
    message: Optional[str] = None
    image_url: Optional[str] = None
    is_read: bool
    created_at: datetime
    updated_at: datetime


class ConversationResponse(BaseModel):
    id: str
    match_id: str
    user_one: str
    user_two: str
    created_at: datetime
    updated_at: datetime
    # Expanded fields for the UI
    other_user_id: Optional[str] = None
    other_user_name: Optional[str] = None
    other_user_avatar: Optional[str] = None
    last_message: Optional[MessageResponse] = None
    unread_count: int = 0


class ConversationListResponse(BaseModel):
    conversations: List[ConversationResponse]
    total: int


class MessageListResponse(BaseModel):
    messages: List[MessageResponse]
    total: int
    has_more: bool


class UnreadCountResponse(BaseModel):
    unread_count: int
