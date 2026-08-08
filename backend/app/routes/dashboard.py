"""Dashboard aggregation endpoint: pulls real data from all subsystems.

No AI yet (Phase 2 adds the AI Daily Brief). Here we return structured real data
that the frontend renders into the Farm Control Room (spec Part D).
"""

from datetime import datetime, timedelta, timezone

from flask import Blueprint, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required
from sqlalchemy import func

from app.extensions import db
from app.models.farm import CropAssignment, Farm, Field
from app.models.finance import Budget, Expense, Income
from app.models.profile import FarmerProfile
from app.models.task import Notification, Task
from app.models.weather import WeatherAlert
from app.services.weather_service import describe_weather_code, get_weather_for_user
from app.utils.validators import uid_from_identity

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("", methods=["GET"])
@jwt_required()
def get_dashboard():
    uid = uid_from_identity(get_jwt_identity())
    now = datetime.now(timezone.utc)

    # --- Farm stats ---
    farms = Farm.query.filter_by(owner_id=uid).all()
    field_ids = [f.id for farm in farms for f in farm.fields]
    farm_ids = [f.id for f in farms]
    total_area = sum(f.total_area_acres or 0 for f in farms)

    active_crops = (
        CropAssignment.query
        .filter(CropAssignment.field_id.in_(field_ids))
        .filter(CropAssignment.status.in_(["planning", "planted", "growing"]))
        .all()
        if field_ids else []
    )

    # --- Tasks ---
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    today_end = today_start + timedelta(days=1)
    tasks_today = (
        Task.query.filter_by(owner_id=uid)
        .filter(Task.status.in_(["pending", "scheduled"]))
        .filter((Task.due_at.is_(None)) | (Task.due_at.between(today_start, today_end)))
        .order_by(Task.due_at.asc().nullslast())
        .limit(10)
        .all()
    )
    pending_tasks = Task.query.filter_by(owner_id=uid, status="pending").count()
    scheduled_tasks = Task.query.filter_by(owner_id=uid, status="scheduled").count()

    # --- Notifications ---
    unread_notifs = Notification.query.filter_by(owner_id=uid, is_read=False).count()
    recent_notifs = (
        Notification.query.filter_by(owner_id=uid)
        .order_by(Notification.created_at.desc())
        .limit(5)
        .all()
    )

    # --- Weather ---
    profile = FarmerProfile.query.filter_by(user_id=uid).first()
    lat = profile.latitude if profile else None
    lon = profile.longitude if profile else None
    weather = get_weather_for_user(uid, lat, lon)
    weather_dict = None
    weather_desc = None
    weather_emoji = None
    if weather:
        weather_dict = weather.to_dict()
        weather_desc, weather_emoji = describe_weather_code(weather.weather_code)

    active_alerts = (
        WeatherAlert.query.filter_by(owner_id=uid, is_active=True)
        .order_by(WeatherAlert.created_at.desc())
        .all()
    )

    # --- Finance ---
    year = now.year
    budget = Budget.query.filter_by(owner_id=uid, year=year).first()
    total_budget = budget.total_budget if budget else 0
    total_expenses = db.session.query(
        func.coalesce(func.sum(Expense.amount), 0)
    ).filter_by(owner_id=uid).scalar() or 0
    total_income = db.session.query(
        func.coalesce(func.sum(Income.amount), 0)
    ).filter_by(owner_id=uid).scalar() or 0
    profit = total_income - total_expenses
    remaining = total_budget - total_expenses

    # --- AI Daily Brief (Part G.1: uses AI service with reasoning traces) ---
    from app.services import ai_service
    from app.models.ai import AIRecommendation
    brief_result = ai_service.generate_brief(uid)
    brief_lines = brief_result["lines"]
    brief_is_ai = brief_result["is_ai"]
    brief_reasoning = brief_result.get("reasoning", [])

    # Recent AI recommendations (Part G.2 — AI Action Engine)
    pending_recs = (
        AIRecommendation.query
        .filter_by(owner_id=uid, status="issued")
        .order_by(AIRecommendation.created_at.desc())
        .limit(5)
        .all()
    )

    return jsonify({
        "user_id": uid,
        "generated_at": now.isoformat(),
        "farm_stats": {
            "farm_count": len(farms),
            "field_count": len(field_ids),
            "total_area_acres": round(total_area, 2),
            "active_crop_count": len(active_crops),
        },
        "weather": {
            "current": weather_dict,
            "description": weather_desc,
            "emoji": weather_emoji,
        } if weather_dict else None,
        "alerts": [a.to_dict() for a in active_alerts],
        "tasks_today": [t.to_dict() for t in tasks_today],
        "task_counts": {
            "pending": pending_tasks,
            "scheduled": scheduled_tasks,
            "today": len(tasks_today),
        },
        "notifications": {
            "unread_count": unread_notifs,
            "recent": [n.to_dict() for n in recent_notifs],
        },
        "finance": {
            "total_budget": float(total_budget),
            "total_expenses": float(total_expenses),
            "total_income": float(total_income),
            "remaining": float(remaining),
            "profit": float(profit),
            "roi_pct": round((profit / total_expenses) * 100, 1) if total_expenses > 0 else 0,
            "has_budget": budget is not None,
        },
        "crops": [
            {
                "id": c.id,
                "crop_name": c.crop_name,
                "variety": c.variety,
                "status": c.status,
                "season": c.season,
            }
            for c in active_crops
        ],
        "recommendations": [r.to_dict() for r in pending_recs],
        "brief": {
            "lines": brief_lines,
            "is_ai": brief_is_ai,
            "reasoning": brief_reasoning,
            "note": "AI-generated · tap any line for Why?" if brief_is_ai else "Rule-based summary. Connects to LLM when API key is configured.",
        },
        "profile_completion": profile.completion_pct if profile else 0,
    })

