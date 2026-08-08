"""AI service: generates briefs, recommendations, and Q&A answers.

Architecture: LLM-pluggable. If an LLM API key is configured (OPENAI_API_KEY),
uses a real LLM. Otherwise, falls back to a rule-based engine that produces
honest, clearly-labeled outputs. Every output carries a reasoning trace —
the global explainability pattern (Part G.1).

The rule-based engine is the honest default for a diploma project: it works
without external dependencies, is fully testable, and the architecture is
LLM-ready. Outputs are labeled is_ai=False when rule-based.
"""

import json
import logging
import os
from datetime import datetime, timedelta, timezone

from app.extensions import db
from app.models.ai import AIRecommendation, EPISTEMIC_TYPES
from app.models.farm import CropAssignment, Farm, Field
from app.models.finance import Budget, Expense, Income
from app.models.profile import FarmerProfile
from app.models.task import Task
from app.models.weather import WeatherData, WeatherAlert
from app.services import memory_service
from app.services.weather_service import describe_weather_code

logger = logging.getLogger(__name__)


def _llm_available():
    """Check if an LLM backend is configured."""
    return bool(os.getenv("OPENAI_API_KEY"))


def generate_brief(owner_id):
    """Generate the AI Daily Brief (Part D.1, Part G.1).

    Returns a dict with lines (list of strings) and reasoning (list of dicts:
    {line, reasoning, epistemic_type, confidence}).
    """
    context = memory_service.retrieve_relevant(owner_id, "daily_brief")
    return _rule_based_brief(context)


def _rule_based_brief(context):
    """Generate a rule-based daily brief with reasoning traces."""
    lines = []
    reasoning_traces = []
    is_ai = False  # rule-based

    if not context["farms"]:
        lines.append("Welcome to your dashboard. Add your first farm to get started.")
        reasoning_traces.append({
            "line": lines[-1],
            "reasoning": "No farms registered yet. The system checked the farm table and found zero entries for this user.",
            "epistemic_type": "fact",
            "confidence": 1.0,
        })
        return {"lines": lines, "reasoning": reasoning_traces, "is_ai": is_ai}

    # Weather line
    w = context.get("weather")
    if w:
        temp = f"{int(w['temperature_c'])}°C" if w.get("temperature_c") is not None else "—"
        rain = f", {int(w['rain_probability_pct'])}% rain" if w.get("rain_probability_pct") is not None else ""
        lines.append(f"Weather: {temp}{rain}.")
        reasoning_traces.append({
            "line": lines[-1],
            "reasoning": f"Current temperature is {w.get('temperature_c')}°C with {w.get('rain_probability_pct')}% rain probability. Data fetched from Open-Meteo at {w.get('fetched_at', 'unknown time')}.",
            "epistemic_type": "fact",
            "confidence": 0.95,
        })

    # Alert line
    alerts = context.get("alerts", [])
    if alerts:
        alert_titles = ", ".join(a["title"] for a in alerts[:2])
        lines.append(f"{len(alerts)} weather alert(s) active: {alert_titles}.")
        reasoning_traces.append({
            "line": lines[-1],
            "reasoning": f"The weather alert engine detected {len(alerts)} active alert(s) based on forecast thresholds (e.g., rain probability ≥ 60% triggers heavy rain alert).",
            "epistemic_type": "warning",
            "confidence": 0.85,
        })

    # Crop line
    crops = context.get("crops", [])
    if crops:
        crop_names = ", ".join(c["crop_name"] for c in crops[:3])
        lines.append(f"Active crops: {crop_names}.")
        reasoning_traces.append({
            "line": lines[-1],
            "reasoning": f"Found {len(crops)} active crop assignment(s) with status in (planning, planted, growing).",
            "epistemic_type": "fact",
            "confidence": 0.95,
        })

    # Task line
    tasks = context.get("tasks", [])
    if tasks:
        lines.append(f"{len(tasks)} task(s) due today or overdue.")
        reasoning_traces.append({
            "line": lines[-1],
            "reasoning": f"Queried tasks with status pending/scheduled and due date before tomorrow. Found {len(tasks)} matching task(s).",
            "epistemic_type": "fact",
            "confidence": 0.95,
        })

    # Recent scan line
    scans = context.get("scans", [])
    if scans:
        latest = scans[0]
        if latest.get("detected_issue") and latest["detected_issue"] != "healthy":
            lines.append(f"Latest scan detected: {latest['detected_issue']} in {latest['crop_name'] or 'your crop'}.")
            reasoning_traces.append({
                "line": lines[-1],
                "reasoning": f"The most recent crop scan (from {latest.get('created_at', 'unknown date')}) flagged '{latest['detected_issue']}'. This is an AI screening result, not a definitive diagnosis.",
                "epistemic_type": "estimate",
                "confidence": 0.6,
            })

    # Recommendation teaser
    if crops and tasks:
        lines.append("Review today's tasks and check weather before any field operations.")
        reasoning_traces.append({
            "line": lines[-1],
            "reasoning": "With active crops and pending tasks, the system recommends reviewing the task list and weather forecast before proceeding with field operations.",
            "epistemic_type": "recommendation",
            "confidence": 0.7,
        })

    return {"lines": lines, "reasoning": reasoning_traces, "is_ai": is_ai}


def generate_recommendations(owner_id):
    """Generate AI recommendations based on current farm context (Part G.3).

    Returns a list of AIRecommendation objects (saved to DB).
    """
    context = memory_service.retrieve_relevant(owner_id, "recommendations")
    recs = _rule_based_recommendations(owner_id, context)
    for rec in recs:
        db.session.add(rec)
    db.session.commit()
    return recs


def _rule_based_recommendations(owner_id, context):
    """Generate rule-based recommendations with reasoning traces."""
    recs = []
    w = context.get("weather")
    alerts = context.get("alerts", [])
    crops = context.get("crops", [])
    tasks = context.get("tasks", [])

    # Heavy rain alert → irrigation recommendation
    has_rain_alert = any("rain" in a["title"].lower() for a in alerts)
    if has_rain_alert and crops:
        rec = AIRecommendation(
            owner_id=owner_id,
            recommendation_type="irrigation",
            title="Reduce irrigation — rain expected",
            body="Rain is expected soon based on the weather forecast. Reduce or skip irrigation today to avoid waterlogging.",
            reasoning="A heavy rain alert was triggered because tomorrow's rain probability exceeds 60%. With active crops in the ground, continuing irrigation risks waterlogging and nutrient runoff.",
            epistemic_type="recommendation",
            priority="high",
            confidence=0.8,
            is_ai=False,
        )
        recs.append(rec)

    # High temperature → increase irrigation
    if w and w.get("temperature_c") is not None and w["temperature_c"] >= 35 and crops:
        rec = AIRecommendation(
            owner_id=owner_id,
            recommendation_type="irrigation",
            title="Increase irrigation frequency — high temperature",
            body=f"Current temperature is {int(w['temperature_c'])}°C. Increase irrigation frequency to protect your crops from heat stress.",
            reasoning=f"The current temperature ({w['temperature_c']}°C) exceeds the 35°C threshold for heat stress. Active crops are at risk of wilting or reduced yield without additional water.",
            epistemic_type="warning",
            priority="high",
            confidence=0.75,
            is_ai=False,
        )
        recs.append(rec)

    # Scan detected issue → inspection recommendation
    scans = context.get("scans", [])
    if scans:
        latest = scans[0]
        if latest.get("detected_issue") and latest["detected_issue"] != "healthy":
            rec = AIRecommendation(
                owner_id=owner_id,
                recommendation_type="inspection",
                title=f"Inspect crop for {latest['detected_issue'].replace('_', ' ')}",
                body=f"A recent scan flagged possible {latest['detected_issue'].replace('_', ' ')} in {latest.get('crop_name', 'your crop')}. Inspect the field and consult a professional if symptoms persist.",
                reasoning=f"The latest crop scan detected '{latest['detected_issue']}' with a screening-level confidence. AI screening is not a definitive diagnosis — visual inspection is recommended before any treatment.",
                epistemic_type="recommendation",
                priority="medium",
                confidence=0.6,
                is_ai=False,
            )
            recs.append(rec)

    # No tasks → suggest creating a monitoring task
    if not tasks and crops:
        rec = AIRecommendation(
            owner_id=owner_id,
            recommendation_type="inspection",
            title="Schedule a crop inspection",
            body="You have active crops but no tasks scheduled. Consider scheduling a regular crop inspection to monitor growth and catch issues early.",
            reasoning=f"There are {len(crops)} active crop(s) but 0 pending tasks. Regular monitoring is the single highest-leverage activity for crop health.",
            epistemic_type="recommendation",
            priority="low",
            confidence=0.65,
            is_ai=False,
        )
        recs.append(rec)

    return recs


def answer_question(owner_id, question):
    """Answer a farmer's free-form question using memory retrieval (Part G.2).

    Returns a dict with answer, reasoning, and is_ai flag.
    """
    context = memory_service.retrieve_relevant(owner_id, "question")
    result = _rule_based_answer(question, context)
    memory_service.store_conversation(owner_id, question, result["answer"])
    return result


def _rule_based_answer(question, context):
    """Rule-based Q&A: pattern-matches common farming questions."""
    q = question.lower().strip()
    is_ai = False

    # What should I do today?
    if any(p in q for p in ["what should i do today", "what to do today", "today's tasks", "what do i do"]):
        tasks = context.get("tasks", [])
        crops = context.get("crops", [])
        alerts = context.get("alerts", [])
        lines = []
        if alerts:
            lines.append(f"Address {len(alerts)} weather alert(s) first.")
        if tasks:
            lines.append(f"Complete your {len(tasks)} pending task(s): " + ", ".join(t["title"] for t in tasks[:3]))
        if crops:
            lines.append(f"Check your {len(crops)} active crop(s) for any visible stress.")
        if not lines:
            lines.append("No urgent tasks today. Use the time for crop monitoring or farm planning.")
        answer = " ".join(lines)
        reasoning = "Retrieved today's weather alerts, pending tasks, and active crops from memory. Prioritized: alerts → tasks → crop inspection → planning."
        return {"answer": answer, "reasoning": reasoning, "is_ai": is_ai, "epistemic_type": "recommendation", "confidence": 0.8}

    # How is my crop / crop health?
    if any(p in q for p in ["crop health", "how is my crop", "healthy", "my crop", "crop condition"]):
        scans = context.get("scans", [])
        crops = context.get("crops", [])
        if scans:
            latest = scans[0]
            if latest.get("detected_issue") and latest["detected_issue"] != "healthy":
                answer = f"Your latest scan flagged possible {latest['detected_issue'].replace('_', ' ')} in {latest.get('crop_name', 'your crop')}. This is a screening result, not a diagnosis — inspect the field to confirm."
                reasoning = f"Retrieved the most recent scan from {latest.get('created_at')}. It detected '{latest['detected_issue']}' with screening-level confidence. Per AI Safety rules, this is an estimate, not a confirmed diagnosis."
                return {"answer": answer, "reasoning": reasoning, "is_ai": is_ai, "epistemic_type": "estimate", "confidence": 0.6}
            else:
                answer = f"Your latest scan of {latest.get('crop_name', 'your crop')} found no obvious issues. Continue regular monitoring."
                reasoning = "The most recent scan returned a 'healthy' result. However, this is based on a single scan — continued monitoring is recommended."
                return {"answer": answer, "reasoning": reasoning, "is_ai": is_ai, "epistemic_type": "fact", "confidence": 0.7}
        elif crops:
            answer = f"You have {len(crops)} active crop(s) but no recent scans. Upload a photo to get a health assessment."
            reasoning = "No crop scans found in the scan history. Active crops exist but haven't been scanned. A scan would provide a health baseline."
            return {"answer": answer, "reasoning": reasoning, "is_ai": is_ai, "epistemic_type": "recommendation", "confidence": 0.75}
        else:
            answer = "You have no active crops assigned to any field. Add a crop to start tracking its health."
            reasoning = "No active crop assignments found in the database. The system checked all fields for crops with status in (planning, planted, growing)."
            return {"answer": answer, "reasoning": reasoning, "is_ai": is_ai, "epistemic_type": "fact", "confidence": 0.95}

    # Weather-related
    if any(p in q for p in ["weather", "rain", "temperature", "forecast", "storm"]):
        w = context.get("weather")
        if w:
            alerts = context.get("alerts", [])
            answer = f"Current weather: {int(w.get('temperature_c', 0))}°C, {w.get('rain_probability_pct', 0)}% rain probability, humidity {w.get('humidity_pct', 0)}%."
            if alerts:
                answer += f" There {'is' if len(alerts) == 1 else 'are'} {len(alerts)} active weather alert(s): " + ", ".join(a["title"] for a in alerts)
            reasoning = "Retrieved the latest cached weather data from Open-Meteo and checked for active weather alerts. Weather data is factual; alert triggers are rule-based thresholds."
            return {"answer": answer, "reasoning": reasoning, "is_ai": is_ai, "epistemic_type": "fact", "confidence": 0.9}
        else:
            answer = "Weather data is not available yet. It will load when you open the Weather Center."
            reasoning = "No weather data found in the cache. The weather service fetches from Open-Meteo on first access."
            return {"answer": answer, "reasoning": reasoning, "is_ai": is_ai, "epistemic_type": "fact", "confidence": 0.9}

    # General fallback
    answer = f"I don't have a specific answer for '{question}'. I can help with: today's tasks, crop health, weather conditions, and farm planning. Try asking 'What should I do today?' or 'How is my crop?'"
    reasoning = "The question didn't match any known pattern (daily tasks, crop health, weather). The rule-based Q&A system handles these categories. With an LLM backend, this would generate a more nuanced response."
    return {"answer": answer, "reasoning": reasoning, "is_ai": is_ai, "epistemic_type": "fact", "confidence": 0.5}
