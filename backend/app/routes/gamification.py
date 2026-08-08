"""Gamification routes (Part O.5) — streaks and badges.

Deliberately lightweight: never punitive, never a gate on core functionality.
This endpoint is read-only from the farmer's perspective; streaks and badges
are updated automatically when scans are uploaded or tasks completed.
"""

from flask import Blueprint, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.services import gamification_service
from app.utils.validators import uid_from_identity

gamification_bp = Blueprint("gamification", __name__)


@gamification_bp.route("/stats", methods=["GET"])
@jwt_required()
def get_stats():
    """Get the farmer's gamification profile: streaks + earned badges."""
    uid = uid_from_identity(get_jwt_identity())
    stats = gamification_service.get_gamification_stats(uid)
    return jsonify(stats)
