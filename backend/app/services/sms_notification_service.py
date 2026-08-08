"""SMS/WhatsApp notification service (Part N.6, Part H.5).

CRITICAL and HIGH priority alerts are mirrored to SMS and WhatsApp Business API.
LOW/INFO stays app-only. This is the offline connectivity safety net — works
without a data connection or app open, on any handset.

The provider is pluggable via SMS_PROVIDER env (console | twilio | msg91).
In dev/test the "console" provider just logs the message and marks it sent,
proving the mirroring logic works without a real gateway.
"""

import os
from datetime import datetime, timezone

from app.extensions import db
from app.models.notifications import NotificationChannel, SmsDelivery

# Only these priorities get mirrored to non-app channels
MIRROR_PRIORITIES = ("CRITICAL", "HIGH")


def _get_provider():
    return os.environ.get("SMS_PROVIDER", "console")


def _send_via_provider(channel, phone, message):
    """Dispatch to the configured SMS provider. Returns (status, provider_msg_id, error).

    The console provider is the dev/test fallback — it always "succeeds" so the
    mirroring logic can be tested end-to-end without a real gateway.
    """
    provider = _get_provider()
    if provider == "console":
        # Dev/test: log and succeed
        print(f"[SMS→{phone[-4:]}] [{channel.priority}] {message[:80]}")
        return "sent", f"console-{channel.id}", None
    # Real providers (twilio, msg91, etc.) would be implemented here.
    # Left as a clearly-marked stub so the pluggable architecture is visible.
    return "queued", None, None


def mirror_notification_to_sms(notification, farmer, priority):
    """Mirror a notification to SMS/WhatsApp if its priority is CRITICAL or HIGH.

    Returns the created NotificationChannel, or None if the priority doesn't
    qualify for mirroring (LOW/INFO stays app-only).
    """
    if priority not in MIRROR_PRIORITIES:
        return None

    phone = farmer.phone if hasattr(farmer, "phone") else None
    message = f"{notification.title}"
    if notification.body:
        message += f" — {notification.body}"
    # Truncate to SMS length (160 chars) — WhatsApp allows more but SMS is the floor
    if len(message) > 160:
        message = message[:157] + "..."

    channel_type = "sms"  # Default to SMS (works on any handset)
    # WhatsApp is used when the farmer has it configured — for now, SMS is the baseline
    channel = NotificationChannel(
        notification_id=notification.id if hasattr(notification, "id") else None,
        farmer_id=farmer.id,
        channel_type=channel_type,
        priority=priority,
        message=message,
        phone=phone,
        status="queued",
    )
    db.session.add(channel)
    db.session.flush()

    # Dispatch
    status, provider_msg_id, error = _send_via_provider(channel, phone, message)
    delivery = SmsDelivery(
        channel_id=channel.id,
        provider=_get_provider(),
        provider_message_id=provider_msg_id,
        status=status,
        error=error,
    )
    db.session.add(delivery)

    channel.status = status
    if status == "sent":
        channel.sent_at = datetime.now(timezone.utc)

    db.session.flush()
    return channel


def list_sms_channels(farmer_id, limit=20):
    """List recent SMS/WhatsApp deliveries for a farmer (for audit/debugging)."""
    channels = NotificationChannel.query.filter_by(farmer_id=farmer_id).order_by(
        NotificationChannel.created_at.desc()
    ).limit(limit).all()
    return [c.to_dict() for c in channels]
