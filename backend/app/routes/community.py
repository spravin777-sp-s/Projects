"""Community & Knowledge Layer routes (spec Part J.2).

Regional groups, Q&A threads, harvest/success posts, expert-verified replies
pinned above the rest. Moderation routes into Admin OS (Part L.1).

Lightweight by design — a farming tool first, not a social network.
"""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.extensions import db
from app.models.user import User
from app.services import community_service
from app.utils.validators import uid_from_identity

community_bp = Blueprint("community", __name__)


def _require_farmer_or_admin(uid):
    """Farmers post/reply; admins can also reply (expert-verified) and moderate."""
    user = db.session.get(User, uid)
    if not user:
        return False, (jsonify({"error": "Authentication required"}), 403)
    if user.has_role("farmer") or user.has_role("admin"):
        return True, None
    return False, (jsonify({"error": "Farmer or admin account required"}), 403)


def _require_farmer(uid):
    user = db.session.get(User, uid)
    if not user or not user.has_role("farmer"):
        return False, (jsonify({"error": "Farmer account required"}), 403)
    return True, None


def _author_role(uid):
    user = db.session.get(User, uid)
    if not user:
        return "farmer"
    return user.role.value if hasattr(user.role, "value") else str(user.role)


@community_bp.route("/groups", methods=["GET"])
@jwt_required()
def list_groups():
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    region = request.args.get("region")
    groups = community_service.list_groups(region=region)
    return jsonify({"groups": [g.to_dict() for g in groups]})


@community_bp.route("/posts", methods=["GET"])
@jwt_required()
def list_posts():
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    group_id = request.args.get("group_id", type=int)
    post_type = request.args.get("post_type")
    crop = request.args.get("crop")
    region = request.args.get("region")
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)
    posts, total = community_service.list_posts(
        group_id=group_id, post_type=post_type, crop=crop,
        region=region, page=page, per_page=per_page,
    )
    return jsonify({
        "posts": [p.to_dict(author_name=community_service._author_name(p.author_id)) for p in posts],
        "total": total,
        "page": page,
        "per_page": per_page,
    })


@community_bp.route("/posts", methods=["POST"])
@jwt_required()
def create_post():
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    data = request.get_json() or {}
    if not data.get("title"):
        return jsonify({"error": "title is required"}), 400
    post = community_service.create_post(uid, data)
    return jsonify({"post": post.to_dict(author_name=community_service._author_name(post.author_id))}), 201


@community_bp.route("/posts/<int:post_id>", methods=["GET"])
@jwt_required()
def get_post(post_id):
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    post = community_service.get_post(post_id, increment_view=True)
    if not post or post.status != "visible":
        return jsonify({"error": "Post not found"}), 404
    replies = community_service.list_replies(post_id)
    return jsonify({
        "post": post.to_dict(
            include_replies=False,
            author_name=community_service._author_name(post.author_id),
        ),
        "replies": [r.to_dict(author_name=community_service._author_name(r.author_id)) for r in replies],
    })


@community_bp.route("/posts/<int:post_id>/upvote", methods=["POST"])
@jwt_required()
def upvote_post(post_id):
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    post = community_service.upvote_post(post_id)
    if not post:
        return jsonify({"error": "Post not found"}), 404
    return jsonify({"upvotes": post.upvotes})


@community_bp.route("/posts/<int:post_id>/replies", methods=["POST"])
@jwt_required()
def create_reply(post_id):
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer_or_admin(uid)
    if not ok:
        return err
    data = request.get_json() or {}
    if not data.get("body"):
        return jsonify({"error": "body is required"}), 400
    role = _author_role(uid)
    reply, error = community_service.create_reply(post_id, uid, data, author_role=role)
    if error:
        return jsonify({"error": error}), 400
    return jsonify({
        "reply": reply.to_dict(author_name=community_service._author_name(reply.author_id)),
        "is_expert_verified": reply.is_expert_verified,
    }), 201


@community_bp.route("/replies/<int:reply_id>/upvote", methods=["POST"])
@jwt_required()
def upvote_reply(reply_id):
    uid = uid_from_identity(get_jwt_identity())
    ok, err = _require_farmer(uid)
    if not ok:
        return err
    reply = community_service.upvote_reply(reply_id)
    if not reply:
        return jsonify({"error": "Reply not found"}), 404
    return jsonify({"upvotes": reply.upvotes})
