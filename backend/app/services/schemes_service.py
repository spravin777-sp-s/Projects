"""Government Schemes & Insurance service (spec Part J.3).

Scheme matching: auto-matches eligible schemes against the farm profile
(land size, crop, state, category). Deterministic rule-based matching —
NOT an LLM guess — so eligibility is auditable.

Insurance: policy tracking, premium due dates, and claim-filing assistance
triggered directly off a weather event. PMFBY localized crop damage must be
reported within 72 hours — enforced as a soft guardrail (warning), not a hard
block.

Epistemic posture (Part N.5 / J.3): every scheme/eligibility/insurance record
treats its details as guidance, not legal or financial advice, and always
carries an official_url for the farmer to confirm on the government portal.
"""

from datetime import datetime, timedelta, timezone

from app.extensions import db
from app.models.farm import CropAssignment, Farm
from app.models.profile import FarmerProfile
from app.models.schemes import (
    CLAIM_TRIGGERS,
    GovernmentScheme,
    InsuranceClaim,
    InsurancePolicy,
    SchemeEligibilityMatch,
)
from app.models.user import User


# ---- Seed data: reference schemes (curated, official-source-backed) ----

SEED_SCHEMES = [
    {
        "code": "pm-kisan",
        "name": "PM-KISAN (Pradhan Mantri Kisan Samman Nidhi)",
        "category": "income_support",
        "description": (
            "Income support scheme for landholding farmer families. Benefit is "
            "transferred directly to the beneficiary's bank account via DBT."
        ),
        "benefit_summary": "₹6,000/year, paid in three ₹2,000 installments via Direct Benefit Transfer.",
        "official_url": "https://pmkisan.gov.in/",
        "eligibility_rules": {
            "categories": ["landholding_farmer"],
            "land_min_acres": 0,
            "exclusions": [
                "institutional_landholders",
                "income_tax_payers",
                "government_employees",
                "constitutional_post_holders",
            ],
        },
        "key_dates": {"installments_per_year": 3},
    },
    {
        "code": "pmfby",
        "name": "PMFBY (Pradhan Mantri Fasal Bima Yojana)",
        "category": "crop_insurance",
        "description": (
            "Comprehensive crop insurance scheme protecting farmers against "
            "natural calamities, pests and diseases. Government subsidizes "
            "the bulk of the actuarial premium."
        ),
        "benefit_summary": (
            "Farmer premiums: ~2% for Kharif, ~1.5% for Rabi, ~5% for "
            "commercial/horticultural crops. Localized damage must be reported "
            "within 72 hours."
        ),
        "official_url": "https://pmfby.gov.in/",
        "eligibility_rules": {
            "categories": ["loanee_farmer", "non_loanee_farmer"],
            "land_min_acres": 0,
            "crops": [],  # all notified crops
        },
        "key_dates": {
            "localized_damage_report_window_hours": 72,
            "seasons": ["kharif", "rabi", "commercial"],
        },
    },
]


def seed_schemes():
    """Idempotently seed the reference scheme catalog (curated, official-backed)."""
    created = 0
    for seed in SEED_SCHEMES:
        existing = GovernmentScheme.query.filter_by(code=seed["code"]).first()
        if existing:
            continue
        scheme = GovernmentScheme(
            code=seed["code"],
            name=seed["name"],
            category=seed["category"],
            description=seed["description"],
            benefit_summary=seed["benefit_summary"],
            official_url=seed["official_url"],
            eligibility_rules=seed["eligibility_rules"],
            key_dates=seed["key_dates"],
            active=True,
        )
        db.session.add(scheme)
        created += 1
    db.session.commit()
    return created


def list_schemes(category=None):
    q = GovernmentScheme.query.filter_by(active=True)
    if category:
        q = q.filter_by(category=category)
    return q.order_by(GovernmentScheme.name).all()


def get_scheme(scheme_id):
    return db.session.get(GovernmentScheme, scheme_id)


def _farmer_profile(uid):
    return FarmerProfile.query.filter_by(user_id=uid).first()


def _farmer_farms(uid):
    return Farm.query.filter_by(owner_id=uid).all()


def _farmer_crops(uid):
    """Return set of crop names the farmer currently has assigned."""
    farms = _farmer_farms(uid)
    crop_names = set()
    for farm in farms:
        for field in farm.fields:
            for ca in field.crop_assignments:
                if ca.status in ("planning", "planted", "growing"):
                    crop_names.add(ca.crop_name)
    # also include onboarding crop if set
    prof = _farmer_profile(uid)
    if prof and prof.onboarding_crop and prof.onboarding_crop != "not_sure":
        crop_names.add(prof.onboarding_crop)
    return crop_names


def _total_land_acres(uid):
    farms = _farmer_farms(uid)
    if not farms:
        return None
    total = 0.0
    has_data = False
    for farm in farms:
        if farm.total_area_acres is not None:
            total += farm.total_area_acres
            has_data = True
    return total if has_data else None


def _farmer_state(uid):
    """Derive a region/state label from the farmer's profile location."""
    prof = _farmer_profile(uid)
    if prof and prof.location_label:
        # location_label may be "Pune, Maharashtra" — take the last part
        parts = [p.strip() for p in prof.location_label.split(",")]
        return parts[-1].lower() if parts else None
    return None


def _evaluate_eligibility(scheme, uid):
    """Deterministically evaluate a scheme against a farmer's profile.

    Returns (eligible: bool, confidence: float, reasons: list, gaps: list).
    Confidence < 1.0 when the profile is incomplete (can't fully confirm).
    """
    rules = scheme.eligibility_rules or {}
    reasons = []
    gaps = []
    confidence = 1.0

    land_acres = _total_land_acres(uid)
    if land_acres is None:
        gaps.append("land_area_not_provided")
        confidence -= 0.3
    else:
        land_min = rules.get("land_min_acres", 0)
        if land_acres >= land_min:
            reasons.append(f"land_area:{land_acres}acres")
        else:
            return False, 0.5, [], ["land_below_threshold"]

    # State matching (if scheme rules restrict states)
    restricted_states = rules.get("states")
    if restricted_states:
        state = _farmer_state(uid)
        if not state:
            gaps.append("state_not_provided")
            confidence -= 0.2
        elif state not in [s.lower() for s in restricted_states]:
            return False, 0.4, [], ["state_not_eligible"]
        else:
            reasons.append(f"state:{state}")

    # Category check — landholding_farmer requires at least having a farm on file
    categories = rules.get("categories", [])
    if categories:
        farms = _farmer_farms(uid)
        if farms:
            reasons.append("has_farm_on_file")
        else:
            gaps.append("no_farm_registered")
            confidence -= 0.4

    # Crop check (if scheme restricts to specific crops)
    rule_crops = rules.get("crops")
    if rule_crops:  # non-empty list means restricted to those crops
        farmer_crops = _farmer_crops(uid)
        if not farmer_crops:
            gaps.append("no_active_crops")
            confidence -= 0.2
        elif not farmer_crops.intersection({c.lower() for c in rule_crops}):
            return False, 0.5, [], ["crops_not_matching"]

    eligible = confidence >= 0.5
    confidence = max(0.0, min(1.0, confidence))
    return eligible, confidence, reasons, gaps


def match_schemes_for_farmer(uid):
    """Match all active schemes against a farmer's profile. Creates/updates matches."""
    seed_schemes()  # ensure catalog exists
    schemes = list_schemes()
    results = []
    for scheme in schemes:
        existing = SchemeEligibilityMatch.query.filter_by(
            farmer_id=uid, scheme_id=scheme.id
        ).first()
        eligible, confidence, reasons, gaps = _evaluate_eligibility(scheme, uid)
        if existing:
            existing.eligible = eligible
            existing.confidence = confidence
            existing.match_reasons = reasons
            existing.gaps = gaps
        else:
            existing = SchemeEligibilityMatch(
                farmer_id=uid,
                scheme_id=scheme.id,
                eligible=eligible,
                confidence=confidence,
                match_reasons=reasons,
                gaps=gaps,
            )
            db.session.add(existing)
        results.append(existing)
    db.session.commit()
    return results


def get_farmer_matches(uid):
    """Return existing eligibility matches for a farmer (re-evaluates first)."""
    return match_schemes_for_farmer(uid)


def get_match(match_id):
    return db.session.get(SchemeEligibilityMatch, match_id)


def update_enrollment(match_id, uid, enrollment_status=None, ekyc_status=None):
    match = get_match(match_id)
    if not match or match.farmer_id != uid:
        return None
    if enrollment_status:
        match.enrollment_status = enrollment_status
    if ekyc_status:
        match.ekyc_status = ekyc_status
    db.session.commit()
    return match


# ---- Insurance ----

def list_policies(uid):
    return InsurancePolicy.query.filter_by(farmer_id=uid).order_by(
        InsurancePolicy.created_at.desc()
    ).all()


def create_policy(uid, payload):
    policy = InsurancePolicy(
        farmer_id=uid,
        field_id=payload.get("field_id"),
        insurance_type=payload.get("insurance_type", "pmfby"),
        policy_number=payload.get("policy_number"),
        crop_name=payload.get("crop_name"),
        season=payload.get("season"),
        sum_insured=payload.get("sum_insured"),
        premium_amount=payload.get("premium_amount"),
        premium_due_date=payload.get("premium_due_date"),
        coverage_start=payload.get("coverage_start"),
        coverage_end=payload.get("coverage_end"),
        official_url=payload.get("official_url", "https://pmfby.gov.in/"),
        status="active",
    )
    db.session.add(policy)
    db.session.commit()
    return policy


def get_policy(policy_id):
    return db.session.get(InsurancePolicy, policy_id)


def create_claim(uid, payload, trigger="farmer_reported"):
    """Create an insurance claim. If weather-triggered, sets the 72h deadline."""
    if trigger not in CLAIM_TRIGGERS:
        trigger = "farmer_reported"
    policy_id = payload.get("policy_id")
    policy = get_policy(policy_id)
    if not policy or policy.farmer_id != uid:
        return None, "policy_not_found"

    now = datetime.now(timezone.utc)
    deadline = now + timedelta(hours=72) if trigger == "weather_event" else None

    claim = InsuranceClaim(
        policy_id=policy_id,
        farmer_id=uid,
        trigger=trigger,
        trigger_event_ref=payload.get("trigger_event_ref"),
        damage_description=payload.get("damage_description"),
        affected_area_acres=payload.get("affected_area_acres"),
        estimated_loss=payload.get("estimated_loss"),
        incident_at=now,
        deadline_at=deadline,
        status="draft",
        official_url=payload.get("official_url", "https://pmfby.gov.in/"),
    )
    db.session.add(claim)
    db.session.commit()
    return claim, None


def submit_claim(claim_id, uid):
    """Submit a draft claim. Warns (but does not block) if past 72h window."""
    claim = db.session.get(InsuranceClaim, claim_id)
    if not claim or claim.farmer_id != uid:
        return None, "claim_not_found"
    claim.submitted_at = datetime.now(timezone.utc)
    claim.status = "submitted"
    db.session.commit()
    # Return whether it was within the 72h window for the caller to warn
    return claim, None if claim.within_72h_window else "past_72h_window"


def list_claims(uid):
    return InsuranceClaim.query.filter_by(farmer_id=uid).order_by(
        InsuranceClaim.created_at.desc()
    ).all()
