"""Expert & Agronomist Consultation routes (spec Part J.1).

Directory of verified experts, booking (voice call / async question), scan
escalation (AI low-confidence → Ask an Expert), and rating.
"""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.extensions import db
from app.models.user import User
from app.services import expert_service
from app.utils.validators import uid_from_identity

experts_bp = Blueprint("experts", __name__)


def _require_farmer(uid):
    user = db.session.get(User, uid)
    if not user or not user.has_role("farmer"):
        return False, (jsonify({"error": "Farmer account required"}), 403)
    return True, None


@experts_bp.route("/", methods=["GET"])
@jwt_required()
def list_experts():
    """Browse the expert directory. KVK (free) listed first."""
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    crop = request.args.get("crop")
    region = request.args.get("region")
    expert_type = request.args.get("expert_type")
    kvk_only = request.args.get("kvk_only") == "1"
    experts = expert_service.list_experts(crop=crop, region=region, expert_type=expert_type, kvk_only=kvk_only)
    return jsonify({
        "experts": [e.to_dict() for e in experts],
        "note": "KVK (Krishi Vigyan Kendra) is India's free government extension service. Paid options listed alongside.",
    })


@experts_bp.route("/<int:expert_id>", methods=["GET"])
@jwt_required()
def get_expert(expert_id):
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    expert = expert_service.get_expert(expert_id)
    if not expert:
        return jsonify({"error": "Expert not found"}), 404
    return jsonify({"expert": expert.to_dict()})


@experts_bp.route("/consultations", methods=["POST"])
@jwt_required()
def request_consultation():
    """Request a consultation. scan_id attaches a scan for escalation."""
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    data = request.get_json() or {}
    if not data.get("expert_id"):
        return jsonify({"error": "expert_id is required"}), 400
    consultation, error = expert_service.request_consultation(uid, data)
    if error:
        return jsonify({"error": error}), 400
    return jsonify({"consultation": consultation.to_dict(include_expert=True)}), 201


@experts_bp.route("/consultations", methods=["GET"])
@jwt_required()
def my_consultations():
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    consultations = expert_service.list_farmer_consultations(uid)
    return jsonify({"consultations": [c.to_dict(include_expert=True) for c in consultations]})


@experts_bp.route("/consultations/<int:consultation_id>/rate", methods=["POST"])
@jwt_required()
def rate_consultation(consultation_id):
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    data = request.get_json() or {}
    rating = data.get("rating")
    if rating is None:
        return jsonify({"error": "rating (1-5) is required"}), 400
    consultation, error = expert_service.rate_consultation(consultation_id, uid, int(rating))
    if error:
        return jsonify({"error": error}), 400
    return jsonify({"consultation": consultation.to_dict(include_expert=True)})
