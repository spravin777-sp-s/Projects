"""Phase 5 — Cinematic & Polish (backend portion).

Spec Part O.5 (Gamification) + Part N.6/H.5 (Offline-first SMS channel).
Covers:
- Gamification: scan-upload streak increments, task-completion streak, badge
  awards (first_scan, streak_7, streak_30, ten_tasks, fifty_scans), never
  punitive, stats endpoint, idempotent badge awarding (Part O.5)
- SMS/CRITICAL alert channel: CRITICAL/HIGH notifications mirrored to SMS,
  LOW/INFO stay app-only, phone masking, delivery log, console provider
  (Part H.5 + N.6)
- Phase indicator updated to 5-cinematic-polish
"""
import base64

from app.extensions import db as _db
from app.models.gamification import Badge, StreakRecord
from app.models.notifications import NotificationChannel, SmsDelivery
from app.models.task import Task
from app.models.user import Role, User
from app.services import (
    gamification_service,
    notification_service,
    sms_notification_service,
)
from tests.conftest import auth_headers


# ---------- helpers ----------

def register_farmer(client, phone="9555555201", crop="tomato"):
    headers, user = auth_headers(client, phone=phone, role="farmer")
    client.post("/api/onboarding/farmer/complete", headers=headers,
                json={"crop": crop, "location_label": "Pune, Maharashtra"})
    return headers, user


def _make_scan(client, headers):
    """Upload a minimal scan via the API (1x1 PNG)."""
    png = base64.b64encode(
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xff"
        b"\xff?\x00\x05\xfe\x02\xfe\xa5\xcd\xa6\xa6\x00\x00\x00\x00IEND\xaeB`\x82"
    ).decode()
    res = client.post("/api/scan", headers=headers, json={"image_base64": png, "crop_name": "tomato"})
    assert res.status_code == 201, res.get_json()
    return res.get_json()["scan"]


def _create_task(client, headers, title="Irrigate field"):
    res = client.post("/api/tasks", headers=headers, json={"title": title, "task_type": "irrigation"})
    assert res.status_code == 201, res.get_json()
    return res.get_json()["task"]


# ==========================================================================
# Gamification (Part O.5)
# ==========================================================================

class TestGamification:
    def test_phase_indicator_is_5(self, client):
        res = client.get("/")
        assert res.get_json()["phase"] == "5-cinematic-polish"

    def test_first_scan_awards_first_scan_badge(self, client, app):
        headers, user = register_farmer(client)
        scan = _make_scan(client, headers)
        assert "gamification" in scan
        assert "first_scan" in scan["gamification"]["new_badges"]
        # Streak should be 1
        assert scan["gamification"]["streak"]["current_count"] == 1

    def test_stats_endpoint_returns_streaks_and_badges(self, client, app):
        headers, user = register_farmer(client)
        _make_scan(client, headers)
        res = client.get("/api/gamification/stats", headers=headers)
        assert res.status_code == 200
        data = res.get_json()
        assert "streaks" in data
        assert data["streaks"]["scan_upload"]["current_count"] == 1
        assert data["streaks"]["task_completion"]["current_count"] == 0
        assert any(b["badge_type"] == "first_scan" for b in data["badges"])

    def test_multiple_scans_same_day_dont_double_streak(self, client, app):
        headers, user = register_farmer(client)
        s1 = _make_scan(client, headers)
        s2 = _make_scan(client, headers)
        # Same day → streak stays at 1
        assert s2["gamification"]["streak"]["current_count"] == 1
        # But no new badges on second scan (first_scan already awarded)
        assert len(s2["gamification"]["new_badges"]) == 0

    def test_task_completion_updates_task_streak(self, client, app):
        headers, user = register_farmer(client)
        task = _create_task(client, headers)
        res = client.post(f"/api/tasks/{task['id']}/complete", headers=headers)
        assert res.status_code == 200
        data = res.get_json()
        assert "gamification" in data
        assert data["gamification"]["streak"]["current_count"] == 1
        assert data["gamification"]["streak"]["streak_type"] == "task_completion"

    def test_badge_awarding_is_idempotent(self, client, app):
        headers, user = register_farmer(client)
        uid = user["id"]
        # First scan awards first_scan
        _make_scan(client, headers)
        with app.app_context():
            assert Badge.query.filter_by(farmer_id=uid, badge_type="first_scan").count() == 1
        # Second scan doesn't duplicate
        _make_scan(client, headers)
        with app.app_context():
            assert Badge.query.filter_by(farmer_id=uid, badge_type="first_scan").count() == 1

    def test_streak_longest_tracks_best(self, client, app):
        headers, user = register_farmer(client)
        uid = user["id"]
        # Simulate 7 consecutive days of scans
        from datetime import date, timedelta
        with app.app_context():
            for i in range(7):
                d = date.today() - timedelta(days=6 - i)
                gamification_service.record_scan_activity(uid, scan_date=_fake_dt(d))
            _db.session.commit()
            streak = StreakRecord.query.filter_by(farmer_id=uid, streak_type="scan_upload").first()
            assert streak.current_count == 7
            assert streak.longest_count >= 7
            # 7-day streak badge should be awarded
            assert Badge.query.filter_by(farmer_id=uid, badge_type="streak_7_scan").count() == 1

    def test_streak_breaks_when_day_missed(self, client, app):
        headers, user = register_farmer(client)
        uid = user["id"]
        from datetime import date, timedelta
        with app.app_context():
            # Day 1 and day 3 (skip day 2)
            d1 = date.today() - timedelta(days=2)
            d3 = date.today()
            gamification_service.record_scan_activity(uid, scan_date=_fake_dt(d1))
            gamification_service.record_scan_activity(uid, scan_date=_fake_dt(d3))
            _db.session.commit()
            streak = StreakRecord.query.filter_by(farmer_id=uid, streak_type="scan_upload").first()
            # Streak should reset to 1 (missed a day)
            assert streak.current_count == 1

    def test_ten_tasks_badge(self, client, app):
        headers, user = register_farmer(client)
        uid = user["id"]
        # Complete 10 tasks
        for i in range(10):
            task = _create_task(client, headers, title=f"Task {i}")
            client.post(f"/api/tasks/{task['id']}/complete", headers=headers)
        with app.app_context():
            assert Badge.query.filter_by(farmer_id=uid, badge_type="ten_tasks").count() == 1

    def test_gamification_never_blocks_scan(self, client, app):
        """Gamification is never a gate — scan works even if gamification has an issue."""
        headers, user = register_farmer(client)
        scan = _make_scan(client, headers)
        assert scan["health_score"] is not None  # scan analysis worked
        assert "gamification" in scan  # gamification attached but not blocking


def _fake_dt(d):
    """Convert a date to a datetime for scan_date param."""
    from datetime import datetime, timezone
    return datetime(d.year, d.month, d.day, 10, 0, tzinfo=timezone.utc)


# ==========================================================================
# SMS / CRITICAL Alert Channel (Part H.5 + N.6)
# ==========================================================================

class TestSmsChannel:
    def test_critical_notification_mirrored_to_sms(self, client, app):
        headers, user = register_farmer(client)
        uid = user["id"]
        with app.app_context():
            farmer = _db.session.get(User, uid)
            notif, sms = notification_service.create_notification(
                owner_id=uid,
                title="Severe Weather Alert",
                body="Heavy rain expected — 50mm tomorrow",
                category="weather",
                priority="CRITICAL",
                farmer=farmer,
            )
            assert sms is not None
            assert sms.channel_type == "sms"
            assert sms.priority == "CRITICAL"
            assert sms.status == "sent"  # console provider succeeds
            # Delivery log created
            assert SmsDelivery.query.filter_by(channel_id=sms.id).count() == 1

    def test_low_priority_not_mirrored(self, client, app):
        headers, user = register_farmer(client)
        uid = user["id"]
        with app.app_context():
            farmer = _db.session.get(User, uid)
            notif, sms = notification_service.create_notification(
                owner_id=uid,
                title="Market price update",
                category="market",
                priority="LOW",
                farmer=farmer,
            )
            assert sms is None  # LOW stays app-only
            assert NotificationChannel.query.filter_by(farmer_id=uid).count() == 0

    def test_high_priority_also_mirrored(self, client, app):
        headers, user = register_farmer(client)
        uid = user["id"]
        with app.app_context():
            farmer = _db.session.get(User, uid)
            _, sms = notification_service.create_notification(
                owner_id=uid,
                title="Pest outbreak nearby",
                category="regional_alert",
                priority="HIGH",
                farmer=farmer,
            )
            assert sms is not None
            assert sms.priority == "HIGH"

    def test_info_priority_not_mirrored(self, client, app):
        headers, user = register_farmer(client)
        uid = user["id"]
        with app.app_context():
            farmer = _db.session.get(User, uid)
            _, sms = notification_service.create_notification(
                owner_id=uid,
                title="Welcome to CropTech",
                category="account",
                priority="INFO",
                farmer=farmer,
            )
            assert sms is None

    def test_phone_is_masked_in_api(self, client, app):
        headers, user = register_farmer(client, phone="9876543210")
        uid = user["id"]
        with app.app_context():
            farmer = _db.session.get(User, uid)
            notification_service.create_notification(
                owner_id=uid,
                title="Flood warning",
                priority="CRITICAL",
                farmer=farmer,
            )
        # Check via the API endpoint
        res = client.get("/api/notifications/sms-channels", headers=headers)
        assert res.status_code == 200
        channels = res.get_json()["channels"]
        assert len(channels) == 1
        # Phone must be masked — last 4 only
        masked = channels[0]["phone_masked"]
        assert masked is not None
        assert masked.endswith("3210")
        assert "987654" not in masked  # full number not exposed

    def test_sms_message_truncated_to_160(self, client, app):
        headers, user = register_farmer(client)
        uid = user["id"]
        with app.app_context():
            farmer = _db.session.get(User, uid)
            long_body = "A" * 300
            _, sms = notification_service.create_notification(
                owner_id=uid,
                title="Severe Weather Alert",
                body=long_body,
                priority="CRITICAL",
                farmer=farmer,
            )
            assert len(sms.message) <= 160

    def test_sms_channels_list_route(self, client, app):
        headers, user = register_farmer(client)
        uid = user["id"]
        with app.app_context():
            farmer = _db.session.get(User, uid)
            # Create two CRITICAL notifications
            notification_service.create_notification(
                owner_id=uid, title="Alert 1", priority="CRITICAL", farmer=farmer)
            notification_service.create_notification(
                owner_id=uid, title="Alert 2", priority="HIGH", farmer=farmer)
        res = client.get("/api/notifications/sms-channels", headers=headers)
        assert res.status_code == 200
        channels = res.get_json()["channels"]
        assert len(channels) == 2
        assert all(c["status"] == "sent" for c in channels)
