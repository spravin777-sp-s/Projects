from flask import Blueprint, jsonify, request
from flask_jwt_extended import (
    create_refresh_token,
    create_access_token,
    get_jwt_identity,
    jwt_required,
)
from flask_limiter.util import get_remote_address

from app.extensions import db
from app.models.profile import FarmerProfile, CompanyProfile
from app.models.user import Role, User
from app.utils.validators import validate_password, validate_phone

auth_bp = Blueprint("auth", __name__)

# Role choices exposed to the public; admin intentionally excluded.
PUBLIC_ROLES = ("farmer", "company")

# Stricter limits on auth endpoints to resist brute-force (Part L.6).
# Decorators are applied at registration time in create_app to access the limiter.
_LOGIN_LIMIT = "10 per minute"
_REGISTER_LIMIT = "5 per minute"


@auth_bp.route("/roles", methods=["GET"])
def list_roles():
    return jsonify({"roles": list(PUBLIC_ROLES)})


@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    phone = (data.get("phone") or "").strip()
    password = data.get("password") or ""
    role = (data.get("role") or "").strip().lower()
    preferred_language = (data.get("preferred_language") or "en").strip().lower()

    if not name or len(name) < 2:
        return jsonify({"error": "Name is required"}), 400
    if not validate_phone(phone):
        return jsonify({"error": "A valid phone number is required"}), 400
    if not validate_password(password):
        return jsonify({"error": "Password must be at least 6 characters"}), 400
    if role not in PUBLIC_ROLES:
        return jsonify({"error": "Invalid role. Choose farmer or company."}), 400

    if User.query.filter_by(phone=phone).first():
        return jsonify({"error": "Phone number already registered"}), 409

    user = User(
        name=name,
        phone=phone,
        preferred_language=preferred_language,
        role=Role[role.upper()],
    )
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    access = create_access_token(identity=str(user.id))
    refresh = create_refresh_token(identity=str(user.id))
    return jsonify({
        "user": user.to_dict(),
        "access_token": access,
        "refresh_token": refresh,
    }), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    phone = (data.get("phone") or "").strip()
    password = data.get("password") or ""

    if not phone or not password:
        return jsonify({"error": "Phone and password are required"}), 400

    user = User.query.filter_by(phone=phone).first()
    if not user or not user.check_password(password):
        return jsonify({"error": "Invalid credentials"}), 401
    if not user.is_active:
        return jsonify({"error": "Account disabled"}), 403

    access = create_access_token(identity=str(user.id))
    refresh = create_refresh_token(identity=str(user.id))
    return jsonify({
        "user": user.to_dict(),
        "access_token": access,
        "refresh_token": refresh,
    })


@auth_bp.route("/refresh", methods=["POST"])
@jwt_required(refresh=True)
def refresh():
    uid = get_jwt_identity()
    user = db.session.get(User, int(uid))
    if not user or not user.is_active:
        return jsonify({"error": "User not found or disabled"}), 404
    access = create_access_token(identity=str(user.id))
    return jsonify({"access_token": access})


@auth_bp.route("/me", methods=["GET"])
@jwt_required()
def me():
    uid = get_jwt_identity()
    user = db.session.get(User, int(uid))
    if not user:
        return jsonify({"error": "User not found"}), 404
    data = user.to_dict()
    # Include farmer/company profile for location + onboarding data
    if user.role == Role.FARMER:
        prof = FarmerProfile.query.filter_by(user_id=user.id).first()
        if prof:
            data["profile"] = prof.to_dict()
    elif user.role == Role.COMPANY:
        prof = CompanyProfile.query.filter_by(user_id=user.id).first()
        if prof:
            data["profile"] = prof.to_dict()
    return jsonify({"user": data})
