"""Gamification models — streaks and badges (Part O.5).

Deliberately lightweight, never punitive, never a gate on core functionality.
Streaks reward consistent photo uploads and task completion. Badges mark
Farm Health improvement milestones. Computed from real outcomes, not vanity.
"""

from datetime import datetime, timezone

from app.extensions import db


class StreakRecord(db.Model):
    __tablename__ = "streak_records"

    id = db.Column(db.Integer, primary_key=True)
    farmer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    streak_type = db.Column(db.String(20), nullable=False, index=True)  # scan_upload | task_completion
    current_count = db.Column(db.Integer, nullable=False, default=0)
    longest_count = db.Column(db.Integer, nullable=False, default=0)
    last_activity_date = db.Column(db.Date, nullable=True)  # the date of the most recent activity
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    __table_args__ = (db.UniqueConstraint("farmer_id", "streak_type", name="uq_streak_farmer_type"),)

    def to_dict(self):
        return {
            "streak_type": self.streak_type,
            "current_count": self.current_count,
            "longest_count": self.longest_count,
            "last_activity_date": self.last_activity_date.isoformat() if self.last_activity_date else None,
        }


class Badge(db.Model):
    __tablename__ = "badges"

    id = db.Column(db.Integer, primary_key=True)
    farmer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    badge_type = db.Column(db.String(40), nullable=False)  # first_scan | streak_7 | streak_30 | health_improver | ...
    label = db.Column(db.String(120), nullable=False)
    earned_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    __table_args__ = (db.UniqueConstraint("farmer_id", "badge_type", name="uq_badge_farmer_type"),)

    def to_dict(self):
        return {
            "badge_type": self.badge_type,
            "label": self.label,
            "earned_at": self.earned_at.isoformat() if self.earned_at else None,
        }
