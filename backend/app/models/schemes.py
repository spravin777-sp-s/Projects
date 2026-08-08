"""Government Schemes & Insurance models (spec Part J.3).

India-specific differentiators. Scheme matching auto-matches eligible schemes
against the farm profile (land size, crop, state, category). Insurance module
tracks policies, premium due dates, and claim-filing assistance triggered off
weather events.

Epistemic caution (Part N.5 / J.3): scheme details are treated as guidance, not
legal or financial advice. Every scheme/eligibility record carries an
`official_url` so the farmer can deep-link to the official government portal
(pmkisan.gov.in, pmfby.gov.in) for final confirmation before acting.
"""

from datetime import datetime, timezone

from app.extensions import db

SCHEME_CATEGORIES = (
    "income_support",      # PM-KISAN
    "crop_insurance",      # PMFBY
    "subsidy",             # input / equipment subsidies
    "infrastructure",      # irrigation, storage, solar
    "training_extension",  # KVK, FPO
)

INSURANCE_TYPES = ("pmfby", "weather_based", "standalone", "other")
INSURANCE_CLAIM_STATUSES = ("draft", "submitted", "under_review", "approved", "rejected", "disbursed")
CLAIM_TRIGGERS = ("weather_event", "pest_outbreak", "farmer_reported", "auto_detected")


class GovernmentScheme(db.Model):
    """A reference record for a government scheme (PM-KISAN, PMFBY, etc.).

    Curated by admins. Eligibility rules stored as structured JSON so the
    matching engine can evaluate them without an LLM. Always carries an
    official_url — never act on scheme details without confirming on the
    official portal.
    """
    __tablename__ = "government_schemes"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(40), unique=True, nullable=False, index=True)  # e.g. "pm-kisan"
    name = db.Column(db.String(180), nullable=False)
    category = db.Column(db.String(40), nullable=False, index=True)
    description = db.Column(db.Text, nullable=True)
    benefit_summary = db.Column(db.Text, nullable=True)       # e.g. "₹6,000/year in 3 installments via DBT"
    official_url = db.Column(db.String(255), nullable=False)  # mandatory — never act without official source

    # Eligibility rules, structured for deterministic matching:
    # {"states": [...], "land_min_acres": 0, "land_max_acres": null,
    #  "categories": ["landholding_farmer"], "crops": [...], "exclusions": [...]}
    eligibility_rules = db.Column(db.JSON, nullable=True)

    # Key dates / cadence: {"installments_per_year": 3, "enrollment_window": "open", "deadline": "2026-08-15"}
    key_dates = db.Column(db.JSON, nullable=True)

    active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    def to_dict(self):
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "category": self.category,
            "description": self.description,
            "benefit_summary": self.benefit_summary,
            "official_url": self.official_url,
            "eligibility_rules": self.eligibility_rules or {},
            "key_dates": self.key_dates or {},
            "active": self.active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class SchemeEligibilityMatch(db.Model):
    """A matched (or non-matched) scheme for a specific farmer, with eKYC/enrollment status."""
    __tablename__ = "scheme_eligibility_matches"

    id = db.Column(db.Integer, primary_key=True)
    farmer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    scheme_id = db.Column(db.Integer, db.ForeignKey("government_schemes.id"), nullable=False, index=True)
    eligible = db.Column(db.Boolean, nullable=False, default=False)
    confidence = db.Column(db.Float, nullable=False, default=0.0)  # 0–1; <1 when profile incomplete
    match_reasons = db.Column(db.JSON, nullable=True)   # ["state:Maharashtra", "landholding_farmer"]
    gaps = db.Column(db.JSON, nullable=True)            # ["soil_data_missing"] — what's blocking higher confidence

    # Enrollment tracking
    enrollment_status = db.Column(db.String(20), nullable=False, default="not_started", index=True)
    # not_started → ekyc_pending → enrolled → benefit_received
    ekyc_status = db.Column(db.String(20), nullable=True)   # pending / complete / failed
    next_installment_due = db.Column(db.DateTime, nullable=True)

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    scheme = db.relationship("GovernmentScheme", backref=db.backref("matches", lazy=True))

    def to_dict(self, include_scheme=True):
        d = {
            "id": self.id,
            "farmer_id": self.farmer_id,
            "scheme_id": self.scheme_id,
            "eligible": self.eligible,
            "confidence": self.confidence,
            "match_reasons": self.match_reasons or [],
            "gaps": self.gaps or [],
            "enrollment_status": self.enrollment_status,
            "ekyc_status": self.ekyc_status,
            "next_installment_due": self.next_installment_due.isoformat() if self.next_installment_due else None,
        }
        if include_scheme and self.scheme:
            d["scheme"] = self.scheme.to_dict()
        return d


class InsurancePolicy(db.Model):
    """A farmer's crop insurance policy (typically PMFBY enrollment)."""
    __tablename__ = "insurance_policies"

    id = db.Column(db.Integer, primary_key=True)
    farmer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    field_id = db.Column(db.Integer, db.ForeignKey("fields.id"), nullable=True)
    insurance_type = db.Column(db.String(30), nullable=False, default="pmfby", index=True)
    policy_number = db.Column(db.String(120), nullable=True)
    crop_name = db.Column(db.String(80), nullable=True)
    season = db.Column(db.String(20), nullable=True)        # kharif / rabi / commercial
    sum_insured = db.Column(db.Float, nullable=True)
    premium_amount = db.Column(db.Float, nullable=True)
    premium_due_date = db.Column(db.DateTime, nullable=True)
    coverage_start = db.Column(db.DateTime, nullable=True)
    coverage_end = db.Column(db.DateTime, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="active", index=True)  # active / lapsed / claimed
    official_url = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    claims = db.relationship("InsuranceClaim", back_populates="policy", cascade="all, delete-orphan")

    def to_dict(self, include_claims=False):
        d = {
            "id": self.id,
            "farmer_id": self.farmer_id,
            "field_id": self.field_id,
            "insurance_type": self.insurance_type,
            "policy_number": self.policy_number,
            "crop_name": self.crop_name,
            "season": self.season,
            "sum_insured": self.sum_insured,
            "premium_amount": self.premium_amount,
            "premium_due_date": self.premium_due_date.isoformat() if self.premium_due_date else None,
            "coverage_start": self.coverage_start.isoformat() if self.coverage_start else None,
            "coverage_end": self.coverage_end.isoformat() if self.coverage_end else None,
            "status": self.status,
            "official_url": self.official_url,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_claims:
            d["claims"] = [c.to_dict() for c in self.claims]
        return d


class InsuranceClaim(db.Model):
    """An insurance claim — can be triggered by a weather event (Part J.3 + F.2).

    PMFBY localized crop damage must be reported within 72 hours to stay eligible.
    The 72-hour deadline is enforced as a soft guardrail (warning), not a hard
    block — the farmer may still attempt to file.
    """
    __tablename__ = "insurance_claims"

    id = db.Column(db.Integer, primary_key=True)
    policy_id = db.Column(db.Integer, db.ForeignKey("insurance_policies.id"), nullable=False, index=True)
    farmer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    trigger = db.Column(db.String(30), nullable=False, default="farmer_reported", index=True)
    trigger_event_ref = db.Column(db.String(120), nullable=True)  # weather_alert id / pest report id
    damage_description = db.Column(db.Text, nullable=True)
    affected_area_acres = db.Column(db.Float, nullable=True)
    estimated_loss = db.Column(db.Float, nullable=True)

    # 72-hour window tracking
    incident_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    deadline_at = db.Column(db.DateTime, nullable=True)   # incident_at + 72h
    submitted_at = db.Column(db.DateTime, nullable=True)

    status = db.Column(db.String(20), nullable=False, default="draft", index=True)
    payout_amount = db.Column(db.Float, nullable=True)
    official_url = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    policy = db.relationship("InsurancePolicy", back_populates="claims")

    @property
    def within_72h_window(self):
        if not self.deadline_at:
            return True
        # SQLite strips tzinfo — normalize to aware before comparing
        deadline = self.deadline_at
        if deadline.tzinfo is None:
            deadline = deadline.replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) <= deadline

    def to_dict(self):
        return {
            "id": self.id,
            "policy_id": self.policy_id,
            "farmer_id": self.farmer_id,
            "trigger": self.trigger,
            "trigger_event_ref": self.trigger_event_ref,
            "damage_description": self.damage_description,
            "affected_area_acres": self.affected_area_acres,
            "estimated_loss": self.estimated_loss,
            "incident_at": self.incident_at.isoformat() if self.incident_at else None,
            "deadline_at": self.deadline_at.isoformat() if self.deadline_at else None,
            "submitted_at": self.submitted_at.isoformat() if self.submitted_at else None,
            "status": self.status,
            "payout_amount": self.payout_amount,
            "official_url": self.official_url,
            "within_72h_window": self.within_72h_window,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
