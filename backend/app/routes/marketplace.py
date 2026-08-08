"""Farmer-facing Marketplace routes — browse products, place orders, reviews.

Spec Part I.2. AI filters by crop, soil, location, season, budget, farm size.
Trust layer: seller ratings/reviews, UPI payment, order tracking, return/dispute,
Verified Seller badge.
"""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.extensions import db
from app.models.marketplace import PRODUCT_CATEGORIES, Order, Product
from app.models.profile import CompanyProfile
from app.models.user import User
from app.services import marketplace_service
from app.utils.validators import uid_from_identity

marketplace_bp = Blueprint("marketplace", __name__)


def _require_farmer(uid):
    user = db.session.get(User, uid)
    if not user or not user.has_role("farmer"):
        return False, (jsonify({"error": "Farmer account required"}), 403)
    return True, None


@marketplace_bp.route("/products", methods=["GET"])
@jwt_required()
def browse_products():
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    category = request.args.get("category")
    crop = request.args.get("crop")
    region = request.args.get("region")
    query = request.args.get("q")
    verified_only = request.args.get("verified") == "1"
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)

    if category and category not in PRODUCT_CATEGORIES:
        return jsonify({"error": f"Invalid category. Choose from: {', '.join(PRODUCT_CATEGORIES)}"}), 400

    products, total = marketplace_service.search_products(
        category=category, crop=crop, region=region, query=query,
        verified_only=verified_only, page=page, per_page=per_page,
    )
    return jsonify({
        "products": [p.to_dict(include_company=True) for p in products],
        "total": total,
        "page": page,
        "per_page": per_page,
    })


@marketplace_bp.route("/products/<int:product_id>", methods=["GET"])
@jwt_required()
def get_product(product_id):
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    product = marketplace_service.get_product(product_id)
    if not product or not product.active:
        return jsonify({"error": "Product not found"}), 404
    return jsonify({"product": product.to_dict(include_inventory=True, include_company=True)})


@marketplace_bp.route("/products/<int:product_id>/reviews", methods=["GET"])
@jwt_required()
def list_reviews(product_id):
    product = marketplace_service.get_product(product_id)
    if not product:
        return jsonify({"error": "Product not found"}), 404
    return jsonify({"reviews": [r.to_dict() for r in product.reviews]})


@marketplace_bp.route("/products/<int:product_id>/reviews", methods=["POST"])
@jwt_required()
def add_review(product_id):
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    product = marketplace_service.get_product(product_id)
    if not product:
        return jsonify({"error": "Product not found"}), 404
    data = request.get_json(silent=True) or {}
    rating = data.get("rating")
    try:
        rating = int(rating)
    except (TypeError, ValueError):
        return jsonify({"error": "Rating (1-5) is required"}), 400
    try:
        review = marketplace_service.add_review(product_id, uid, rating, data.get("review_text"))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify({"review": review.to_dict()}), 201


@marketplace_bp.route("/orders", methods=["GET"])
@jwt_required()
def list_orders():
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    status = request.args.get("status")
    q = Order.query.filter_by(farmer_id=uid)
    if status:
        q = q.filter_by(status=status)
    orders = q.order_by(Order.created_at.desc()).all()
    return jsonify({"orders": [o.to_dict() for o in orders]})


@marketplace_bp.route("/orders", methods=["POST"])
@jwt_required()
def place_order():
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    data = request.get_json(silent=True) or {}
    items = data.get("items")
    if not items or not isinstance(items, list) or not items:
        return jsonify({"error": "items (list of {product_id, quantity}) is required"}), 400
    company_id = data.get("company_id")
    if not company_id:
        # Infer company from first product if not provided
        first_product = db.session.get(Product, items[0].get("product_id"))
        if not first_product:
            return jsonify({"error": "Invalid product in order"}), 400
        company_id = first_product.company_id

    # Validate all items belong to same company
    for item in items:
        p = db.session.get(Product, item.get("product_id"))
        if not p or p.company_id != company_id:
            return jsonify({"error": "All items must be from the same company"}), 400

    try:
        order = marketplace_service.place_order(
            farmer_id=uid,
            items=items,
            company_id=company_id,
            shipping_address=data.get("shipping_address"),
            payment_method=data.get("payment_method", "upi"),
            notes=data.get("notes"),
        )
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 400
    return jsonify({"order": order.to_dict()}), 201


@marketplace_bp.route("/orders/<int:order_id>/dispute", methods=["POST"])
@jwt_required()
def dispute_order(order_id):
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    order = db.session.get(Order, order_id)
    if not order or order.farmer_id != uid:
        return jsonify({"error": "Order not found"}), 404
    data = request.get_json(silent=True) or {}
    order = marketplace_service.dispute_order(order, data.get("reason"))
    return jsonify({"order": order.to_dict()})
