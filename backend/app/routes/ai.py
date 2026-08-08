"""AI routes: Daily Brief, Recommendations (with lifecycle), Q&A, Explainability.

Implements:
- Global explainability pattern (Part G.1): every AI number is tappable → reasoning trace
- AI Action Engine (Part G.2): AI proposes, farmer accepts/modifies/ignores
- Closing the loop (Part G.3): accept → task → outcome → memory update
"""

from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.extensions import db
from app.models.ai import AIRecommendation, OutcomeLog
from app.models.task import Task
from app.services import ai_service, memory_service
from app.utils.validators import uid_from_identity

ai_bp = Blueprint("ai", __name__)


@ai_bp.route("/brief", methods=["GET"])
@jwt_required()
def get_brief():
    """Generate the AI Daily Brief with reasoning traces (Part D.1, G.1)."""
    uid = uid_from_identity(get_jwt_identity())
    result = ai_service.generate_brief(uid)
    return jsonify({
        "brief": {
            "lines": result["lines"],
            "is_ai": result["is_ai"],
            "reasoning": result.get("reasoning", []),
            "note": "AI-generated" if result["is_ai"] else "Rule-based summary. Connects to LLM when API key is configured.",
        },
    })


@ai_bp.route("/recommendations", methods=["GET"])
@jwt_required()
def list_recommendations():
    """List AI recommendations, optionally filtered by status."""
    uid = uid_from_identity(get_jwt_identity())
    status = request.args.get("status")

    q = AIRecommendation.query.filter_by(owner_id=uid)
    if status:
        q = q.filter_by(status=status)
    recs = q.order_by(AIRecommendation.created_at.desc()).limit(50).all()
    return jsonify({"recommendations": [r.to_dict() for r in recs]})


@ai_bp.route("/recommendations/generate", methods=["POST"])
@jwt_required()
def generate_recommendations():
    """Generate new AI recommendations based on current farm context (Part G.2)."""
    uid = uid_from_identity(get_jwt_identity())
    recs = ai_service.generate_recommendations(uid)
    if not recs:
        return jsonify({"recommendations": [], "message": "No new recommendations at this time."})
    return jsonify({"recommendations": [r.to_dict() for r in recs]})


@ai_bp.route("/recommendations/<int:rec_id>/accept", methods=["POST"])
@jwt_required()
def accept_recommendation(rec_id):
    """Accept a recommendation → creates a task (closing the loop, Part G.3)."""
    uid = uid_from_identity(get_jwt_identity())
    rec = AIRecommendation.query.filter_by(id=rec_id, owner_id=uid).first()
    if not rec:
        return jsonify({"error": "Recommendation not found"}), 404
    if rec.status != "issued":
        return jsonify({"error": f"Recommendation already {rec.status}"}), 400

    body = request.get_json(silent=True) or {}

    # Create a task from the recommendation
    task = Task(
        owner_id=uid,
        field_id=rec.field_id,
        crop_assignment_id=rec.crop_assignment_id,
        title=rec.title,
        task_type=rec.recommendation_type,
        status="pending",
        priority=rec.priority,
        notes=rec.body,
        source="ai",
    )
    db.session.add(task)
    db.session.flush()

    rec.status = "accepted"
    rec.task_id = task.id
    rec.responded_at = datetime.now(timezone.utc)
    if body.get("note"):
        rec.farmer_note = body["note"]

    db.session.commit()
    return jsonify({"recommendation": rec.to_dict(), "task": task.to_dict()})


@ai_bp.route("/recommendations/<int:rec_id>/ignore", methods=["POST"])
@jwt_required()
def ignore_recommendation(rec_id):
    """Ignore a recommendation (Part G.3 lifecycle)."""
    uid = uid_from_identity(get_jwt_identity())
    rec = AIRecommendation.query.filter_by(id=rec_id, owner_id=uid).first()
    if not rec:
        return jsonify({"error": "Recommendation not found"}), 404
    if rec.status != "issued":
        return jsonify({"error": f"Recommendation already {rec.status}"}), 400

    body = request.get_json(silent=True) or {}
    rec.status = "ignored"
    rec.responded_at = datetime.now(timezone.utc)
    if body.get("note"):
        rec.farmer_note = body["note"]
    db.session.commit()
    return jsonify({"recommendation": rec.to_dict()})


@ai_bp.route("/recommendations/<int:rec_id>/outcome", methods=["POST"])
@jwt_required()
def log_outcome(rec_id):
    """Log the outcome of a completed recommendation (closing the loop, Part G.3).

    This is the key step that turns AI Memory from a static fact store into
    something that learns from this specific farm.
    """
    uid = uid_from_identity(get_jwt_identity())
    rec = AIRecommendation.query.filter_by(id=rec_id, owner_id=uid).first()
    if not rec:
        return jsonify({"error": "Recommendation not found"}), 404

    body = request.get_json(silent=True) or {}
    outcome_type = body.get("outcome_type", "neutral")
    if outcome_type not in ("positive", "negative", "neutral", "inconclusive"):
        return jsonify({"error": "outcome_type must be one of: positive, negative, neutral, inconclusive"}), 400

    was_correct = outcome_type == "positive"

    outcome = OutcomeLog(
        owner_id=uid,
        recommendation_id=rec.id,
        task_id=rec.task_id,
        outcome_type=outcome_type,
        outcome_description=body.get("description"),
        observed_value=body.get("observed_value"),
        recommendation_was_correct=was_correct,
    )
    db.session.add(outcome)

    if outcome_type in ("positive", "negative"):
        rec.status = "completed"
        rec.completed_at = datetime.now(timezone.utc)
    else:
        rec.status = "missed"

    # Store the outcome as a learned lesson in memory
    memory_service.store_outcome_lesson(
        owner_id=uid,
        recommendation_title=rec.title,
        outcome_description=body.get("description"),
        was_correct=was_correct,
    )

    db.session.commit()
    return jsonify({"outcome": outcome.to_dict(), "recommendation": rec.to_dict()})


@ai_bp.route("/ask", methods=["POST"])
@jwt_required()
def ask_question():
    """Free-form Q&A with scoped memory retrieval (Part G.2)."""
    uid = uid_from_identity(get_jwt_identity())
    body = request.get_json(silent=True) or {}
    question = (body.get("question") or "").strip()
    if not question:
        return jsonify({"error": "Question is required"}), 400
    if len(question) > 500:
        return jsonify({"error": "Question too long (max 500 characters)"}), 400

    result = ai_service.answer_question(uid, question)
    return jsonify({
        "answer": result["answer"],
        "reasoning": result["reasoning"],
        "is_ai": result["is_ai"],
        "epistemic_type": result.get("epistemic_type", "fact"),
        "confidence": result.get("confidence", 0.5),
    })


@ai_bp.route("/memory", methods=["GET"])
@jwt_required()
def list_memory():
    """View the farmer's AI memory entries, optionally filtered by scope."""
    uid = uid_from_identity(get_jwt_identity())
    scope = request.args.get("scope")

    q = db.session.query(AIRecommendation)  # placeholder, actually query AIMemory
    from app.models.ai import AIMemory
    q = AIMemory.query.filter_by(owner_id=uid, is_active=True)
    if scope:
        q = q.filter_by(scope=scope)
    entries = q.order_by(AIMemory.updated_at.desc()).limit(100).all()
    return jsonify({"memory": [m.to_dict() for m in entries]})
