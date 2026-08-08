"""Admin OS routes (Part L).

Master dashboard, farmer management, AI control, alert engine config, audit logs,
system health, and moderation queue. All routes require admin role — checked via
_require_admin(). Audit-logged for accountability.
"""
from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.extensions import db
from app.models.company import CompanyVerification
from app.models.user import Role, User
from app.services import admin_service, company_service
from app.utils.validators import uid_from_identity

admin_bp = Blueprint("admin", __name__)


def _require_admin(uid):
    """Only admin role can access these routes. Returns (user, error_response)."""
    user = db.session.get(User, uid)
    if not user:
        return None, (jsonify({"error": "Authentication required"}), 403)
    if not user.has_role("admin"):
        return None, (jsonify({"error": "Admin access required"}), 403)
    return user, None


@admin_bp.route("/", methods=["GET"])
@jwt_required()
def overview():
    """Master dashboard (Part L.2) — realtime aggregate counts."""
    uid = uid_from_identity(get_jwt_identity())
    user, err = _require_admin(uid)
    if err:
        return err
    return jsonify(admin_service.admin_overview())


@admin_bp.route("/farmers", methods=["GET"])
@jwt_required()
def farmers():
    """Farmer management (Part L.3) — search, filter, paginated, redacted."""
    uid = uid_from_identity(get_jwt_identity())
    user, err = _require_admin(uid)
    if err:
        return err
    search = request.args.get("search")
    suspended = request.args.get("suspended") == "true"
    verified = request.args.get("verified") == "true"
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 20))
    return jsonify(admin_service.list_farmers(
        search=search, suspended_only=suspended, verified_only=verified,
        page=page, per_page=per_page,
    ))


@admin_bp.route("/farmers/<int:farmer_id>/suspend", methods=["POST"])
@jwt_required()
def suspend_farmer(farmer_id):
    uid = uid_from_identity(get_jwt_identity())
    user, err = _require_admin(uid)
    if err:
        return err
    result, error = admin_service.set_farmer_status(farmer_id, is_active=False, admin_id=uid)
    if error:
        return jsonify({"error": error}), 404
    return jsonify({"farmer": result})


@admin_bp.route("/farmers/<int:farmer_id>/reactivate", methods=["POST"])
@jwt_required()
def reactivate_farmer(farmer_id):
    uid = uid_from_identity(get_jwt_identity())
    user, err = _require_admin(uid)
    if err:
        return err
    result, error = admin_service.set_farmer_status(farmer_id, is_active=True, admin_id=uid)
    if error:
        return jsonify({"error": error}), 404
    return jsonify({"farmer": result})


@admin_bp.route("/farmers/<int:farmer_id>/verify", methods=["POST"])
@jwt_required()
def verify_farmer(farmer_id):
    uid = uid_from_identity(get_jwt_identity())
    user, err = _require_admin(uid)
    if err:
        return err
    result, error = admin_service.verify_farmer(farmer_id, admin_id=uid)
    if error:
        return jsonify({"error": error}), 404
    return jsonify({"farmer": result})


@admin_bp.route("/companies", methods=["GET"])
@jwt_required()
def companies():
    """List all companies + verification status."""
    uid = uid_from_identity(get_jwt_identity())
    user, err = _require_admin(uid)
    if err:
        return err
    companies = User.query.filter_by(role=Role.COMPANY).order_by(User.created_at.desc()).all()
    result = []
    for c in companies:
        d = c.to_dict()
        ver = CompanyVerification.query.filter_by(company_id=c.id).first()
        d["verification_status"] = ver.status if ver else "none"
        result.append(d)
    return jsonify({"companies": result})


@admin_bp.route("/verification/<int:ver_id>/review", methods=["POST"])
@jwt_required()
def review_verification(ver_id):
    """Admin approves/rejects company verification (Part K.5)."""
    uid = uid_from_identity(get_jwt_identity())
    user, err = _require_admin(uid)
    if err:
        return err
    data = request.get_json(silent=True) or {}
    decision = data.get("decision")  # "approved" or "rejected"
    reason = data.get("rejection_reason")
    if decision not in ("approved", "rejected"):
        return jsonify({"error": "decision must be 'approved' or 'rejected'"}), 400
    try:
        ver = company_service.review_verification(ver_id, decision, reviewer_id=uid,
                                                   rejection_reason=reason)
    except ValueError as e:
        return jsonify({"error": str(e)}), 404
    admin_service.log_action(
        actor_id=uid, actor_role="admin", action=f"verify_company_{decision}",
        resource_type="company_verification", resource_id=ver_id,
        detail=f"Verification {ver_id} {decision}",
    )
    return jsonify({"verification": ver.to_dict()})


@admin_bp.route("/ai", methods=["GET"])
@jwt_required()
def ai_control():
    """Admin AI control (Part L.3) — model health, recommendation stats."""
    uid = uid_from_identity(get_jwt_identity())
    user, err = _require_admin(uid)
    if err:
        return err
    return jsonify(admin_service.ai_control_stats())


@admin_bp.route("/alerts/rules", methods=["GET"])
@jwt_required()
def list_alert_rules():
    """List configurable alert rules (Part L.4)."""
    uid = uid_from_identity(get_jwt_identity())
    user, err = _require_admin(uid)
    if err:
        return err
    return jsonify({"rules": admin_service.list_alert_rules()})


@admin_bp.route("/alerts/rules", methods=["POST"])
@jwt_required()
def create_alert_rule():
    uid = uid_from_identity(get_jwt_identity())
    user, err = _require_admin(uid)
    if err:
        return err
    data = request.get_json(silent=True) or {}
    required = ["name", "rule_type", "metric", "operator", "threshold"]
    for field in required:
        if field not in data:
            return jsonify({"error": f"Missing field: {field}"}), 400
    rule = admin_service.create_alert_rule(
        name=data["name"], rule_type=data["rule_type"], metric=data["metric"],
        operator=data["operator"], threshold=float(data["threshold"]),
        priority=data.get("priority", "HIGH"),
    )
    admin_service.log_action(
        actor_id=uid, actor_role="admin", action="create_alert_rule",
        resource_type="alert_rule", resource_id=rule["id"],
    )
    return jsonify({"rule": rule}), 201


@admin_bp.route("/alerts/rules/<int:rule_id>", methods=["PATCH"])
@jwt_required()
def toggle_alert_rule(rule_id):
    uid = uid_from_identity(get_jwt_identity())
    user, err = _require_admin(uid)
    if err:
        return err
    data = request.get_json(silent=True) or {}
    enabled = data.get("enabled")
    if enabled is None:
        return jsonify({"error": "Missing field: enabled"}), 400
    rule = admin_service.toggle_alert_rule(rule_id, enabled)
    if not rule:
        return jsonify({"error": "Rule not found"}), 404
    admin_service.log_action(
        actor_id=uid, actor_role="admin", action="toggle_alert_rule",
        resource_type="alert_rule", resource_id=rule_id,
        detail=f"enabled={enabled}",
    )
    return jsonify({"rule": rule})


@admin_bp.route("/alerts/rules/<int:rule_id>", methods=["DELETE"])
@jwt_required()
def delete_alert_rule(rule_id):
    uid = uid_from_identity(get_jwt_identity())
    user, err = _require_admin(uid)
    if err:
        return err
    ok = admin_service.delete_alert_rule(rule_id)
    if not ok:
        return jsonify({"error": "Rule not found"}), 404
    admin_service.log_action(
        actor_id=uid, actor_role="admin", action="delete_alert_rule",
        resource_type="alert_rule", resource_id=rule_id,
    )
    return jsonify({"deleted": True})


@admin_bp.route("/audit-logs", methods=["GET"])
@jwt_required()
def audit_logs():
    """Audit log viewer (Part L.2) — filterable, paginated."""
    uid = uid_from_identity(get_jwt_identity())
    user, err = _require_admin(uid)
    if err:
        return err
    action = request.args.get("action")
    actor = request.args.get("actor_id", type=int)
    page = int(request.args.get("page", 1))
    return jsonify(admin_service.list_audit_logs(
        action=action, actor_id=actor, page=page,
    ))


@admin_bp.route("/system-health", methods=["GET"])
@jwt_required()
def system_health():
    """System health snapshot (Part L.2)."""
    uid = uid_from_identity(get_jwt_identity())
    user, err = _require_admin(uid)
    if err:
        return err
    return jsonify(admin_service.system_health())


@admin_bp.route("/moderation", methods=["GET"])
@jwt_required()
def moderation():
    """Community moderation queue (Part L.1)."""
    uid = uid_from_identity(get_jwt_identity())
    user, err = _require_admin(uid)
    if err:
        return err
    return jsonify(admin_service.moderation_queue())
