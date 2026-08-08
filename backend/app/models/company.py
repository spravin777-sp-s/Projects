"""Company verification model (spec Part K.5).

Application → Business information → Documents → Verification → Admin review
→ Approved → Marketplace access.
"""

from datetime import datetime, timezone

from app.extensions import db

VERIFICATION_STATUSES = ("pending", "under_review", "approved", "rejected")


class CompanyVerification(db.Model):
    __tablename__ = "company_verifications"

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("company_profiles.id"), nullable=False, unique=True, index=True)
    status = db.Column(db.String(20), nullable=False, default="pending", index=True)
    business_info = db.Column(db.JSON, nullable=True)    # gst, address, contact, etc.
    documents = db.Column(db.JSON, nullable=True)        # [{"name":..., "url":...}]
    submitted_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    reviewed_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    rejection_reason = db.Column(db.Text, nullable=True)

    company = db.relationship("CompanyProfile", backref=db.backref("verification", uselist=False))

    def to_dict(self):
        return {
            "id": self.id,
            "company_id": self.company_id,
            "status": self.status,
            "business_info": self.business_info or {},
            "documents": self.documents or [],
            "submitted_at": self.submitted_at.isoformat() if self.submitted_at else None,
            "reviewed_at": self.reviewed_at.isoformat() if self.reviewed_at else None,
            "reviewed_by": self.reviewed_by,
            "rejection_reason": self.rejection_reason,
        }
