"""Gamification service — streaks and badges (Part O.5).

Streaks are computed from real activity (scan uploads, task completions), not
self-reported. A streak is consecutive calendar days with at least one activity
of the given type. If a day is missed, the streak resets to 0.

Badges are awarded when milestones are hit. Never punitive, never gating —
this exists to soften the Missed Photo problem (Part H.4), not punish.
"""

from datetime import date, datetime, timedelta, timezone

from app.extensions import db
from app.models.gamification import StreakRecord, Badge
from app.models.scan import CropScan
from app.models.task import Task

STREAK_TYPES = ("scan_upload", "task_completion")

BADGE_DEFINITIONS = [
    ("first_scan", "First Crop Scan", 1),
    ("streak_7_scan", "7-Day Scan Streak", 7),
    ("streak_30_scan", "30-Day Scan Streak", 30),
    ("streak_7_task", "7-Day Task Streak", 7),
    ("streak_30_task", "30-Day Task Streak", 30),
    ("health_improver", "Farm Health Improver", None),
    ("ten_tasks", "10 Tasks Completed", 10),
    ("fifty_scans", "50 Scans Uploaded", 50),
]


def _get_or_create_streak(farmer_id, streak_type):
    record = StreakRecord.query.filter_by(
        farmer_id=farmer_id, streak_type=streak_type
    ).first()
    if not record:
        record = StreakRecord(
            farmer_id=farmer_id, streak_type=streak_type,
            current_count=0, longest_count=0, last_activity_date=None,
        )
        db.session.add(record)
    return record


def _award_badge(farmer_id, badge_type, label):
    """Idempotently award a badge — returns True if newly awarded."""
    existing = Badge.query.filter_by(
        farmer_id=farmer_id, badge_type=badge_type
    ).first()
    if existing:
        return False
    db.session.add(Badge(farmer_id=farmer_id, badge_type=badge_type, label=label))
    return True


def record_scan_activity(farmer_id, scan_date=None):
    """Call after a scan is uploaded. Updates the scan_upload streak + badges."""
    today = (scan_date or datetime.now(timezone.utc)).date()
    streak = _get_or_create_streak(farmer_id, "scan_upload")

    if streak.last_activity_date == today:
        # Already counted today (multiple scans same day)
        pass
    elif streak.last_activity_date == today - timedelta(days=1):
        streak.current_count += 1
    else:
        # Streak broken (or first ever)
        streak.current_count = 1
    streak.last_activity_date = today
    streak.longest_count = max(streak.longest_count, streak.current_count)

    # Badges
    new_badges = []
    total_scans = CropScan.query.filter_by(owner_id=farmer_id).count()
    if _award_badge(farmer_id, "first_scan", "First Crop Scan"):
        new_badges.append("first_scan")
    if streak.current_count >= 7 and _award_badge(farmer_id, "streak_7_scan", "7-Day Scan Streak"):
        new_badges.append("streak_7_scan")
    if streak.current_count >= 30 and _award_badge(farmer_id, "streak_30_scan", "30-Day Scan Streak"):
        new_badges.append("streak_30_scan")
    if total_scans >= 50 and _award_badge(farmer_id, "fifty_scans", "50 Scans Uploaded"):
        new_badges.append("fifty_scans")

    db.session.flush()
    return {"streak": streak.to_dict(), "new_badges": new_badges}


def record_task_activity(farmer_id, completion_date=None):
    """Call after a task is completed. Updates the task_completion streak + badges."""
    today = (completion_date or datetime.now(timezone.utc)).date()
    streak = _get_or_create_streak(farmer_id, "task_completion")

    if streak.last_activity_date == today:
        pass
    elif streak.last_activity_date == today - timedelta(days=1):
        streak.current_count += 1
    else:
        streak.current_count = 1
    streak.last_activity_date = today
    streak.longest_count = max(streak.longest_count, streak.current_count)

    new_badges = []
    total_tasks = Task.query.filter_by(owner_id=farmer_id, status="completed").count()
    if streak.current_count >= 7 and _award_badge(farmer_id, "streak_7_task", "7-Day Task Streak"):
        new_badges.append("streak_7_task")
    if streak.current_count >= 30 and _award_badge(farmer_id, "streak_30_task", "30-Day Task Streak"):
        new_badges.append("streak_30_task")
    if total_tasks >= 10 and _award_badge(farmer_id, "ten_tasks", "10 Tasks Completed"):
        new_badges.append("ten_tasks")

    db.session.flush()
    return {"streak": streak.to_dict(), "new_badges": new_badges}


def get_gamification_stats(farmer_id):
    """Return the farmer's full gamification profile: streaks + badges."""
    streaks = {s.streak_type: s.to_dict() for s in
               StreakRecord.query.filter_by(farmer_id=farmer_id).all()}
    for st in STREAK_TYPES:
        if st not in streaks:
            streaks[st] = {
                "streak_type": st, "current_count": 0,
                "longest_count": 0, "last_activity_date": None,
            }
    badges = [b.to_dict() for b in
              Badge.query.filter_by(farmer_id=farmer_id).order_by(Badge.earned_at.desc()).all()]
    return {"streaks": streaks, "badges": badges}
