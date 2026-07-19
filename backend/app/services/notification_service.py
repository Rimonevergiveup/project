"""
Notification Service
====================
Manages all in-app notifications. Business logic layer for creating, retrieving,
and updating notifications within the application. Does NOT handle external
push notifications, SMS, or email.

Integrates directly with NotificationRepository.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.core.exceptions import (
    FinderException,
    RecordNotFoundException,
    RepositoryException,
)
from app.core.logger import get_logger
from app.repositories.notification_repository import NotificationRepository
from app.schemas.notification import NotificationResponse

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Custom Exceptions
# ---------------------------------------------------------------------------

class NotificationValidationError(FinderException):
    """Raised when notification parameters are invalid."""
    pass

class NotificationNotFoundException(FinderException):
    """Raised when a specific notification cannot be found."""
    pass

class NotificationServiceException(FinderException):
    """Raised when an internal error occurs in the Notification Service."""
    pass


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

VALID_NOTIFICATION_TYPES = {
    "match_found",
    "match_confirmed",
    "match_rejected",
    "report_updated",
    "system",
}


# ---------------------------------------------------------------------------
# Service Class
# ---------------------------------------------------------------------------

class NotificationService:
    """
    Coordinates building and dispatch of system alerts or match notifications.
    Operates strictly via the NotificationRepository.
    """

    def __init__(self, notification_repository: NotificationRepository) -> None:
        self.repo = notification_repository

    # -------------------------------------------------------------------------
    # VALIDATION HELPERS
    # -------------------------------------------------------------------------

    def _validate_uuid(self, val: str, field_name: str = "UUID") -> None:
        try:
            uuid.UUID(val)
        except ValueError:
            raise NotificationValidationError(f"Invalid {field_name} format: {val}")

    def _validate_notification_type(self, n_type: str) -> None:
        if n_type not in VALID_NOTIFICATION_TYPES:
            raise NotificationValidationError(
                f"Invalid notification type '{n_type}'. "
                f"Allowed types: {', '.join(VALID_NOTIFICATION_TYPES)}"
            )

    def _validate_required_fields(self, title: str, message: str) -> None:
        if not title or not title.strip():
            raise NotificationValidationError("Notification title cannot be empty.")
        if not message or not message.strip():
            raise NotificationValidationError("Notification message cannot be empty.")

    # -------------------------------------------------------------------------
    # MAPPERS
    # -------------------------------------------------------------------------

    def _map_to_response(self, record: Dict[str, Any]) -> NotificationResponse:
        """Serializes raw repository dictionary into the Pydantic response schema."""
        # Supabase repository returns string dates, parse them if needed
        created_at_val = record.get("createdAt")
        if isinstance(created_at_val, str):
            # Fallback parsing (assuming ISO format)
            try:
                # Handle 'Z' suffix manually since fromisoformat prefers +00:00 in some versions
                created_at = datetime.fromisoformat(created_at_val.replace("Z", "+00:00"))
            except ValueError:
                created_at = datetime.utcnow()
        else:
            created_at = created_at_val or datetime.utcnow()

        return NotificationResponse(
            id=record.get("id", str(uuid.uuid4())),
            user_id=record.get("user_id", ""),
            title=record.get("title", ""),
            message=record.get("body", ""),
            notification_type=record.get("notification_type", "system"),
            is_read=record.get("is_read", False),
            created_at=created_at,
            match_id=str(record["match_id"]) if record.get("match_id") else None,
            match_type=record.get("match_type"),
            metadata=record.get("data") or {},
        )

    # -------------------------------------------------------------------------
    # CORE BUSINESS LOGIC
    # -------------------------------------------------------------------------

    async def create_notification(
        self,
        user_id: str,
        title: str,
        message: str,
        notification_type: str,
        match_id: Optional[str] = None,
        match_type: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[NotificationResponse]:
        """
        Creates a new generic notification using upsert.
        Returns None if duplicate was ignored.
        """
        start_time = datetime.now()
        logger.info("Notification creation started for user %s", user_id)

        self._validate_uuid(user_id, "user_id")
        self._validate_notification_type(notification_type)
        self._validate_required_fields(title, message)
        
        if match_id:
            self._validate_uuid(match_id, "match_id")

        try:
            record = await self.repo.create(
                user_id=user_id,
                title=title,
                message=message,
                notification_type=notification_type,
                match_id=match_id,
                match_type=match_type,
                metadata=metadata,
            )
            
            if not record:
                logger.info("Duplicate notification ignored for user %s", user_id)
                return None
                
            logger.info(
                "Notification Created - ID: %s | Type: %s | Time taken: %s",
                record.get("id"),
                notification_type,
                datetime.now() - start_time
            )
            return self._map_to_response(record)

        except RepositoryException as e:
            logger.exception("Repository error while creating notification.")
            raise NotificationServiceException(f"Failed to create notification: {str(e)}")

    async def create_match_notification(
        self,
        user_id: str,
        match_id: str,
        match_level: str,
    ) -> Optional[NotificationResponse]:
        """
        Automatically generates a notification for matches with Excellent or High confidence.
        """
        if match_level not in ("Excellent Match", "High Match"):
            logger.info("Match level '%s' ignored for notifications.", match_level)
            return None

        title = "New Match Found!"
        message = (
            f"An {match_level.lower()} has been found for your report. "
            "Please review the details in your dashboard."
        )

        return await self.create_notification(
            user_id=user_id,
            title=title,
            message=message,
            notification_type="match_found",
            match_id=match_id,
            metadata={"confidence": 0.9} # Defaulting if exact isn't provided here
        )

    async def send_match_notification(
        self, user_id: str, match_id: str, message: str
    ) -> None:
        """
        Alias/legacy method used by PostService orchestration.
        """
        await self.create_notification(
            user_id=user_id,
            title="Potential Match Found!",
            message=message,
            notification_type="match_found",
            match_id=match_id,
        )

    async def get_notification(self, notification_id: str) -> NotificationResponse:
        """
        Retrieves a single notification by ID.
        """
        start_time = datetime.now()
        self._validate_uuid(notification_id, "notification_id")

        try:
            record = await self.repo.get_by_id(notification_id)
            if not record:
                raise NotificationNotFoundException(f"Notification {notification_id} not found.")
            
            logger.info(
                "Notification Retrieved - ID: %s | Time taken: %s",
                notification_id,
                datetime.now() - start_time
            )
            return self._map_to_response(record)

        except RepositoryException as e:
            raise NotificationServiceException(f"Database error reading notification: {str(e)}")

    async def get_user_notifications(
        self,
        user_id: str,
        unread_only: bool = False,
        notification_type: Optional[str] = None,
        page: int = 1,
        limit: int = 20,
        sort: str = "desc",
    ) -> List[NotificationResponse]:
        """
        Retrieves paginated notifications for a specific user.
        """
        self._validate_uuid(user_id, "user_id")

        if notification_type:
            self._validate_notification_type(notification_type)

        try:
            # We filter notification_type in Python if the repo doesn't support it directly in get_by_user,
            # or we rely on the repo's get_all. The repo's get_by_user doesn't take notification_type,
            # so we'll fetch then filter, OR rely on a custom repo method if it exists.
            # Using get_by_user since it limits by receiver_id.
            records = await self.repo.get_by_user(
                user_id=user_id,
                unread_only=unread_only,
                page=page,
                limit=limit,
                sort_by="createdAt",
                sort_order=sort,
            )
            
            # Filter is natively supported by the DB via our schema but we can filter here for safety.
            if notification_type:
                records = [r for r in records if r.get("notification_type") == notification_type]

            return [self._map_to_response(r) for r in records]

        except RepositoryException as e:
            raise NotificationServiceException(f"Database error fetching notifications: {str(e)}")

    async def mark_as_read(self, notification_id: str) -> NotificationResponse:
        """
        Marks a specific notification as read.
        """
        start_time = datetime.now()
        self._validate_uuid(notification_id, "notification_id")

        try:
            record = await self.repo.mark_as_read(notification_id)
            logger.info(
                "Notification Read - ID: %s | Time taken: %s",
                notification_id,
                datetime.now() - start_time
            )
            return self._map_to_response(record)

        except RecordNotFoundException:
            raise NotificationNotFoundException(f"Notification {notification_id} not found.")
        except RepositoryException as e:
            raise NotificationServiceException(f"Database error marking notification read: {str(e)}")

    async def mark_all_as_read(self, user_id: str) -> Dict[str, Any]:
        """
        Marks all unread notifications for a specific user as read.
        """
        self._validate_uuid(user_id, "user_id")

        try:
            count = await self.repo.mark_all_as_read(user_id)
            logger.info("Marked %d notifications as read for user %s", count, user_id)
            return {"success": True, "updated_count": count}
        except RepositoryException as e:
            raise NotificationServiceException(f"Database error marking all notifications read: {str(e)}")

    async def delete_notification(self, notification_id: str) -> Dict[str, Any]:
        """
        Soft deletes a notification.
        """
        start_time = datetime.now()
        self._validate_uuid(notification_id, "notification_id")

        try:
            await self.repo.soft_delete(notification_id)
            logger.info(
                "Notification Deleted (Soft) - ID: %s | Time taken: %s",
                notification_id,
                datetime.now() - start_time
            )
            return {"success": True, "message": "Notification deleted successfully."}

        except RecordNotFoundException:
            raise NotificationNotFoundException(f"Notification {notification_id} not found.")
        except RepositoryException as e:
            raise NotificationServiceException(f"Database error deleting notification: {str(e)}")

    async def get_unread_count(self, user_id: str) -> Dict[str, int]:
        """
        Retrieves the unread notification count for a user.
        """
        start_time = datetime.now()
        self._validate_uuid(user_id, "user_id")

        try:
            count = await self.repo.get_unread_count(user_id)
            logger.info(
                "Unread Count Retrieved - User: %s | Count: %d | Time taken: %s",
                user_id,
                count,
                datetime.now() - start_time
            )
            return {"unread_count": count}

        except RepositoryException as e:
            raise NotificationServiceException(f"Database error fetching unread count: {str(e)}")

    # -------------------------------------------------------------------------
    # EVENT HANDLERS
    # -------------------------------------------------------------------------

    async def handle_match_created(self, payload: Dict[str, Any]) -> None:
        """
        Handles the 'match_created' event to generate notifications.
        Gracefully catches all exceptions so it never blocks the event loop.
        """
        try:
            match_id = payload.get("match_id")
            match_type = payload.get("match_type")
            similarity_score = payload.get("similarity_score")
            lost_post_id = payload.get("lost_post_id")
            found_post_id = payload.get("found_post_id")
            
            if not match_id or not lost_post_id or not found_post_id:
                logger.error("Missing required payload fields in match_created event.")
                return
                
            # We need to notify both the author of the lost post and the found post.
            # We don't have author_ids in the payload, so we must fetch them via DB.
            # Since this service has the Supabase DB client inside its repo, we can fetch them.
            #
            # Person reports live in `posts` (LostRepository.TABLE_NAME /
            # FoundRepository.TABLE_NAME); document reports live in `documents`
            # (DocumentRepository.TABLE_NAME). The previous ``match_type + "s"``
            # produced non-existent tables ("persons" / "documents") and, for
            # persons, silently dropped every notification.
            source_table = "posts" if match_type == "person" else "documents"
            lost_post = self.repo.db.table(source_table).select("authorId").eq("id", lost_post_id).execute()
            found_post = self.repo.db.table(source_table).select("authorId").eq("id", found_post_id).execute()
            
            lost_author_id = lost_post.data[0].get("authorId") if lost_post.data else None
            found_author_id = found_post.data[0].get("authorId") if found_post.data else None
            
            if not lost_author_id or not found_author_id:
                logger.error("Could not determine authors for match %s", match_id)
                return
                
            metadata = {
                "confidence": similarity_score,
                # Keys read by the Flutter notification screen:
                "match_score": similarity_score,
                "match_id": match_id,
                "match_type": match_type,
                "lost_post_id": lost_post_id,
                "found_post_id": found_post_id,
                "matched_fields": payload.get("matched_fields", {})
            }
            
            title = "Potential Match Found!"
            message = "We found a new potential match for your report. Please check it out."
            
            if lost_author_id:
                await self.create_notification(
                    user_id=lost_author_id,
                    title=title,
                    message=message,
                    notification_type="match_found",
                    match_id=match_id,
                    match_type=match_type,
                    metadata=metadata
                )
                
            if found_author_id and found_author_id != lost_author_id:
                await self.create_notification(
                    user_id=found_author_id,
                    title=title,
                    message=message,
                    notification_type="match_found",
                    match_id=match_id,
                    match_type=match_type,
                    metadata=metadata
                )
                
            logger.info("Successfully processed match_created event for match %s", match_id)

        except Exception as e:
            logger.exception("Failed to handle match_created event: %s", e)

    async def handle_match_status_updated(self, payload: Dict[str, Any]) -> None:
        """
        Handles the 'match_status_updated' event (emitted by
        MatchService.confirm_match): notifies the OTHER party when a match is
        confirmed or rejected. Never raises — failures are logged only.
        """
        try:
            match_id = payload.get("match_id")
            match_type = payload.get("match_type", "person")
            new_status = payload.get("status")
            acted_by = payload.get("acted_by_user_id")

            if not match_id or new_status not in ("confirmed", "rejected"):
                return

            # Resolve both participants.
            author_ids = []
            if match_type == "person":
                match_res = (
                    self.repo.db.table("person_matches")
                    .select("lost_post_id, found_post_id")
                    .eq("id", match_id).execute()
                )
                if not match_res.data:
                    return
                match_row = match_res.data[0]
                for post_id in (match_row.get("lost_post_id"), match_row.get("found_post_id")):
                    if not post_id:
                        continue
                    post_res = (
                        self.repo.db.table("posts")
                        .select("authorId").eq("id", post_id).execute()
                    )
                    if post_res.data:
                        author_ids.append(post_res.data[0].get("authorId"))
            else:
                match_res = (
                    self.repo.db.table("document_matches")
                    .select("user_id_1, user_id_2")
                    .eq("id", match_id).execute()
                )
                if not match_res.data:
                    return
                match_row = match_res.data[0]
                author_ids = [match_row.get("user_id_1"), match_row.get("user_id_2")]

            recipients = {uid for uid in author_ids if uid and uid != acted_by}
            if not recipients:
                return

            if new_status == "confirmed":
                title = "Match Confirmed!"
                message = (
                    "The other person confirmed this match. "
                    "You can now start a chat from the match screen."
                )
                notification_type = "match_confirmed"
            else:
                title = "Match Declined"
                message = "The other person declined this match."
                notification_type = "match_rejected"

            metadata = {
                "match_id": match_id,
                "match_type": match_type,
                "status": new_status,
            }

            for uid in recipients:
                await self.create_notification(
                    user_id=uid,
                    title=title,
                    message=message,
                    notification_type=notification_type,
                    match_id=match_id,
                    match_type=match_type,
                    metadata=metadata,
                )

            logger.info(
                "Match status notification sent | match=%s | status=%s",
                match_id, new_status,
            )
        except Exception as e:
            logger.exception("Failed to handle match_status_updated event: %s", e)


