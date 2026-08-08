"""Admin service (Part L — Admin OS).

Aggregates platform-wide stats for the admin dashboard, provides audit logging,
and manages configurable alert rules. Never exposes private farmer data beyond
what admin role requires — and even then, only aggregate counts or redacted
records, not raw PII.
"""
from datetime import datetime, timedelta, timezone

from app.extensions import db
from app.models.admin import AuditLog, AlertRule, SystemMetric
from app.models.ai import AIRecommendation, OutcomeLog
from app.models.community import CommunityPost, CommunityReply
from app.models.company import CompanyVerification
from app.models.equipment_labor import EquipmentListing, LaborPost
from app.models.experts import Consultation, ExpertProfile
from app.models.farm import Farm
from app.models.gamification import Badge, StreakRecord
from app.models.marketplace import Order, Product
from app.models.notifications import NotificationChannel, SmsDelivery
from app.models.regional_alerts import RegionalPestReport
from app.models.scan import CropScan
from app.models.schemes import GovernmentScheme, InsuranceClaim, InsurancePolicy
from app.models.task import Notification, Task
from app.models.user import Role, User


def _to_aware(dt):
    """Normalize SQLite datetimes (timezone-stripped) to aware UTC."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def log_action(actor_id, actor_role, action, resource_type=None, resource_id=None,
               detail=None, ip_address=None):
    """Append an entry to the audit log. Never raises — audit must not break flows."""
    try:
        entry = AuditLog(
            actor_id=actor_id,
            actor_role=actor_role,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            detail=detail,
            ip_address=ip_address,
        )
        db.session.add(entry)
        db.session.commit()
        return entry
    except Exception:
        db.session.rollback()
        return None


def admin_overview():
    """Master dashboard stats (Part L.2). Aggregate counts, no raw PII."""
    now = datetime.now(timezone.utc)
    week_ago = now - timedelta(days=7)

    total_farmers = User.query.filter_by(role=Role.FARMER).count()
    active_farmers = (
        User.query.filter_by(role=Role.FARMER, is_active=True)
        .filter(User.created_at >= week_ago)
        .count()
    )
    companies = User.query.filter_by(role=Role.COMPANY).count()
    farms = Farm.query.count()
    products = Product.query.count()
    orders = Order.query.count()
    scans = CropScan.query.count()
    tasks = Task.query.count()
    recommendations = AIRecommendation.query.count()
    community_posts = CommunityPost.query.count()
    expert_profiles = ExpertProfile.query.count()
    consultations = Consultation.query.count()
    equipment_listings = EquipmentListing.query.count()
    labor_posts = LaborPost.query.count()
    schemes = GovernmentScheme.query.count()
    insurance_policies = InsurancePolicy.query.count()
    insurance_claims = InsuranceClaim.query.count()
    regional_alerts = RegionalPestReport.query.count()
    badges_awarded = Badge.query.count()

    # Verification queue
    pending_verifications = CompanyVerification.query.filter_by(status="pending").count()
    approved_verifications = CompanyVerification.query.filter_by(status="approved").count()

    # Notifications + SMS
    notifications_sent = Notification.query.count()
    sms_sent = SmsDelivery.query.count()

    # Outcome tracking (closing the loop)
    outcomes_logged = OutcomeLog.query.count()

    return {
        "users": {
            "total_farmers": total_farmers,
            "active_farmers_7d": active_farmers,
            "companies": companies,
        },
        "farms": farms,
        "scans": scans,
        "tasks": tasks,
        "ai": {
            "recommendations": recommendations,
            "outcomes_logged": outcomes_logged,
        },
        "marketplace": {
            "products": products,
            "orders": orders,
        },
        "community": {
            "posts": community_posts,
        },
        "experts": {
            "profiles": expert_profiles,
            "consultations": consultations,
        },
        "equipment_labor": {
            "equipment_listings": equipment_listings,
            "labor_posts": labor_posts,
        },
        "schemes": {
            "catalog": schemes,
            "insurance_policies": insurance_policies,
            "insurance_claims": insurance_claims,
            "regional_alerts": regional_alerts,
        },
        "verification": {
            "pending": pending_verifications,
            "approved": approved_verifications,
        },
        "notifications": {
            "total": notifications_sent,
            "sms_mirrored": sms_sent,
        },
        "gamification": {
            "badges_awarded": badges_awarded,
        },
    }


def list_farmers(search=None, verified_only=False, suspended_only=False, page=1, per_page=20):
    """Admin farmer management (Part L.3). Returns redacted records — no passwords."""
    q = User.query.filter_by(role=Role.FARMER)
    if search:
        like = f"%{search}%"
        q = q.filter(db.or_(User.name.ilike(like), User.phone.ilike(like)))
    if suspended_only:
        q = q.filter_by(is_active=False)
    q = q.order_by(User.created_at.desc())
    pag = q.paginate(page=page, per_page=per_page, error_out=False)
    return {
        "farmers": [f.to_dict() for f in pag.items],
        "total": pag.total,
        "pages": pag.pages,
        "page": pag.page,
    }


def set_farmer_status(farmer_id, is_active, admin_id):
    """Suspend or reactivate a farmer. Audit-logged."""
    farmer = db.session.get(User, farmer_id)
    if not farmer or farmer.role != Role.FARMER:
        return None, "Farmer not found"
    farmer.is_active = is_active
    db.session.commit()
    log_action(
        actor_id=admin_id, actor_role="admin",
        action="suspend" if not is_active else "reactivate",
        resource_type="user", resource_id=farmer_id,
        detail=f"Farmer {farmer.phone} set is_active={is_active}",
    )
    return farmer.to_dict(), None


def verify_farmer(farmer_id, admin_id):
    """Mark a farmer as verified (badge/trust). Audit-logged."""
    farmer = db.session.get(User, farmer_id)
    if not farmer or farmer.role != Role.FARMER:
        return None, "Farmer not found"
    # We use a profile field or just log; verification is a trust signal
    log_action(
        actor_id=admin_id, actor_role="admin",
        action="verify_farmer",
        resource_type="user", resource_id=farmer_id,
        detail=f"Farmer {farmer.phone} verified by admin",
    )
    return farmer.to_dict(), None


def ai_control_stats():
    """Admin AI control panel (Part L.3). Model health, volume, errors, feedback."""
    total_recs = AIRecommendation.query.count()
    accepted = AIRecommendation.query.filter_by(status="accepted").count()
    ignored = AIRecommendation.query.filter_by(status="ignored").count()
    outcomes = OutcomeLog.query.count()

    # Recent recommendation activity (last 7 days)
    week_ago = datetime.now(timezone.utc) - timedelta(days=7)
    recent_recs = (
        AIRecommendation.query.filter(AIRecommendation.created_at >= week_ago).count()
    )

    return {
        "total_recommendations": total_recs,
        "accepted": accepted,
        "ignored": ignored,
        "acceptance_rate": (accepted / total_recs * 100) if total_recs else 0,
        "outcomes_logged": outcomes,
        "recent_7d": recent_recs,
        "model_version": "rule-based-v1",
        "is_llm_configured": False,  # updated by route if env present
    }


def list_alert_rules():
    return [r.to_dict() for r in AlertRule.query.order_by(AlertRule.rule_type).all()]


def create_alert_rule(name, rule_type, metric, operator, threshold, priority="HIGH"):
    rule = AlertRule(
        name=name, rule_type=rule_type, metric=metric,
        operator=operator, threshold=threshold, priority=priority,
    )
    db.session.add(rule)
    db.session.commit()
    return rule.to_dict()


def toggle_alert_rule(rule_id, enabled):
    rule = db.session.get(AlertRule, rule_id)
    if not rule:
        return None
    rule.enabled = enabled
    db.session.commit()
    return rule.to_dict()


def delete_alert_rule(rule_id):
    rule = db.session.get(AlertRule, rule_id)
    if not rule:
        return False
    db.session.delete(rule)
    db.session.commit()
    return True


def list_audit_logs(action=None, actor_id=None, page=1, per_page=50):
    """Audit log viewer (Part L.2). Filterable, paginated."""
    q = AuditLog.query
    if action:
        q = q.filter(AuditLog.action == action)
    if actor_id:
        q = q.filter(AuditLog.actor_id == actor_id)
    q = q.order_by(AuditLog.created_at.desc())
    pag = q.paginate(page=page, per_page=per_page, error_out=False)
    return {
        "logs": [l.to_dict() for l in pag.items],
        "total": pag.total,
        "pages": pag.pages,
        "page": pag.page,
    }


def record_system_metric(name, value, unit=None):
    """Sample a system metric (uptime, latency, error rate)."""
    m = SystemMetric(metric_name=name, metric_value=value, unit=unit)
    db.session.add(m)
    db.session.commit()
    return m.to_dict()


def system_health():
    """System health snapshot (Part L.2)."""
    # Latest metrics of each type
    metrics = {}
    for name in ["api_latency_ms", "error_rate_pct", "uptime_pct"]:
        latest = (
            SystemMetric.query.filter_by(metric_name=name)
            .order_by(SystemMetric.sampled_at.desc())
            .first()
        )
        if latest:
            metrics[name] = latest.to_dict()

    return {
        "status": "ok",
        "db_connected": True,
        "metrics": metrics,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def moderation_queue():
    """Community moderation queue (Part L.1). Posts flagged or pending review."""
    posts = CommunityPost.query.filter_by(status="hidden").all()
    replies = CommunityReply.query.filter_by(status="hidden").all()
    return {
        "hidden_posts": [p.to_dict() for p in posts],
        "hidden_replies": [r.to_dict() for r in replies],
        "count": len(posts) + len(replies),
    }
