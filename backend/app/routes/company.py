"""Company OS routes — portal, products, inventory, orders, verification.

Spec Part K. Only verified companies can list products in the marketplace
(Part K.5: Approved → Marketplace access).
"""

from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.extensions import db
from app.models.marketplace import PRODUCT_CATEGORIES, Order, Product
from app.models.profile import CompanyProfile
from app.models.user import User
from app.services import company_service, marketplace_service
from app.utils.validators import uid_from_identity

company_bp = Blueprint("company", __name__)


def _require_company(uid):
    """Return the company profile, or 403/404."""
    user = db.session.get(User, uid)
    if not user or not user.has_role("company"):
        return None, (jsonify({"error": "Company account required"}), 403)
    profile = company_service.get_company_profile(uid)
    if not profile:
        return None, (jsonify({"error": "Company profile not found. Complete onboarding first."}), 404)
    return profile, None


@company_bp.route("", methods=["GET"])
@jwt_required()
def company_dashboard():
    uid = uid_from_identity(get_jwt_identity())
    profile, err = _require_company(uid)
    if err:
        return err
    return jsonify(company_service.company_dashboard(profile.id))


# ---- Products (company-owned) ----

@company_bp.route("/products", methods=["GET"])
@jwt_required()
def list_company_products():
    uid = uid_from_identity(get_jwt_identity())
    profile, err = _require_company(uid)
    if err:
        return err
    products = Product.query.filter_by(company_id=profile.id).order_by(Product.created_at.desc()).all()
    return jsonify({"products": [p.to_dict(include_inventory=True) for p in products]})


@company_bp.route("/products", methods=["POST"])
@jwt_required()
def create_product():
    uid = uid_from_identity(get_jwt_identity())
    profile, err = _require_company(uid)
    if err:
        return err
    if not profile.verified:
        return jsonify({"error": "Your company must be verified before listing products. Submit verification under /company/verification."}), 403

    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    category = (data.get("category") or "").strip().lower()
    price = data.get("price")

    if not name or len(name) < 2:
        return jsonify({"error": "Product name is required"}), 400
    if category not in PRODUCT_CATEGORIES:
        return jsonify({"error": f"Invalid category. Choose from: {', '.join(PRODUCT_CATEGORIES)}"}), 400
    if price is None or float(price) < 0:
        return jsonify({"error": "A valid price is required"}), 400

    try:
        product = marketplace_service.create_product(profile.id, data)
    except Exception as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 400
    return jsonify({"product": product.to_dict(include_inventory=True)}), 201


@company_bp.route("/products/<int:product_id>", methods=["PUT"])
@jwt_required()
def update_product(product_id):
    uid = uid_from_identity(get_jwt_identity())
    profile, err = _require_company(uid)
    if err:
        return err
    product = db.session.get(Product, product_id)
    if not product or product.company_id != profile.id:
        return jsonify({"error": "Product not found"}), 404
    data = request.get_json(silent=True) or {}
    try:
        product = marketplace_service.update_product(product, data)
    except Exception as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 400
    return jsonify({"product": product.to_dict(include_inventory=True)})


@company_bp.route("/products/<int:product_id>/inventory", methods=["PUT"])
@jwt_required()
def update_inventory(product_id):
    uid = uid_from_identity(get_jwt_identity())
    profile, err = _require_company(uid)
    if err:
        return err
    product = db.session.get(Product, product_id)
    if not product or product.company_id != profile.id:
        return jsonify({"error": "Product not found"}), 404
    data = request.get_json(silent=True) or {}
    try:
        inv = marketplace_service.update_inventory(product, data)
    except Exception as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 400
    return jsonify({"inventory": inv.to_dict()})


@company_bp.route("/products/<int:product_id>", methods=["DELETE"])
@jwt_required()
def delete_product(product_id):
    uid = uid_from_identity(get_jwt_identity())
    profile, err = _require_company(uid)
    if err:
        return err
    product = db.session.get(Product, product_id)
    if not product or product.company_id != profile.id:
        return jsonify({"error": "Product not found"}), 404
    # Soft-delete: deactivate rather than destroy order history
    product.active = False
    db.session.commit()
    return jsonify({"message": "Product deactivated"})


# ---- Orders (company view) ----

@company_bp.route("/orders", methods=["GET"])
@jwt_required()
def list_company_orders():
    uid = uid_from_identity(get_jwt_identity())
    profile, err = _require_company(uid)
    if err:
        return err
    status = request.args.get("status")
    q = Order.query.filter_by(company_id=profile.id)
    if status:
        q = q.filter_by(status=status)
    orders = q.order_by(Order.created_at.desc()).all()
    return jsonify({"orders": [o.to_dict() for o in orders]})


@company_bp.route("/orders/<int:order_id>/status", methods=["POST"])
@jwt_required()
def advance_order(order_id):
    uid = uid_from_identity(get_jwt_identity())
    profile, err = _require_company(uid)
    if err:
        return err
    order = db.session.get(Order, order_id)
    if not order or order.company_id != profile.id:
        return jsonify({"error": "Order not found"}), 404
    data = request.get_json(silent=True) or {}
    new_status = (data.get("status") or "").strip().lower()
    try:
        order = marketplace_service.advance_order_status(order, new_status)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify({"order": order.to_dict()})


# ---- Verification ----

@company_bp.route("/verification", methods=["GET"])
@jwt_required()
def get_verification():
    uid = uid_from_identity(get_jwt_identity())
    profile, err = _require_company(uid)
    if err:
        return err
    ver = profile.verification
    return jsonify({"verification": ver.to_dict() if ver else None, "company_verified": profile.verified})


@company_bp.route("/verification/submit", methods=["POST"])
@jwt_required()
def submit_verification():
    uid = uid_from_identity(get_jwt_identity())
    profile, err = _require_company(uid)
    if err:
        return err
    data = request.get_json(silent=True) or {}
    business_info = data.get("business_info")
    if not business_info or not isinstance(business_info, dict):
        return jsonify({"error": "business_info is required"}), 400
    documents = data.get("documents", [])
    try:
        ver = company_service.submit_verification(profile.id, business_info, documents)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify({"verification": ver.to_dict()}), 201
