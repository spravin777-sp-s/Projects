"""Notification channel + SMS delivery models (Part N.6, Part H.5).

CRITICAL and HIGH priority alerts mirror to SMS and WhatsApp Business API —
channels that work without a data connection or app open. LOW/INFO stays app-only.
This is the offline connectivity safety net for alerts that can't wait.
"""

from datetime import datetime, timezone

from app.extensions import db

CHANNEL_TYPES = ("sms", "whatsapp", "ussd")
DELIVERY_STATUSES = ("queued", "sent", "delivered", "failed")


class NotificationChannel(db.Model):
    """Records that a notification was mirrored to a non-app channel (SMS/WhatsApp/USSD)."""
    __tablename__ = "notification_channels"

    id = db.Column(db.Integer, primary_key=True)
    notification_id = db.Column(db.Integer, db.ForeignKey("notifications.id"), nullable=True, index=True)
    farmer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    channel_type = db.Column(db.String(20), nullable=False)  # sms | whatsapp | ussd
    priority = db.Column(db.String(10), nullable=False)      # CRITICAL | HIGH
    message = db.Column(db.Text, nullable=False)
    phone = db.Column(db.String(20), nullable=True)          # masked in to_dict
    status = db.Column(db.String(20), nullable=False, default="queued", index=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    sent_at = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "notification_id": self.notification_id,
            "channel_type": self.channel_type,
            "priority": self.priority,
            "message": self.message,
            "phone_masked": _mask_phone(self.phone) if self.phone else None,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "sent_at": self.sent_at.isoformat() if self.sent_at else None,
        }


class SmsDelivery(db.Model):
    """Delivery log for SMS/WhatsApp messages — provider-agnostic.

    In production this is populated by webhook callbacks from the SMS gateway
    (e.g. Twilio, MSG91, Karix). In dev/test it's a placeholder that proves
    the mirroring logic works end-to-end without a real provider.
    """
    __tablename__ = "sms_deliveries"

    id = db.Column(db.Integer, primary_key=True)
    channel_id = db.Column(db.Integer, db.ForeignKey("notification_channels.id"), nullable=False, index=True)
    provider = db.Column(db.String(40), nullable=False, default="console")  # console | twilio | msg91 | ...
    provider_message_id = db.Column(db.String(120), nullable=True)
    status = db.Column(db.String(20), nullable=False, default="queued")
    error = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    def to_dict(self):
        return {
            "provider": self.provider,
            "provider_message_id": self.provider_message_id,
            "status": self.status,
            "error": self.error,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


def _mask_phone(phone):
    """Mask all but the last 4 digits so the API never echoes a full phone number."""
    if not phone or len(phone) < 4:
        return "****"
    return "*" * (len(phone) - 4) + phone[-4:]
