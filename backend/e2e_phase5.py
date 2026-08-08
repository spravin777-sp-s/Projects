"""Phase 5 E2E — Cinematic & Polish (backend portion).

Verifies the full flow across the Phase 5 feature areas:
1. Gamification: farmer scans → streak increments → first_scan badge →
   second scan same day (no double streak) → complete task → task streak →
   7-day streak simulation → streak_7 badge → stats endpoint → idempotent badges
2. SMS/CRITICAL channel: CRITICAL notification mirrored to SMS → HIGH mirrored →
   LOW/INFO not mirrored → phone masked in API → message truncated to 160 →
   sms-channels list route
3. Offline-first hooks: scan upload includes gamification data (never blocks) →
   task completion includes gamification data
4. Auth /me endpoint now includes farmer profile (location for globe)
5. Phase indicator updated to 5-cinematic-polish

Gamification is never punitive — it never blocks core functionality.
"""
import sys
import os
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app
from app.config import TestingConfig
from app.extensions import db as _db
from app.models.gamification import Badge, StreakRecord
from app.models.notifications import NotificationChannel, SmsDelivery
from app.models.user import Role, User
from app.services import gamification_service, notification_service


def api(client, method, path, headers=None, json_body=None):
    return client.open(path, method=method, headers=headers, json=json_body)


def register(client, phone, role="farmer", name=None):
    res = client.post("/api/auth/register", json={
        "name": name or phone, "phone": phone, "password": "password123", "role": role,
    })
    assert res.status_code in (200, 201), res.get_json()
    token = res.get_json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, res.get_json()["user"]


def complete_onboarding(client, headers, crop="tomato", location="Pune, Maharashtra"):
    res = api(client, "POST", "/api/onboarding/farmer/complete", headers,
              {"crop": crop, "location_label": location})
    assert res.status_code == 200, res.get_json()


def make_scan(client, headers):
    """Upload a minimal scan via the API (1x1 PNG)."""
    import base64
    png = base64.b64encode(
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xff"
        b"\xff?\x00\x05\xfe\x02\xfe\xa5\xcd\xa6\xa6\x00\x00\x00\x00IEND\xaeB`\x82"
    ).decode()
    res = client.post("/api/scan", headers=headers,
                       json={"image_base64": png, "crop_name": "tomato"})
    assert res.status_code == 201, res.get_json()
    return res.get_json()["scan"]


def create_task(client, headers, title="Irrigate field"):
    res = client.post("/api/tasks", headers=headers,
                      json={"title": title, "task_type": "irrigation"})
    assert res.status_code == 201, res.get_json()
    return res.get_json()["task"]


def main():
    app = create_app(TestingConfig())
    passed = 0
    total = 0

    def check(label, condition):
        nonlocal passed, total
        total += 1
        if condition:
            passed += 1
            print(f"  ✓ {label}")
        else:
            print(f"  ✗ {label}")

    with app.app_context():
        _db.create_all()
        client = app.test_client()

        # ==================================================================
        print("\n--- 0. Phase indicator ---")
        res = client.get("/")
        check("Phase is 5-cinematic-polish",
              res.get_json().get("phase") == "5-cinematic-polish")

        # ==================================================================
        print("\n--- 1. Gamification: scan streaks + badges ---")
        headers, user = register(client, "9555555001", name="Rajesh")
        complete_onboarding(client, headers)
        uid = user["id"]

        # /me now includes farmer profile (for Weather Globe location)
        res = api(client, "GET", "/api/auth/me", headers)
        check("/me includes farmer profile",
              "profile" in res.get_json()["user"])
        check("/me profile has location_label",
              res.get_json()["user"]["profile"].get("location_label") == "Pune, Maharashtra")

        # First scan → first_scan badge + streak=1
        scan1 = make_scan(client, headers)
        check("First scan has gamification data",
              "gamification" in scan1)
        check("First scan streak=1",
              scan1["gamification"]["streak"]["current_count"] == 1)
        check("first_scan badge awarded",
              "first_scan" in scan1["gamification"]["new_badges"])

        # Second scan same day → streak stays 1, no duplicate badge
        scan2 = make_scan(client, headers)
        check("Same-day scan streak still 1",
              scan2["gamification"]["streak"]["current_count"] == 1)
        check("No new badges on second scan",
              len(scan2["gamification"]["new_badges"]) == 0)

        # Idempotent: still only 1 first_scan badge
        with app.app_context():
            count = Badge.query.filter_by(farmer_id=uid, badge_type="first_scan").count()
        check("first_scan badge not duplicated", count == 1)

        # Task completion → task streak
        task = create_task(client, headers)
        res = api(client, "POST", f"/api/tasks/{task['id']}/complete", headers)
        check("Task completion has gamification",
              "gamification" in res.get_json())
        check("Task streak=1",
              res.get_json()["gamification"]["streak"]["current_count"] == 1)
        check("Task streak type correct",
              res.get_json()["gamification"]["streak"]["streak_type"] == "task_completion")

        # Stats endpoint
        res = api(client, "GET", "/api/gamification/stats", headers)
        check("Stats endpoint returns 200", res.status_code == 200)
        stats = res.get_json()
        check("Stats has scan streak=1",
              stats["streaks"]["scan_upload"]["current_count"] == 1)
        check("Stats has task streak=1",
              stats["streaks"]["task_completion"]["current_count"] == 1)
        check("Stats has first_scan badge",
              any(b["badge_type"] == "first_scan" for b in stats["badges"]))

        # ==================================================================
        print("\n--- 2. Gamification: 7-day streak simulation ---")
        uid2_user = register(client, "9555555002", name="Streak Farmer")
        headers2, user2 = uid2_user
        complete_onboarding(client, headers2)
        uid2 = user2["id"]

        with app.app_context():
            from datetime import datetime, timezone
            for i in range(7):
                d = date.today() - timedelta(days=6 - i)
                gamification_service.record_scan_activity(
                    uid2, scan_date=datetime(d.year, d.month, d.day, 10, tzinfo=timezone.utc))
            _db.session.commit()
            streak = StreakRecord.query.filter_by(
                farmer_id=uid2, streak_type="scan_upload").first()
            check("7-day streak count=7", streak.current_count == 7)
            check("Longest streak >= 7", streak.longest_count >= 7)
            check("streak_7_scan badge awarded",
                  Badge.query.filter_by(farmer_id=uid2, badge_type="streak_7_scan").count() == 1)

            # Streak breaks when a day is missed
            uid3_user = register(client, "9555555003", name="Break Farmer")
            headers3, user3 = uid3_user
            complete_onboarding(client, headers3)
            uid3 = user3["id"]
            d1 = date.today() - timedelta(days=2)
            d3 = date.today()
            gamification_service.record_scan_activity(
                uid3, scan_date=datetime(d1.year, d1.month, d1.day, 10, tzinfo=timezone.utc))
            gamification_service.record_scan_activity(
                uid3, scan_date=datetime(d3.year, d3.month, d3.day, 10, tzinfo=timezone.utc))
            _db.session.commit()
            streak3 = StreakRecord.query.filter_by(
                farmer_id=uid3, streak_type="scan_upload").first()
            check("Streak resets to 1 when day missed", streak3.current_count == 1)

        # ==================================================================
        print("\n--- 3. Gamification: ten_tasks badge ---")
        headers4, user4 = register(client, "9555555004", name="Task Master")
        complete_onboarding(client, headers4)
        for i in range(10):
            t = create_task(client, headers4, title=f"Task {i}")
            api(client, "POST", f"/api/tasks/{t['id']}/complete", headers4)
        with app.app_context():
            check("ten_tasks badge awarded",
                  Badge.query.filter_by(farmer_id=user4["id"], badge_type="ten_tasks").count() == 1)

        # ==================================================================
        print("\n--- 4. SMS / CRITICAL alert channel ---")
        headers5, user5 = register(client, "9555555005", name="SMS Farmer")
        complete_onboarding(client, headers5)
        uid5 = user5["id"]

        with app.app_context():
            farmer = _db.session.get(User, uid5)

            # CRITICAL → mirrored to SMS
            _, sms_crit = notification_service.create_notification(
                owner_id=uid5, title="Severe Weather Alert",
                body="Heavy rain 50mm tomorrow", category="weather",
                priority="CRITICAL", farmer=farmer)
            check("CRITICAL mirrored to SMS", sms_crit is not None)
            check("SMS channel type=sms", sms_crit.channel_type == "sms")
            check("SMS priority=CRITICAL", sms_crit.priority == "CRITICAL")
            check("SMS status=sent (console provider)", sms_crit.status == "sent")
            check("SMS delivery log created",
                  SmsDelivery.query.filter_by(channel_id=sms_crit.id).count() == 1)

            # HIGH → also mirrored
            _, sms_high = notification_service.create_notification(
                owner_id=uid5, title="Pest outbreak nearby",
                category="regional_alert", priority="HIGH", farmer=farmer)
            check("HIGH mirrored to SMS", sms_high is not None)

            # LOW → NOT mirrored
            _, sms_low = notification_service.create_notification(
                owner_id=uid5, title="Market price update",
                category="market", priority="LOW", farmer=farmer)
            check("LOW not mirrored to SMS", sms_low is None)

            # INFO → NOT mirrored
            _, sms_info = notification_service.create_notification(
                owner_id=uid5, title="Welcome",
                category="account", priority="INFO", farmer=farmer)
            check("INFO not mirrored to SMS", sms_info is None)

            # Phone masking
            check("No NotificationChannel for LOW/INFO",
                  NotificationChannel.query.filter_by(farmer_id=uid5).count() == 2)  # CRITICAL + HIGH only

        # sms-channels list route (phone masked)
        res = api(client, "GET", "/api/notifications/sms-channels", headers5)
        check("sms-channels route returns 200", res.status_code == 200)
        channels = res.get_json()["channels"]
        check("sms-channels returns 2 (CRITICAL+HIGH)", len(channels) == 2)
        masked = channels[0]["phone_masked"]
        check("Phone masked (last 4 only)", masked.endswith(user5["phone"][-4:]))
        check("Full phone not exposed", user5["phone"][:-4] not in masked)

        # ==================================================================
        print("\n--- 5. SMS message truncation ---")
        headers6, user6 = register(client, "9555555006", name="Long Msg Farmer")
        complete_onboarding(client, headers6)
        with app.app_context():
            farmer = _db.session.get(User, user6["id"])
            _, sms_long = notification_service.create_notification(
                owner_id=user6["id"], title="Severe Weather Alert",
                body="A" * 300, priority="CRITICAL", farmer=farmer)
            check("SMS message truncated to <=160", len(sms_long.message) <= 160)

        # ==================================================================
        print("\n--- 6. Gamification never blocks core functionality ---")
        # Scan works even if gamification has been triggered many times
        scan_final = make_scan(client, headers)
        check("Scan still works (health_score present)", scan_final.get("health_score") is not None)
        check("Gamification attached but not blocking", "gamification" in scan_final)

    print(f"\n{'='*50}")
    print(f"Phase 5 E2E: {passed}/{total} checks passed")
    print(f"{'='*50}\n")
    if passed != total:
        sys.exit(1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
