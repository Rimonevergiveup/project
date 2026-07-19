"""
Chat Router
Endpoints for realtime chat messaging.
"""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends
from supabase import Client as SupabaseClient

from app.dependencies.deps import get_current_user_id, get_supabase
from app.schemas.chat import (
    ConversationListResponse,
    ConversationResponse,
    MessageListResponse,
    MessageResponse,
    SendMessageRequest,
    StartChatRequest,
    UnreadCountResponse,
)
from app.services.chat_service import ChatService

router = APIRouter(prefix="/chat", tags=["Chat"])


def _get_chat_service(
    db: SupabaseClient = Depends(get_supabase),
) -> ChatService:
    return ChatService(db)


@router.post(
    "/start",
    response_model=ConversationResponse,
    summary="Start or get a conversation for a match",
)
async def start_chat(
    body: StartChatRequest,
    user_id: str = Depends(get_current_user_id),
    service: ChatService = Depends(_get_chat_service),
) -> Dict[str, Any]:
    """Start a chat from a match. Returns existing conversation if it exists."""
    return await service.start_chat(body.match_id, user_id, body.notification_id)


@router.get(
    "/conversations",
    response_model=ConversationListResponse,
    summary="List all user conversations",
)
async def list_conversations(
    user_id: str = Depends(get_current_user_id),
    service: ChatService = Depends(_get_chat_service),
) -> Dict[str, Any]:
    """Return all conversations for the authenticated user, ordered by most recent."""
    conversations = await service.list_conversations(user_id)
    return {"conversations": conversations, "total": len(conversations)}


@router.get(
    "/{conversation_id}/messages",
    response_model=MessageListResponse,
    summary="Get paginated messages",
)
async def get_messages(
    conversation_id: str,
    limit: int = 50,
    offset: int = 0,
    user_id: str = Depends(get_current_user_id),
    service: ChatService = Depends(_get_chat_service),
) -> Dict[str, Any]:
    """Get messages for a conversation, newest first."""
    messages = await service.get_messages(conversation_id, user_id, limit, offset)
    return {
        "messages": messages,
        "total": len(messages),
        "has_more": len(messages) == limit
    }


@router.post(
    "/{conversation_id}/messages",
    response_model=MessageResponse,
    summary="Send a message",
)
async def send_message(
    conversation_id: str,
    body: SendMessageRequest,
    user_id: str = Depends(get_current_user_id),
    service: ChatService = Depends(_get_chat_service),
) -> Dict[str, Any]:
    """Send a TEXT or IMAGE message to a conversation."""
    return await service.send_message(
        conversation_id,
        user_id,
        message_type=body.message_type,
        message=body.message,
        image_url=body.image_url
    )


@router.put(
    "/{conversation_id}/read",
    summary="Mark messages as read",
)
async def mark_read(
    conversation_id: str,
    user_id: str = Depends(get_current_user_id),
    service: ChatService = Depends(_get_chat_service),
) -> Dict[str, Any]:
    """Mark all messages from the other user in this conversation as read."""
    await service.mark_read(conversation_id, user_id)
    return {"status": "success"}


@router.get(
    "/unread-count",
    response_model=UnreadCountResponse,
    summary="Get global unread message count",
)
async def get_unread_count(
    user_id: str = Depends(get_current_user_id),
    service: ChatService = Depends(_get_chat_service),
) -> Dict[str, Any]:
    """Get total unread messages count for the user."""
    count = await service.get_unread_count(user_id)
    return {"unread_count": count}
