from datetime import datetime, timedelta, timezone

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from sqlalchemy import or_

from app.extensions import db
from app.models.task import Task
from app.services import gamification_service
from app.utils.validators import uid_from_identity

tasks_bp = Blueprint("tasks", __name__)

VALID_TYPES = {
    "irrigation", "inspection", "fertilizer", "pest_control",
    "harvest", "machinery", "photo", "general", "other",
}
VALID_PRIORITIES = {"low", "medium", "high", "critical"}
VALID_STATUSES = {"pending", "scheduled", "completed", "missed"}


def _parse_dt(value):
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


@tasks_bp.route("", methods=["GET"])
@jwt_required()
def list_tasks():
    uid = uid_from_identity(get_jwt_identity())
    status = request.args.get("status")
    today_only = request.args.get("today") == "1"

    q = Task.query.filter_by(owner_id=uid)
    if status and status in VALID_STATUSES:
        q = q.filter_by(status=status)
    if today_only:
        now = datetime.now(timezone.utc)
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=1)
        q = q.filter(or_(Task.due_at.is_(None), Task.due_at.between(start, end)))

    tasks = q.order_by(Task.due_at.asc().nullslast(), Task.created_at.desc()).all()
    return jsonify({"tasks": [t.to_dict() for t in tasks]})


@tasks_bp.route("", methods=["POST"])
@jwt_required()
def create_task():
    uid = uid_from_identity(get_jwt_identity())
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    if not title or len(title) < 2:
        return jsonify({"error": "title is required"}), 400

    task_type = (data.get("task_type") or "general").lower()
    if task_type not in VALID_TYPES:
        task_type = "general"

    priority = (data.get("priority") or "medium").lower()
    if priority not in VALID_PRIORITIES:
        priority = "medium"

    task = Task(
        owner_id=uid,
        title=title,
        task_type=task_type,
        priority=priority,
        status=data.get("status", "pending"),
        due_at=_parse_dt(data.get("due_at")),
        farm_id=data.get("farm_id"),
        field_id=data.get("field_id"),
        crop_assignment_id=data.get("crop_assignment_id"),
        notes=data.get("notes"),
        source="manual",
    )
    db.session.add(task)
    db.session.commit()
    return jsonify({"task": task.to_dict()}), 201


@tasks_bp.route("/<int:task_id>", methods=["PUT"])
@jwt_required()
def update_task(task_id):
    uid = uid_from_identity(get_jwt_identity())
    task = Task.query.filter_by(id=task_id, owner_id=uid).first()
    if not task:
        return jsonify({"error": "Task not found"}), 404

    data = request.get_json(silent=True) or {}
    for attr in ("title", "notes", "farm_id", "field_id", "crop_assignment_id"):
        if attr in data:
            setattr(task, attr, data[attr])

    if "task_type" in data and data["task_type"] in VALID_TYPES:
        task.task_type = data["task_type"]
    if "priority" in data and data["priority"] in VALID_PRIORITIES:
        task.priority = data["priority"]
    if "due_at" in data:
        task.due_at = _parse_dt(data["due_at"])

    if "status" in data and data["status"] in VALID_STATUSES:
        was_completed = task.status == "completed"
        task.status = data["status"]
        if data["status"] == "completed":
            task.completed_at = datetime.now(timezone.utc)
        elif data["status"] != "completed":
            task.completed_at = None

    db.session.commit()

    # Gamification: update task-completion streak when a task is newly completed (Part O.5)
    gamification_result = None
    if task.status == "completed" and not was_completed:
        gamification_result = gamification_service.record_task_activity(uid)

    result = {"task": task.to_dict()}
    if gamification_result:
        result["gamification"] = gamification_result
    return jsonify(result)


@tasks_bp.route("/<int:task_id>", methods=["DELETE"])
@jwt_required()
def delete_task(task_id):
    uid = uid_from_identity(get_jwt_identity())
    task = Task.query.filter_by(id=task_id, owner_id=uid).first()
    if not task:
        return jsonify({"error": "Task not found"}), 404
    db.session.delete(task)
    db.session.commit()
    return jsonify({"deleted": True, "id": task_id})


@tasks_bp.route("/<int:task_id>/complete", methods=["POST"])
@jwt_required()
def complete_task(task_id):
    uid = uid_from_identity(get_jwt_identity())
    task = Task.query.filter_by(id=task_id, owner_id=uid).first()
    if not task:
        return jsonify({"error": "Task not found"}), 404
    task.status = "completed"
    task.completed_at = datetime.now(timezone.utc)
    db.session.commit()

    # Gamification: update task-completion streak (Part O.5)
    gamification_result = gamification_service.record_task_activity(uid)

    result = {"task": task.to_dict()}
    result["gamification"] = gamification_result
    return jsonify(result)
