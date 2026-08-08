"""Equipment & Labor Marketplace routes — farmer-to-farmer (spec Part I.3).

Security (Part N.4): location_label (district-level) only on browse. Precise
GPS revealed only to confirmed booking participants.
"""

from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.extensions import db
from app.models.equipment_labor import (
    MACHINE_TYPES,
    EquipmentBooking,
    EquipmentListing,
    LaborApplication,
    LaborPost,
)
from app.models.user import User
from app.services import equipment_labor_service
from app.utils.validators import uid_from_identity

equipment_bp = Blueprint("equipment", __name__)
labor_bp = Blueprint("labor", __name__)


def _require_farmer(uid):
    user = db.session.get(User, uid)
    if not user or not user.has_role("farmer"):
        return False, (jsonify({"error": "Farmer account required"}), 403)
    return True, None


def _parse_date(value):
    if not value:
        return None
    try:
        if value.endswith("Z"):
            value = value[:-1] + "+00:00"
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except (ValueError, TypeError):
        return None


# ---- Equipment ----

@equipment_bp.route("", methods=["GET"])
@jwt_required()
def list_equipment():
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    category = request.args.get("category")
    if category and category not in MACHINE_TYPES:
        return jsonify({"error": f"Invalid category. Choose from: {', '.join(MACHINE_TYPES)}"}), 400
    mine = request.args.get("mine") == "1"
    listings = equipment_labor_service.list_equipment(
        category=category,
        query=request.args.get("q"),
        available_only=not mine,
        owner_id=uid if mine else None,
    )
    return jsonify({"listings": [l.to_dict() for l in listings]})


@equipment_bp.route("", methods=["POST"])
@jwt_required()
def create_listing():
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    machine_type = (data.get("machine_type") or "").strip().lower()
    if not name or len(name) < 2:
        return jsonify({"error": "Equipment name is required"}), 400
    if machine_type not in MACHINE_TYPES:
        return jsonify({"error": f"Invalid machine_type. Choose from: {', '.join(MACHINE_TYPES)}"}), 400
    try:
        listing = equipment_labor_service.create_listing(uid, data)
    except Exception as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 400
    return jsonify({"listing": listing.to_dict()}), 201


@equipment_bp.route("/<int:listing_id>", methods=["PUT"])
@jwt_required()
def update_listing(listing_id):
    uid = uid_from_identity(get_jwt_identity())
    listing = equipment_labor_service.get_listing(listing_id)
    if not listing:
        return jsonify({"error": "Listing not found"}), 404
    if listing.owner_id != uid:
        return jsonify({"error": "You can only edit your own listings"}), 403
    data = request.get_json(silent=True) or {}
    try:
        listing = equipment_labor_service.update_listing(listing, data)
    except Exception as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 400
    return jsonify({"listing": listing.to_dict()})


# ---- Equipment bookings ----

@equipment_bp.route("/<int:listing_id>/book", methods=["POST"])
@jwt_required()
def request_booking(listing_id):
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    data = request.get_json(silent=True) or {}
    start_date = _parse_date(data.get("start_date"))
    end_date = _parse_date(data.get("end_date"))
    if not start_date or not end_date:
        return jsonify({"error": "start_date and end_date are required (ISO format)"}), 400
    if end_date < start_date:
        return jsonify({"error": "end_date must be after start_date"}), 400
    try:
        booking = equipment_labor_service.request_booking(
            listing_id, uid, start_date, end_date, data.get("notes"),
        )
    except (ValueError, PermissionError) as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify({"booking": booking.to_dict()}), 201


@equipment_bp.route("/bookings", methods=["GET"])
@jwt_required()
def list_bookings():
    """List bookings where the farmer is renter OR owner."""
    uid = uid_from_identity(get_jwt_identity())
    role = request.args.get("role")  # 'renter' or 'owner'; omit for both
    q = EquipmentBooking.query
    if role == "renter":
        q = q.filter_by(renter_id=uid)
    elif role == "owner":
        q = q.join(EquipmentListing).filter(EquipmentListing.owner_id == uid)
    else:
        q = q.join(EquipmentListing).filter(
            db.or_(EquipmentBooking.renter_id == uid, EquipmentListing.owner_id == uid)
        )
    bookings = q.order_by(EquipmentBooking.created_at.desc()).all()
    result = []
    for b in bookings:
        reveal = equipment_labor_service.booking_reveals_location(b, uid)
        result.append(b.to_dict(reveal_location=reveal))
    return jsonify({"bookings": result})


@equipment_bp.route("/bookings/<int:booking_id>/confirm", methods=["POST"])
@jwt_required()
def confirm_booking(booking_id):
    uid = uid_from_identity(get_jwt_identity())
    try:
        booking = equipment_labor_service.confirm_booking(booking_id, uid)
    except (ValueError, PermissionError) as exc:
        return jsonify({"error": str(exc)}), 400
    reveal = equipment_labor_service.booking_reveals_location(booking, uid)
    return jsonify({"booking": booking.to_dict(reveal_location=reveal)})


@equipment_bp.route("/bookings/<int:booking_id>/complete", methods=["POST"])
@jwt_required()
def complete_booking(booking_id):
    uid = uid_from_identity(get_jwt_identity())
    try:
        booking = equipment_labor_service.complete_booking(booking_id, uid)
    except (ValueError, PermissionError) as exc:
        return jsonify({"error": str(exc)}), 400
    reveal = equipment_labor_service.booking_reveals_location(booking, uid)
    return jsonify({"booking": booking.to_dict(reveal_location=reveal)})


@equipment_bp.route("/bookings/<int:booking_id>/cancel", methods=["POST"])
@jwt_required()
def cancel_booking(booking_id):
    uid = uid_from_identity(get_jwt_identity())
    try:
        booking = equipment_labor_service.cancel_booking(booking_id, uid)
    except (ValueError, PermissionError) as exc:
        return jsonify({"error": str(exc)}), 400
    reveal = equipment_labor_service.booking_reveals_location(booking, uid)
    return jsonify({"booking": booking.to_dict(reveal_location=reveal)})


# ---- Labor ----

@labor_bp.route("", methods=["GET"])
@jwt_required()
def list_labor_posts():
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    mine = request.args.get("mine") == "1"
    posts = equipment_labor_service.list_labor_posts(
        labor_type=request.args.get("labor_type"),
        query=request.args.get("q"),
        open_only=not mine,
        farmer_id=uid if mine else None,
    )
    return jsonify({"posts": [p.to_dict() for p in posts]})


@labor_bp.route("", methods=["POST"])
@jwt_required()
def create_labor_post():
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    labor_type = (data.get("labor_type") or "").strip().lower()
    if not title or len(title) < 3:
        return jsonify({"error": "Title is required (min 3 chars)"}), 400
    if labor_type not in ("harvest", "planting", "spraying", "weeding", "other"):
        return jsonify({"error": "Invalid labor_type"}), 400
    try:
        post = equipment_labor_service.create_labor_post(uid, {
            **data,
            "start_date": _parse_date(data.get("start_date")),
            "end_date": _parse_date(data.get("end_date")),
        })
    except Exception as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 400
    return jsonify({"post": post.to_dict()}), 201


@labor_bp.route("/<int:post_id>", methods=["GET"])
@jwt_required()
def get_labor_post(post_id):
    uid = uid_from_identity(get_jwt_identity())
    post = equipment_labor_service.get_labor_post(post_id)
    if not post:
        return jsonify({"error": "Labor post not found"}), 404
    is_owner = post.farmer_id == uid
    return jsonify({"post": post.to_dict(include_applications=is_owner, is_owner=is_owner)})


@labor_bp.route("/<int:post_id>/apply", methods=["POST"])
@jwt_required()
def apply_to_post(post_id):
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    data = request.get_json(silent=True) or {}
    applicant_name = (data.get("applicant_name") or "").strip()
    applicant_phone = (data.get("applicant_phone") or "").strip()
    if not applicant_name or len(applicant_name) < 2:
        return jsonify({"error": "applicant_name is required"}), 400
    if not applicant_phone:
        return jsonify({"error": "applicant_phone is required"}), 400
    try:
        application = equipment_labor_service.apply_to_labor_post(
            post_id, applicant_name, applicant_phone,
            data.get("experience"), data.get("availability"),
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify({"application": application.to_dict()}), 201


@labor_bp.route("/applications/<int:application_id>/review", methods=["POST"])
@jwt_required()
def review_application(application_id):
    uid = uid_from_identity(get_jwt_identity())
    data = request.get_json(silent=True) or {}
    decision = (data.get("decision") or "").strip().lower()
    try:
        application = equipment_labor_service.review_application(application_id, decision, uid)
    except (ValueError, PermissionError) as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify({"application": application.to_dict()})
