"""Government Schemes & Insurance routes (spec Part J.3).

Scheme matching, enrollment tracking (eKYC), insurance policy management, and
weather-triggered claim filing (72-hour window).

Epistemic caution: every response reminds the farmer that scheme details are
guidance, not legal/financial advice, and carries the official_url.
"""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.extensions import db
from app.models.user import User
from app.services import schemes_service
from app.utils.validators import uid_from_identity

schemes_bp = Blueprint("schemes", __name__)


def _require_farmer(uid):
    user = db.session.get(User, uid)
    if not user or not user.has_role("farmer"):
        return False, (jsonify({"error": "Farmer account required"}), 403)
    return True, None


@schemes_bp.route("/", methods=["GET"])
@jwt_required()
def list_all_schemes():
    """Browse the scheme catalog (reference data)."""
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    schemes_service.seed_schemes()  # idempotent — ensure catalog exists
    category = request.args.get("category")
    schemes = schemes_service.list_schemes(category=category)
    return jsonify({
        "schemes": [s.to_dict() for s in schemes],
        "note": "Scheme details are guidance, not legal advice. Confirm on the official portal before acting.",
    })


@schemes_bp.route("/matches", methods=["GET"])
@jwt_required()
def my_matches():
    """Get scheme eligibility matches for the logged-in farmer."""
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    matches = schemes_service.get_farmer_matches(uid)
    return jsonify({
        "matches": [m.to_dict() for m in matches],
        "note": "Eligibility is estimated from your farm profile. Confirm on the official portal before enrolling.",
    })


@schemes_bp.route("/matches/<int:match_id>/enrollment", methods=["PATCH"])
@jwt_required()
def update_enrollment(match_id):
    """Update enrollment / eKYC status for a matched scheme."""
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    data = request.get_json() or {}
    match = schemes_service.update_enrollment(
        match_id, uid,
        enrollment_status=data.get("enrollment_status"),
        ekyc_status=data.get("ekyc_status"),
    )
    if not match:
        return jsonify({"error": "Eligibility match not found"}), 404
    return jsonify({"match": match.to_dict()})


# ---- Insurance ----

@schemes_bp.route("/insurance/policies", methods=["GET"])
@jwt_required()
def list_policies():
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    policies = schemes_service.list_policies(uid)
    return jsonify({"policies": [p.to_dict(include_claims=True) for p in policies]})


@schemes_bp.route("/insurance/policies", methods=["POST"])
@jwt_required()
def add_policy():
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    data = request.get_json() or {}
    if not data.get("crop_name"):
        return jsonify({"error": "crop_name is required"}), 400
    policy = schemes_service.create_policy(uid, data)
    return jsonify({"policy": policy.to_dict()}), 201


@schemes_bp.route("/insurance/claims", methods=["POST"])
@jwt_required()
def file_claim():
    """File an insurance claim. Weather-triggered claims get a 72h deadline."""
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    data = request.get_json() or {}
    if not data.get("policy_id"):
        return jsonify({"error": "policy_id is required"}), 400
    trigger = data.get("trigger", "farmer_reported")
    claim, error = schemes_service.create_claim(uid, data, trigger=trigger)
    if error:
        return jsonify({"error": error}), 400
    return jsonify({
        "claim": claim.to_dict(),
        "note": ("PMFBY localized damage must be reported within 72 hours. "
                  "Confirm on the official portal: https://pmfby.gov.in/"),
    }), 201


@schemes_bp.route("/insurance/claims/<int:claim_id>/submit", methods=["POST"])
@jwt_required()
def submit_claim(claim_id):
    """Submit a draft claim. Warns (not blocks) if past 72h window."""
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    claim, warning = schemes_service.submit_claim(claim_id, uid)
    if not claim:
        return jsonify({"error": "Claim not found"}), 404
    resp = {"claim": claim.to_dict()}
    if warning == "past_72h_window":
        resp["warning"] = ("This claim is past the 72-hour reporting window. "
                           "You may still submit, but eligibility may be affected.")
    return jsonify(resp)


@schemes_bp.route("/insurance/claims", methods=["GET"])
@jwt_required()
def list_claims():
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    claims = schemes_service.list_claims(uid)
    return jsonify({"claims": [c.to_dict() for c in claims]})
