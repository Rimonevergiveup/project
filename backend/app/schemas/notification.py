"""
Notification Pydantic schemas.
"""
from typing import Any, Dict, Optional
from pydantic import BaseModel
from datetime import datetime

class NotificationResponse(BaseModel):
    """
    Schema representing user notification objects.
    """
    id: str
    user_id: str
    title: str
    message: str
    notification_type: str
    is_read: bool
    created_at: datetime
    # Match navigation data (additive, optional — required by the Flutter
    # notification screen to open the Connect screen for a match).
    match_id: Optional[str] = None
    match_type: Optional[str] = None
    metadata: Dict[str, Any] = {}
    
    # TODO: Add dynamic settings mappings
