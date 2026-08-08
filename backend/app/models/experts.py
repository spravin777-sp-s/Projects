"""Expert & Agronomist Consultation models (spec Part J.1).

The missing bridge from "AI says consult a professional" (AI Safety, Part N.5)
to an actual professional. Directory of verified agronomists, KVK extension
officers, and company agronomists. Book a voice call or send an async question
with a scan pre-attached.

KVK (Krishi Vigyan Kendra) is surfaced as a no-cost government fallback
alongside paid options.
"""

from datetime import datetime, timezone

from app.extensions import db

EXPERT_TYPES = ("agronomist", "kvk_extension_officer", "company_agronomist", "independent_expert")
CONSULTATION_TYPES = ("voice_call", "async_question")
CONSULTATION_STATUSES = (
    "requested", "accepted", "scheduled", "in_progress",
    "completed", "declined", "cancelled",
)


class ExpertProfile(db.Model):
    """A verified expert available for consultation."""
    __tablename__ = "expert_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    name = db.Column(db.String(180), nullable=False)
    expert_type = db.Column(db.String(40), nullable=False, default="agronomist", index=True)
    specialization = db.Column(db.String(180), nullable=True)   # e.g. "Plant pathology", "Soil science"
    crops_expertise = db.Column(db.JSON, nullable=True)         # ["tomato", "wheat", ...]
    region_served = db.Column(db.String(120), nullable=True)    # district / state
    organization = db.Column(db.String(180), nullable=True)     # KVK name, company, university
    bio = db.Column(db.Text, nullable=True)

    # Pricing — null/0 means free (typical for KVK government extension)
    voice_call_fee = db.Column(db.Float, nullable=True)         # null = not offered
    async_question_fee = db.Column(db.Float, nullable=True)

    languages = db.Column(db.JSON, nullable=True)               # ["en", "hi", "mr"]
    is_kvk = db.Column(db.Boolean, default=False, nullable=False)  # government free extension
    verified = db.Column(db.Boolean, default=False, nullable=False)
    available = db.Column(db.Boolean, default=True, nullable=False)
    rating_avg = db.Column(db.Float, default=0.0, nullable=False)
    rating_count = db.Column(db.Integer, default=0, nullable=False)

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    consultations = db.relationship("Consultation", back_populates="expert", lazy=True)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "name": self.name,
            "expert_type": self.expert_type,
            "specialization": self.specialization,
            "crops_expertise": self.crops_expertise or [],
            "region_served": self.region_served,
            "organization": self.organization,
            "bio": self.bio,
            "voice_call_fee": self.voice_call_fee,
            "async_question_fee": self.async_question_fee,
            "languages": self.languages or [],
            "is_kvk": self.is_kvk,
            "verified": self.verified,
            "available": self.available,
            "rating_avg": self.rating_avg,
            "rating_count": self.rating_count,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Consultation(db.Model):
    """A consultation request from a farmer to an expert.

    Can be escalated directly from a scan (AI low-confidence / high-severity) —
    in that case scan_id is set and the scan is pre-attached for the expert.
    """
    __tablename__ = "consultations"

    id = db.Column(db.Integer, primary_key=True)
    farmer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    expert_id = db.Column(db.Integer, db.ForeignKey("expert_profiles.id"), nullable=False, index=True)
    scan_id = db.Column(db.Integer, db.ForeignKey("crop_scans.id"), nullable=True)  # pre-attached scan
    consultation_type = db.Column(db.String(20), nullable=False, default="async_question")
    subject = db.Column(db.String(255), nullable=True)
    question = db.Column(db.Text, nullable=True)
    attachment_note = db.Column(db.Text, nullable=True)        # farmer's note on the attached scan

    status = db.Column(db.String(20), nullable=False, default="requested", index=True)
    scheduled_at = db.Column(db.DateTime, nullable=True)       # for voice calls
    fee = db.Column(db.Float, nullable=False, default=0.0)

    expert_reply = db.Column(db.Text, nullable=True)
    replied_at = db.Column(db.DateTime, nullable=True)
    farmer_rating = db.Column(db.Integer, nullable=True)       # 1–5

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    expert = db.relationship("ExpertProfile", back_populates="consultations")

    def to_dict(self, include_expert=False):
        d = {
            "id": self.id,
            "farmer_id": self.farmer_id,
            "expert_id": self.expert_id,
            "scan_id": self.scan_id,
            "consultation_type": self.consultation_type,
            "subject": self.subject,
            "question": self.question,
            "attachment_note": self.attachment_note,
            "status": self.status,
            "scheduled_at": self.scheduled_at.isoformat() if self.scheduled_at else None,
            "fee": self.fee,
            "expert_reply": self.expert_reply,
            "replied_at": self.replied_at.isoformat() if self.replied_at else None,
            "farmer_rating": self.farmer_rating,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_expert and self.expert:
            d["expert"] = self.expert.to_dict()
        return d
