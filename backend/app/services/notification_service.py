"""Notification service — creates notifications and mirrors CRITICAL/HIGH to SMS.

This is the central place notifications are created. When a notification has
CRITICAL or HIGH priority, it's automatically mirrored to SMS/WhatsApp (Part H.5)
so it reaches the farmer even without a data connection or app open.

LOW/INFO notifications stay app-only to respect the farmer's limited attention budget.
"""

from app.extensions import db
from app.models.task import Notification
from app.services import sms_notification_service

VALID_PRIORITIES = ("INFO", "LOW", "MEDIUM", "HIGH", "CRITICAL")
VALID_CATEGORIES = (
    "weather", "crop_health", "task", "market", "marketplace",
    "ai", "account", "emergency", "schemes", "regional_alert",
)


def create_notification(
    owner_id, title, body=None, category="account", priority="INFO",
    farmer=None, mirror_sms=True,
):
    """Create a notification and optionally mirror to SMS if CRITICAL/HIGH.

    If `farmer` is provided (the User object), CRITICAL/HIGH notifications are
    mirrored to SMS/WhatsApp automatically. If `farmer` is None, mirroring is
    skipped (the caller can do it separately if needed).
    """
    if priority not in VALID_PRIORITIES:
        priority = "INFO"

    notif = Notification(
        owner_id=owner_id,
        title=title,
        body=body,
        category=category,
        priority=priority,
    )
    db.session.add(notif)
    db.session.flush()

    sms_channel = None
    if mirror_sms and farmer and priority in sms_notification_service.MIRROR_PRIORITIES:
        sms_channel = sms_notification_service.mirror_notification_to_sms(
            notif, farmer, priority
        )

    db.session.commit()
    return notif, sms_channel
