"""Regional Pest & Disease Network routes (spec Part E.4).

Aggregated, anonymized outbreak alerts + scan contribution opt-in/withdraw.

Security (Part N.4): only aggregated pattern data is ever returned. No farmer
identity, no farm-level detail — only counts, crop, symptom, region label.
"""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.extensions import db
from app.models.user import User
from app.services import regional_alerts_service
from app.utils.validators import uid_from_identity

regional_bp = Blueprint("regional_alerts", __name__)


def _require_farmer(uid):
    user = db.session.get(User, uid)
    if not user or not user.has_role("farmer"):
        return False, (jsonify({"error": "Farmer account required"}), 403)
    return True, None


@regional_bp.route("/", methods=["GET"])
@jwt_required()
def list_alerts():
    """List active regional pest/disease alerts, scoped near the farmer."""
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    crop = request.args.get("crop")
    priority = request.args.get("priority")
    alerts = regional_alerts_service.list_regional_alerts(
        farmer_uid=uid, crop=crop, priority=priority
    )
    return jsonify({
        "alerts": [a.to_dict() for a in alerts],
        "note": "Aggregated from opted-in scans across nearby farms. No individual farm data is exposed.",
    })


@regional_bp.route("/<int:report_id>", methods=["GET"])
@jwt_required()
def get_alert(report_id):
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    alert = regional_alerts_service.get_alert(report_id)
    if not alert:
        return jsonify({"error": "Regional alert not found"}), 404
    return jsonify({"alert": alert.to_dict()})


@regional_bp.route("/contributions", methods=["POST"])
@jwt_required()
def contribute_scan():
    """Opt a scan into the regional aggregation network (consent-based)."""
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    data = request.get_json() or {}
    scan_id = data.get("scan_id")
    consent = data.get("consent", True)
    if not scan_id:
        return jsonify({"error": "scan_id is required"}), 400
    contribution, error = regional_alerts_service.contribute_scan(scan_id, uid, consent=consent)
    if error:
        return jsonify({"error": error}), 400
    return jsonify({
        "contribution": contribution.to_dict(),
        "note": "Your scan contributes to anonymized regional alerts. You can withdraw at any time.",
    }), 201


@regional_bp.route("/contributions/<int:scan_id>/withdraw", methods=["POST"])
@jwt_required()
def withdraw(scan_id):
    """Withdraw a scan's contribution from the regional network."""
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    success = regional_alerts_service.withdraw_contribution(scan_id, uid)
    if not success:
        return jsonify({"error": "Contribution not found"}), 404
    return jsonify({"status": "withdrawn"})
