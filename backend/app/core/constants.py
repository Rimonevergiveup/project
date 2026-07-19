"""
Application-wide constants module.
Contains system status keys, limits, and standard configurations.
"""

# Report Statuses
REPORT_STATUS_OPEN = "OPEN"
REPORT_STATUS_MATCHED = "MATCHED"
REPORT_STATUS_CLOSED = "CLOSED"

# Notification Types
NOTIFICATION_TYPE_MATCH = "MATCH_ALERT"
NOTIFICATION_TYPE_SYSTEM = "SYSTEM_ALERT"

# Image processing boundaries
MAX_UPLOAD_SIZE_BYTES = 5 * 1024 * 1024  # 5MB
ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png"}

# Match similarity threshold default
MIN_SIMILARITY_MATCH_SCORE = 0.75
