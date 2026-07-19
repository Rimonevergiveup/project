"""
Notification database model.
"""
class Notification:
    """
    Notification database entity mappings.
    Tracks user alerts, statuses, and custom message types.
    """
    def __init__(
        self,
        id: str,
        user_id: str,
        title: str,
        message: str,
        notification_type: str,
        is_read: bool = False
    ) -> None:
        self.id = id
        self.user_id = user_id
        self.title = title
        self.message = message
        self.notification_type = notification_type
        self.is_read = is_read

    # TODO: Add ORM mappings
