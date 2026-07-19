import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from supabase import Client as SupabaseClient

from app.repositories.chat_repository import ChatRepository
from app.repositories.match_repository import MatchRepository
from app.repositories.profile_repository import ProfileRepository
from app.repositories.notification_repository import NotificationRepository

logger = logging.getLogger(__name__)


class ChatService:
    def __init__(self, db: SupabaseClient):
        self.db = db
        self.chat_repo = ChatRepository(db)

        # MatchRepository and NotificationRepository both accept a
        # SupabaseService-like object and call ``get_client()`` on it.
        # Wrap the raw supabase client in a lightweight object exposing the
        # expected interface so we don't have to re-initialise a full
        # SupabaseService (which would open a second Supabase client via
        # ``create_client`` using the .env settings).
        class _SupabaseClientWrapper:
            def __init__(self, client: SupabaseClient) -> None:
                self.client = client

            def get_client(self) -> SupabaseClient:
                return self.client

        wrapper = _SupabaseClientWrapper(db)
        self.match_repo = MatchRepository(wrapper)
        self.profile_repo = ProfileRepository(db)
        self.notification_repo = NotificationRepository(wrapper)

    async def _verify_conversation_access(self, conversation_id: str, user_id: str) -> Dict[str, Any]:
        """Verify the user is part of the conversation and return the conversation."""
        conversation = await self.chat_repo.get_conversation_by_id(conversation_id)
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="This conversation is no longer available."
            )
        
        if conversation["user_one"] != user_id and conversation["user_two"] != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have access to this conversation."
            )
            
        return conversation

    async def start_chat(self, match_id: str, user_id: str, notification_id: str) -> Dict[str, Any]:
        """
        Start a chat for a match. 
        Only allowed if the match status is 'matched' or 'confirmed', 
        and the user is one of the matched parties.
        Validates notification_id to ensure conversation is only started via valid connect screen flow.
        Returns the existing conversation if one exists.
        """
        # 0. Validate notification
        notification = await self.notification_repo.get_by_id(notification_id)
        if not notification:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Notification not found."
            )
            
        if notification.get("user_id") != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to use this notification."
            )
            
        notif_match_id = notification.get("match_id")
        if not notif_match_id:
            # Check metadata
            metadata = notification.get("data") or {}
            notif_match_id = metadata.get("match_id")
            
        if str(notif_match_id) != match_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Notification does not correspond to the requested match."
            )

        # 1. Fetch match to verify status and participation
        # get_match checks person_matches first, then document_matches.
        match_data = await self.match_repo.get_match(match_id)

        if not match_data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Match not found."
            )

        match: Dict[str, Any] = dict(match_data)

        match_status = match.get("status", "pending")
        if match_status not in ["matched", "confirmed"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot start chat. Match status is {match_status}."
            )

        # Resolve participants.
        # - document_matches stores user_id_1 / user_id_2 directly.
        # - person_matches stores only lost_post_id / found_post_id, so the
        #   participants must be resolved via the posts' authorId.
        user_1 = match.get("user_id_1")
        user_2 = match.get("user_id_2")

        if not user_1 or not user_2:
            lost_post_id = match.get("lost_post_id")
            found_post_id = match.get("found_post_id")
            if lost_post_id and found_post_id:
                try:
                    lost_res = self.db.table("posts").select("authorId").eq("id", lost_post_id).execute()
                    found_res = self.db.table("posts").select("authorId").eq("id", found_post_id).execute()
                    user_1 = lost_res.data[0].get("authorId") if lost_res.data else None
                    user_2 = found_res.data[0].get("authorId") if found_res.data else None
                except Exception as exc:
                    logger.error("Failed to resolve match participants for %s: %s", match_id, exc)

        if not user_1 or not user_2:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Match participants could not be resolved."
            )

        if user_id not in [user_1, user_2]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not a participant in this match."
            )

        # 2. Check if conversation already exists
        existing_conv = await self.chat_repo.get_conversation_by_match(match_id)
        if existing_conv:
            return existing_conv

        # 3. Create new conversation
        return await self.chat_repo.create_conversation(match_id, user_1, user_2)

    async def list_conversations(self, user_id: str) -> List[Dict[str, Any]]:
        """List all conversations for a user, attaching the other user's profile info and last message."""
        conversations = await self.chat_repo.list_user_conversations(user_id)
        result = []
        
        for raw_conv in conversations:
            conv = dict(raw_conv)
            other_user_id = conv.get("user_two") if conv.get("user_one") == user_id else conv.get("user_one")
            
            # Fetch profile
            profile = await self.profile_repo.get_profile(other_user_id)
            if profile:
                conv["other_user_id"] = profile.get("id")
                conv["other_user_name"] = profile.get("full_name") or "Unknown User"
                conv["other_user_avatar"] = profile.get("profile_image")
            
            # Fetch last message
            messages = await self.chat_repo.get_messages(conv.get("id"), limit=1)
            if messages:
                conv["last_message"] = dict(messages[0])
                
            result.append(conv)
            
        # Sort by updated_at descending (or last_message created_at)
        result.sort(
            key=lambda x: x.get("last_message", {}).get("created_at") if x.get("last_message") else x.get("updated_at"), 
            reverse=True
        )
        return result

    async def get_messages(self, conversation_id: str, user_id: str, limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        """Get paginated messages for a conversation."""
        await self._verify_conversation_access(conversation_id, user_id)
        return await self.chat_repo.get_messages(conversation_id, limit, offset)

    async def send_message(self, conversation_id: str, user_id: str, message_type: str, message: Optional[str] = None, image_url: Optional[str] = None) -> Dict[str, Any]:
        """Send a message to a conversation."""
        await self._verify_conversation_access(conversation_id, user_id)
        
        if not message and not image_url:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Message content or image URL is required."
            )
            
        msg = await self.chat_repo.insert_message(
            conversation_id=conversation_id,
            sender_id=user_id,
            message_type=message_type,
            message=message,
            image_url=image_url
        )
        
        # Update conversation updated_at
        try:
            # PostgREST sends the payload as JSON, so ``"now()"`` would be
            # stored as the literal string. Compute an ISO timestamp instead.
            now_iso = datetime.now(timezone.utc).isoformat()
            self.db.table("conversations").update({"updated_at": now_iso}).eq("id", conversation_id).execute()
        except Exception:
            pass # Ignore if fails
            
        return msg

    async def mark_read(self, conversation_id: str, user_id: str) -> None:
        """Mark messages in a conversation as read by this user."""
        await self._verify_conversation_access(conversation_id, user_id)
        await self.chat_repo.mark_messages_as_read(conversation_id, user_id)

    async def get_unread_count(self, user_id: str) -> int:
        """Get the total unread message count for a user."""
        return await self.chat_repo.get_unread_count(user_id)
