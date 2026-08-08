"""Memory service: scoped retrieval of farmer-specific memory (Part G.2).

Never blindly feed the entire database into the model — retrieve only what's
relevant to the current question. Memory is structured by scope:

- long_term: stable farm facts (soil type, water source, farming method)
- seasonal: current season information (active crops, current weather patterns)
- event: recent events (recent scans, recent task completions, weather alerts)
- conversation: recent AI interaction context (last few questions/answers)
"""

import logging
from datetime import datetime, timedelta, timezone

from app.extensions import db
from app.models.ai import AIMemory
from app.models.farm import CropAssignment, Farm, Field
from app.models.profile import FarmerProfile
from app.models.scan import CropScan
from app.models.task import Task
from app.models.weather import WeatherAlert, WeatherData

logger = logging.getLogger(__name__)


def store_memory(owner_id, scope, value, category=None, key=None, confidence=None, source="system"):
    """Store or update a memory entry. If key exists, update the value."""
    existing = None
    if key:
        existing = AIMemory.query.filter_by(
            owner_id=owner_id, scope=scope, key=key, is_active=True
        ).first()

    if existing:
        existing.value = value
        existing.confidence = confidence
        existing.updated_at = datetime.now(timezone.utc)
    else:
        entry = AIMemory(
            owner_id=owner_id,
            scope=scope,
            category=category,
            key=key,
            value=value,
            confidence=confidence,
            source=source,
        )
        db.session.add(entry)

    db.session.flush()
    return existing or entry


def retrieve_relevant(owner_id, question_type="general"):
    """Retrieve only the memory slice relevant to the current question.

    This is the core of the memory system (Part G.2): never feed the entire
    database into the model. Instead, assemble a context slice based on what
    the question needs.
    """
    context = {"question_type": question_type, "farms": [], "crops": [], "weather": None,
               "tasks": [], "scans": [], "alerts": [], "memory": {}}

    # Farm facts (always relevant)
    farms = Farm.query.filter_by(owner_id=owner_id).all()
    context["farms"] = [{
        "name": f.name,
        "total_area_acres": f.total_area_acres,
        "farming_method": f.farming_method,
        "fields": [{
            "name": fld.name,
            "soil_type": fld.soil_type,
            "irrigation_type": fld.irrigation_type,
            "water_source": fld.water_source,
            "area_acres": fld.area_acres,
        } for fld in f.fields],
    } for f in farms]

    # Active crops (always relevant for daily decisions)
    field_ids = [fld.id for f in farms for fld in f.fields]
    if field_ids:
        crops = (
            CropAssignment.query
            .filter(CropAssignment.field_id.in_(field_ids))
            .filter(CropAssignment.status.in_(["planning", "planted", "growing"]))
            .all()
        )
        context["crops"] = [{
            "crop_name": c.crop_name,
            "variety": c.variety,
            "season": c.season,
            "status": c.status,
        } for c in crops]

    # Weather (always relevant)
    weather = WeatherData.query.filter_by(owner_id=owner_id).order_by(
        WeatherData.fetched_at.desc()
    ).first()
    if weather:
        context["weather"] = {
            "temperature_c": weather.temperature_c,
            "rain_probability_pct": weather.rain_probability_pct,
            "humidity_pct": weather.humidity_pct,
            "wind_speed_kmh": weather.wind_speed_kmh,
            "fetched_at": weather.fetched_at.isoformat() if weather.fetched_at else None,
        }

    # Pending/scheduled tasks (relevant for "what should I do today")
    now = datetime.now(timezone.utc)
    today_end = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    tasks = (
        Task.query
        .filter_by(owner_id=owner_id)
        .filter(Task.status.in_(["pending", "scheduled"]))
        .filter((Task.due_at.is_(None)) | (Task.due_at < today_end))
        .order_by(Task.due_at.asc().nullslast())
        .limit(10)
        .all()
    )
    context["tasks"] = [{"title": t.title, "task_type": t.task_type, "priority": t.priority,
                         "status": t.status, "due_at": t.due_at.isoformat() if t.due_at else None} for t in tasks]

    # Recent scans (relevant for crop health questions)
    scans = (
        CropScan.query
        .filter_by(owner_id=owner_id)
        .order_by(CropScan.created_at.desc())
        .limit(5)
        .all()
    )
    context["scans"] = [{"crop_name": s.crop_name, "detected_issue": s.detected_issue,
                         "health_score": s.health_score, "created_at": s.created_at.isoformat() if s.created_at else None}
                        for s in scans]

    # Active weather alerts
    alerts = WeatherAlert.query.filter_by(owner_id=owner_id, is_active=True).all()
    context["alerts"] = [{"title": a.title, "body": a.body, "priority": a.priority} for a in alerts]

    # Long-term and seasonal memory entries
    for scope in ("long_term", "seasonal"):
        entries = AIMemory.query.filter_by(
            owner_id=owner_id, scope=scope, is_active=True
        ).all()
        context["memory"][scope] = [{"key": m.key, "value": m.value, "category": m.category} for m in entries]

    # Recent event memory (last 30 days)
    event_cutoff = now - timedelta(days=30)
    event_entries = (
        AIMemory.query
        .filter_by(owner_id=owner_id, scope="event", is_active=True)
        .filter(AIMemory.created_at >= event_cutoff)
        .order_by(AIMemory.created_at.desc())
        .limit(20)
        .all()
    )
    context["memory"]["event"] = [{"key": m.key, "value": m.value} for m in event_entries]

    # Recent conversation memory (last 5 interactions)
    conv_entries = (
        AIMemory.query
        .filter_by(owner_id=owner_id, scope="conversation", is_active=True)
        .order_by(AIMemory.created_at.desc())
        .limit(10)
        .all()
    )
    context["memory"]["conversation"] = [{"key": m.key, "value": m.value} for m in conv_entries]

    return context


def store_conversation(owner_id, question, answer):
    """Store a recent AI conversation for context continuity."""
    store_memory(
        owner_id=owner_id,
        scope="conversation",
        category="qa",
        key=f"q_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}",
        value=f"Q: {question}\nA: {answer}",
        source="ai",
    )


def store_outcome_lesson(owner_id, recommendation_title, outcome_description, was_correct):
    """When a recommendation's outcome is observed, store it as a learned lesson (Part G.3)."""
    lesson = f"Recommendation '{recommendation_title}' → {'correct' if was_correct else 'incorrect'}. {outcome_description or ''}"
    store_memory(
        owner_id=owner_id,
        scope="event",
        category="outcome_lesson",
        key=f"outcome_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}",
        value=lesson,
        confidence=0.9 if was_correct else 0.5,
        source="outcome",
    )
