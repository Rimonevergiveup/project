import logging
from typing import Any, Dict, List, Optional

from supabase import Client as SupabaseClient

logger = logging.getLogger(__name__)


class ChatRepository:
    def __init__(self, db: SupabaseClient):
        self.db = db

    async def get_conversation_by_match(self, match_id: str) -> Optional[Dict[str, Any]]:
        """Find an existing conversation for a match."""
        try:
            response = self.db.table("conversations").select("*").eq("match_id", match_id).execute()
            data = response.data
            return data[0] if data else None
        except Exception as e:
            logger.error(f"Error fetching conversation by match_id {match_id}: {e}")
            return None

    async def get_conversation_by_id(self, conversation_id: str) -> Optional[Dict[str, Any]]:
        """Find a conversation by its ID."""
        try:
            response = self.db.table("conversations").select("*").eq("id", conversation_id).execute()
            data = response.data
            return data[0] if data else None
        except Exception as e:
            logger.error(f"Error fetching conversation by id {conversation_id}: {e}")
            return None

    async def create_conversation(self, match_id: str, user_one: str, user_two: str) -> Dict[str, Any]:
        """Create a new conversation for a match."""
        try:
            payload = {
                "match_id": match_id,
                "user_one": user_one,
                "user_two": user_two
            }
            response = self.db.table("conversations").insert(payload).execute()
            return response.data[0]
        except Exception as e:
            logger.error(f"Error creating conversation for match {match_id}: {e}")
            raise Exception("Failed to create conversation.")

    async def list_user_conversations(self, user_id: str) -> List[Dict[str, Any]]:
        """Get all conversations where the user is a participant."""
        try:
            # We must use an OR condition to find conversations where user is user_one OR user_two
            response = self.db.table("conversations").select("*").or_(f"user_one.eq.{user_id},user_two.eq.{user_id}").execute()
            return response.data
        except Exception as e:
            logger.error(f"Error listing conversations for user {user_id}: {e}")
            return []

    async def get_messages(self, conversation_id: str, limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        """Get messages for a conversation, newest first."""
        try:
            response = (
                self.db.table("messages")
                .select("*")
                .eq("conversation_id", conversation_id)
                .order("created_at", desc=True)
                .range(offset, offset + limit - 1)
                .execute()
            )
            return response.data
        except Exception as e:
            logger.error(f"Error fetching messages for conversation {conversation_id}: {e}")
            return []

    async def insert_message(
        self, conversation_id: str, sender_id: str, message_type: str, message: str = None, image_url: str = None
    ) -> Dict[str, Any]:
        """Insert a new message into the conversation."""
        try:
            payload = {
                "conversation_id": conversation_id,
                "sender_id": sender_id,
                "message_type": message_type,
            }
            if message:
                payload["message"] = message
            if image_url:
                payload["image_url"] = image_url

            response = self.db.table("messages").insert(payload).execute()
            return response.data[0]
        except Exception as e:
            logger.error(f"Error inserting message: {e}")
            raise Exception("Failed to send message.")

    async def mark_messages_as_read(self, conversation_id: str, receiver_id: str) -> None:
        """Mark all messages sent by the OTHER person as read."""
        try:
            # Update where conversation_id matches, AND sender_id is NOT the current user
            self.db.table("messages").update({"is_read": True}).eq("conversation_id", conversation_id).neq("sender_id", receiver_id).execute()
        except Exception as e:
            logger.error(f"Error marking messages as read: {e}")

    async def get_unread_count(self, user_id: str) -> int:
        """Count total unread messages for this user across all conversations."""
        try:
            # We first need all conversation IDs for this user
            convs = await self.list_user_conversations(user_id)
            if not convs:
                return 0
            
            conv_ids = [c["id"] for c in convs]
            conv_ids_str = ",".join(conv_ids)
            
            # Now count messages in those conversations where sender != user_id and is_read == False
            response = (
                self.db.table("messages")
                .select("id", count="exact")
                .in_("conversation_id", conv_ids)
                .neq("sender_id", user_id)
                .eq("is_read", False)
                .execute()
            )
            
            # The count is returned as the second element in the tuple (data, count) or via response.count depending on version.
            # Usually response.count holds the exact count if requested.
            return getattr(response, "count", 0) or len(response.data)
        except Exception as e:
            logger.error(f"Error getting unread count for user {user_id}: {e}")
            return 0
