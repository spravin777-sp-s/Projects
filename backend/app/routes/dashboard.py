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

    # --- Rule-based brief (no AI; Phase 2 replaces this with the AI Daily Brief) ---
    brief_lines = _build_brief(
        farms=farms,
        active_crops=active_crops,
        weather=weather,
        weather_desc=weather_desc,
        tasks_today=tasks_today,
        active_alerts=active_alerts,
        profit=profit,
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
        "brief": {
            "lines": brief_lines,
            "is_ai": False,
            "note": "Rule-based summary. AI Daily Brief arrives in Phase 2.",
        },
        "profile_completion": profile.completion_pct if profile else 0,
    })


def _build_brief(farms, active_crops, weather, weather_desc, tasks_today, active_alerts, profit):
    """Generate a simple rule-based brief. Replaced by AI in Phase 2."""
    lines = []
    if not farms:
        lines.append("Welcome to your dashboard. Add your first farm to get started.")
        return lines

    if weather and weather_desc:
        temp = f"{int(weather.temperature_c)}°C" if weather.temperature_c is not None else "—"
        rain = (
            f"{int(weather.rain_probability_pct)}% rain"
            if weather.rain_probability_pct is not None else ""
        )
        lines.append(f"Weather: {weather_desc}, {temp}" + (f", {rain}" if rain else "."))

    if active_alerts:
        lines.append(f"{len(active_alerts)} weather alert(s) need attention.")

    if active_crops:
        crop_names = [c.crop_name for c in active_crops[:3]]
        lines.append(f"Active crops: {', '.join(crop_names)}.")

    if tasks_today:
        lines.append(f"{len(tasks_today)} task(s) due today.")

    if profit > 0:
        lines.append(f"Your farm is profitable: +₹{int(profit):,}.")
    elif profit < 0:
        lines.append(f"Your farm is currently at a loss: ₹{int(profit):,}.")
    else:
        lines.append("Add income and expense records to see your profit.")

    return lines
