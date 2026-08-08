"""Expert & Agronomist Consultation service (spec Part J.1).

The missing bridge from "AI says consult a professional" (AI Safety, Part N.5)
to an actual professional. Directory of verified agronomists, KVK extension
officers, and company agronomists. Book a voice call or send an async question
with a scan pre-attached.

KVK (Krishi Vigyan Kendra) is India's free government extension-service
network — surfaced as a no-cost fallback alongside paid options.
"""

from datetime import datetime, timezone

from app.extensions import db
from app.models.experts import CONSULTATION_STATUSES, CONSULTATION_TYPES, Consultation, ExpertProfile
from app.models.scan import CropScan


def list_experts(crop=None, region=None, expert_type=None, kvk_only=False):
    q = ExpertProfile.query.filter_by(available=True)
    if expert_type:
        q = q.filter_by(expert_type=expert_type)
    if kvk_only:
        q = q.filter_by(is_kvk=True)
    experts = q.order_by(
        ExpertProfile.is_kvk.desc(),   # free KVK first
        ExpertProfile.rating_avg.desc(),
    ).all()
    # Filter by crop/region in Python (JSON columns, SQLite-compat)
    result = []
    for e in experts:
        if crop and e.crops_expertise and crop.lower() not in [c.lower() for c in e.crops_expertise]:
            # allow experts with no crop restriction (empty list = all crops)
            if e.crops_expertise:
                continue
        if region and e.region_served and region.lower() not in e.region_served.lower():
            continue
        result.append(e)
    return result


def get_expert(expert_id):
    return db.session.get(ExpertProfile, expert_id)


def create_expert_profile(payload):
    """Admin-only: create a verified expert profile in the directory."""
    expert = ExpertProfile(
        user_id=payload.get("user_id"),
        name=payload["name"],
        expert_type=payload.get("expert_type", "agronomist"),
        specialization=payload.get("specialization"),
        crops_expertise=payload.get("crops_expertise", []),
        region_served=payload.get("region_served"),
        organization=payload.get("organization"),
        bio=payload.get("bio"),
        voice_call_fee=payload.get("voice_call_fee"),
        async_question_fee=payload.get("async_question_fee"),
        languages=payload.get("languages", []),
        is_kvk=payload.get("is_kvk", False),
        verified=payload.get("verified", True),
        available=payload.get("available", True),
    )
    db.session.add(expert)
    db.session.commit()
    return expert


def request_consultation(farmer_uid, payload):
    """Farmer requests a consultation. Can pre-attach a scan (escalation path)."""
    expert_id = payload.get("expert_id")
    expert = get_expert(expert_id)
    if not expert or not expert.available:
        return None, "expert_not_found"

    consultation_type = payload.get("consultation_type", "async_question")
    if consultation_type not in CONSULTATION_TYPES:
        return None, "invalid_consultation_type"

    scan_id = payload.get("scan_id")
    if scan_id:
        scan = db.session.get(CropScan, scan_id)
        if not scan or scan.owner_id != farmer_uid:
            return None, "scan_not_found"

    # Determine fee — KVK is free
    if expert.is_kvk:
        fee = 0.0
    elif consultation_type == "voice_call":
        fee = expert.voice_call_fee or 0.0
    else:
        fee = expert.async_question_fee or 0.0

    consultation = Consultation(
        farmer_id=farmer_uid,
        expert_id=expert_id,
        scan_id=scan_id,
        consultation_type=consultation_type,
        subject=payload.get("subject"),
        question=payload.get("question"),
        attachment_note=payload.get("attachment_note"),
        status="requested",
        fee=fee,
    )
    db.session.add(consultation)
    db.session.commit()
    return consultation, None


def list_farmer_consultations(farmer_uid):
    return Consultation.query.filter_by(farmer_id=farmer_uid).order_by(
        Consultation.created_at.desc()
    ).all()


def get_consultation(consultation_id):
    return db.session.get(Consultation, consultation_id)


def reply_to_consultation(consultation_id, expert_uid, reply_text):
    """Expert replies to a consultation (async question)."""
    consultation = get_consultation(consultation_id)
    if not consultation:
        return None, "consultation_not_found"
    # Verify the replier is the expert (or an admin acting for the expert)
    expert = consultation.expert
    if expert.user_id and expert.user_id != expert_uid:
        # allow admin (no expert.user_id) — admin manages replies for KVK without user accounts
        if expert.user_id is not None:
            return None, "not_authorized"
    consultation.expert_reply = reply_text
    consultation.replied_at = datetime.now(timezone.utc)
    consultation.status = "completed"
    db.session.commit()
    return consultation, None


def rate_consultation(consultation_id, farmer_uid, rating):
    """Farmer rates a completed consultation (1-5). Updates expert's rolling avg."""
    if not (1 <= rating <= 5):
        return None, "invalid_rating"
    consultation = get_consultation(consultation_id)
    if not consultation or consultation.farmer_id != farmer_uid:
        return None, "consultation_not_found"
    if consultation.status != "completed":
        return None, "not_completed"
    consultation.farmer_rating = rating

    # Update expert's rolling average
    expert = consultation.expert
    new_count = expert.rating_count + 1
    new_avg = ((expert.rating_avg * expert.rating_count) + rating) / new_count
    expert.rating_count = new_count
    expert.rating_avg = round(new_avg, 2)
    db.session.commit()
    return consultation, None
