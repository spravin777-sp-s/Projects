from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.extensions import db
from app.models.profile import CompanyProfile, FarmerProfile
from app.models.user import Role, User
from app.utils.validators import uid_from_identity

onboarding_bp = Blueprint("onboarding", __name__)

SUPPORTED_CROPS = [
    "tomato", "corn", "wheat", "rice", "cotton", "sugarcane",
    "apple", "cashew", "mango", "banana", "chilli", "onion",
]


@onboarding_bp.route("/crops", methods=["GET"])
def list_crops():
    return jsonify({"crops": SUPPORTED_CROPS, "not_sure": "not_sure"})


@onboarding_bp.route("/farmer/complete", methods=["POST"])
@jwt_required()
def complete_farmer_onboarding():
    """Fast Path: location + current crop. Lands farmer on dashboard afterward."""
    uid = uid_from_identity(get_jwt_identity())
    user = db.session.get(User, uid)
    if not user:
        return jsonify({"error": "User not found"}), 404
    if not user.has_role("farmer"):
        return jsonify({"error": "Only farmer accounts can complete farmer onboarding"}), 403

    data = request.get_json(silent=True) or {}
    latitude = data.get("latitude")
    longitude = data.get("longitude")
    location_label = (data.get("location_label") or "").strip() or None
    crop = (data.get("crop") or "").strip().lower()

    # GPS optional; approximate OK. Crop must be known or "not_sure".
    if latitude is not None and longitude is not None:
        try:
            latitude = float(latitude)
            longitude = float(longitude)
        except (TypeError, ValueError):
            return jsonify({"error": "latitude/longitude must be numbers"}), 400
        if not (-90 <= latitude <= 90) or not (-180 <= longitude <= 180):
            return jsonify({"error": "latitude/longitude out of range"}), 400

    if not crop:
        return jsonify({"error": "Please pick a crop or 'not_sure'"}), 400
    if crop != "not_sure" and crop not in SUPPORTED_CROPS:
        return jsonify({"error": f"Unsupported crop. Pick from {SUPPORTED_CROPS} or 'not_sure'"}), 400

    profile = FarmerProfile.query.filter_by(user_id=uid).first()
    if not profile:
        profile = FarmerProfile(user_id=uid)
        db.session.add(profile)

    profile.latitude = latitude
    profile.longitude = longitude
    profile.location_label = location_label
    profile.onboarding_crop = crop
    profile.onboarding_complete = True
    profile.completion_pct = 10  # fast path gives a small base; deep setup fills the rest
    db.session.commit()

    return jsonify({
        "message": "Onboarding complete. Welcome to your dashboard.",
        "profile": profile.to_dict(),
        "next": "/farmer",
    })


@onboarding_bp.route("/farmer/profile", methods=["GET"])
@jwt_required()
def get_farmer_profile():
    uid = uid_from_identity(get_jwt_identity())
    user = db.session.get(User, uid)
    if not user:
        return jsonify({"error": "User not found"}), 404
    if not user.has_role("farmer"):
        return jsonify({"error": "Not a farmer account"}), 403
    profile = FarmerProfile.query.filter_by(user_id=uid).first()
    if not profile:
        return jsonify({"profile": None, "onboarding_complete": False})
    return jsonify({"profile": profile.to_dict(), "onboarding_complete": profile.onboarding_complete})


@onboarding_bp.route("/company/profile", methods=["POST"])
@jwt_required()
def complete_company_onboarding():
    uid = uid_from_identity(get_jwt_identity())
    user = db.session.get(User, uid)
    if not user:
        return jsonify({"error": "User not found"}), 404
    if not user.has_role("company"):
        return jsonify({"error": "Only company accounts can complete company onboarding"}), 403

    data = request.get_json(silent=True) or {}
    company_name = (data.get("company_name") or "").strip()
    business_type = (data.get("business_type") or "").strip() or None
    if not company_name or len(company_name) < 2:
        return jsonify({"error": "company_name is required"}), 400

    profile = CompanyProfile.query.filter_by(user_id=uid).first()
    if not profile:
        profile = CompanyProfile(user_id=uid)
        db.session.add(profile)
    profile.company_name = company_name
    profile.business_type = business_type
    db.session.commit()

    return jsonify({
        "message": "Company profile created.",
        "profile": profile.to_dict(),
        "next": "/company",
    })
