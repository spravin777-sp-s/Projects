"""Admin OS models (Part L).

AuditLog — append-only record of admin/privileged actions for accountability.
AlertRule — configurable weather/crop-risk thresholds that drive the alert engine.
SystemMetric — periodic system health samples (API latency, error rate, uptime).
"""
from datetime import datetime, timezone

from app.extensions import db


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    actor_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    actor_role = db.Column(db.String(20), nullable=True)
    action = db.Column(db.String(80), nullable=False, index=True)
    resource_type = db.Column(db.String(40), nullable=True)
    resource_id = db.Column(db.Integer, nullable=True)
    detail = db.Column(db.Text, nullable=True)
    ip_address = db.Column(db.String(45), nullable=True)
    created_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    def to_dict(self):
        return {
            "id": self.id,
            "actor_id": self.actor_id,
            "actor_role": self.actor_role,
            "action": self.action,
            "resource_type": self.resource_type,
            "resource_id": self.resource_id,
            "detail": self.detail,
            "ip_address": self.ip_address,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class AlertRule(db.Model):
    """Configurable alert thresholds (Part L.4 — Admin Alert Engine)."""
    __tablename__ = "alert_rules"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    rule_type = db.Column(db.String(40), nullable=False, index=True)  # weather / crop / pest
    metric = db.Column(db.String(60), nullable=False)  # rainfall_mm, temperature_c, etc.
    operator = db.Column(db.String(5), nullable=False, default=">")  # >, <, >=, <=
    threshold = db.Column(db.Float, nullable=False)
    priority = db.Column(db.String(10), nullable=False, default="HIGH")
    enabled = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "rule_type": self.rule_type,
            "metric": self.metric,
            "operator": self.operator,
            "threshold": self.threshold,
            "priority": self.priority,
            "enabled": self.enabled,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class SystemMetric(db.Model):
    """Periodic system health samples (Part L.2 — System Health realtime charts)."""
    __tablename__ = "system_metrics"

    id = db.Column(db.Integer, primary_key=True)
    metric_name = db.Column(db.String(60), nullable=False, index=True)
    metric_value = db.Column(db.Float, nullable=False)
    unit = db.Column(db.String(20), nullable=True)
    sampled_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    def to_dict(self):
        return {
            "id": self.id,
            "metric_name": self.metric_name,
            "metric_value": self.metric_value,
            "unit": self.unit,
            "sampled_at": self.sampled_at.isoformat() if self.sampled_at else None,
        }
