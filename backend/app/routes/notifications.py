from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.extensions import db
from app.models.task import Notification
from app.services import sms_notification_service
from app.utils.validators import uid_from_identity

notifications_bp = Blueprint("notifications", __name__)


@notifications_bp.route("", methods=["GET"])
@jwt_required()
def list_notifications():
    uid = uid_from_identity(get_jwt_identity())
    unread_only = request.args.get("unread") == "1"
    q = Notification.query.filter_by(owner_id=uid)
    if unread_only:
        q = q.filter_by(is_read=False)
    notifs = q.order_by(Notification.created_at.desc()).limit(50).all()
    return jsonify({
        "notifications": [n.to_dict() for n in notifs],
        "unread_count": Notification.query.filter_by(owner_id=uid, is_read=False).count(),
    })


@notifications_bp.route("/<int:notif_id>/read", methods=["POST"])
@jwt_required()
def mark_read(notif_id):
    uid = uid_from_identity(get_jwt_identity())
    notif = Notification.query.filter_by(id=notif_id, owner_id=uid).first()
    if not notif:
        return jsonify({"error": "Notification not found"}), 404
    notif.is_read = True
    db.session.commit()
    return jsonify({"notification": notif.to_dict()})


@notifications_bp.route("/read-all", methods=["POST"])
@jwt_required()
def mark_all_read():
    uid = uid_from_identity(get_jwt_identity())
    Notification.query.filter_by(owner_id=uid, is_read=False).update(
        {"is_read": True}, synchronize_session=False
    )
    db.session.commit()
    return jsonify({"marked_read": True})


@notifications_bp.route("/sms-channels", methods=["GET"])
@jwt_required()
def list_sms_channels():
    """List SMS/WhatsApp deliveries for this farmer (audit/debug, Part H.5).

    Shows which CRITICAL/HIGH alerts were mirrored to non-app channels,
    with masked phone numbers — the full number is never echoed.
    """
    uid = uid_from_identity(get_jwt_identity())
    channels = sms_notification_service.list_sms_channels(uid)
    return jsonify({"channels": channels})
