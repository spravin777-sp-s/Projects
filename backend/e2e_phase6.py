"""Phase 6 E2E — Admin & Scale (backend portion).

Verifies the full flow across Phase 6 feature areas:
1. Admin access control: anon blocked → farmer blocked → company blocked →
   admin allowed
2. Admin overview: aggregate counts, no PII leaked
3. Farmer management: list/search/suspend/reactivate/verify, all audit-logged
4. Companies & verification: list companies with verification status
5. AI control: recommendation stats + acceptance rate + model version
6. Alert rules: create/toggle/delete, CRUD audit-logged, validation enforced
7. Audit logs: viewer + filter by action + never exposes passwords
8. Moderation queue: empty + shows hidden posts
9. System health: status + db connected + metric recording
10. Rate-limiting: limiter configured on app, disabled in test config
11. Phase indicator is 6-admin-scale
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app
from app.config import TestingConfig
from app.extensions import db as _db
from app.models.admin import AlertRule, AuditLog, SystemMetric
from app.models.user import Role, User
from app.services import admin_service, community_service


def api(client, method, path, headers=None, json_body=None):
    return client.open(path, method=method, headers=headers, json=json_body)


def register(client, phone, role="farmer", name=None):
    res = client.post("/api/auth/register", json={
        "name": name or phone, "phone": phone, "password": "password123", "role": role,
    })
    assert res.status_code in (200, 201), res.get_json()
    token = res.get_json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, res.get_json()["user"]


def make_admin(app, phone="9000000099"):
    admin = User(name="Admin User", phone=phone, role=Role.ADMIN)
    admin.set_password("password123")
    _db.session.add(admin)
    _db.session.commit()
    return admin.id


def admin_login(client, app, phone="9000000099"):
    make_admin(app, phone)
    res = client.post("/api/auth/login", json={"phone": phone, "password": "password123"})
    assert res.status_code == 200, res.get_json()
    token = res.get_json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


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
        check("Phase is 6-admin-scale",
              res.get_json().get("phase") == "6-admin-scale")

        # ==================================================================
        print("\n--- 1. Admin access control ---")
        res = api(client, "GET", "/api/admin/")
        check("Anonymous blocked from admin (401)", res.status_code == 401)

        fh, farmer = register(client, "9111111111")
        res = api(client, "GET", "/api/admin/", headers=fh)
        check("Farmer blocked from admin (403)", res.status_code == 403)

        ch, company = register(client, "9111111112", role="company")
        res = api(client, "GET", "/api/admin/", headers=ch)
        check("Company blocked from admin (403)", res.status_code == 403)

        ah = admin_login(client, app)
        res = api(client, "GET", "/api/admin/", headers=ah)
        check("Admin allowed into overview (200)", res.status_code == 200)

        # ==================================================================
        print("\n--- 2. Admin overview (aggregates, no PII) ---")
        data = res.get_json()
        check("Overview has total_farmers", "total_farmers" in data["users"])
        check("Overview counts >= 1 farmer", data["users"]["total_farmers"] >= 1)
        check("Overview has companies count", "companies" in data["users"])
        check("Overview has AI block", "ai" in data)
        check("Overview has schemes block", "schemes" in data)
        check("Overview has verification block", "verification" in data)
        # No PII leak
        json_str = str(data)
        check("Overview never leaks farmer phone", "9111111111" not in json_str)
        check("Overview never leaks farmer name", farmer["name"] not in json_str)

        # ==================================================================
        print("\n--- 3. Farmer management (all audited) ---")
        # Register a few farmers
        for i in range(5):
            register(client, f"9222222{i:02d}", name=f"Farmer{i}")
        res = api(client, "GET", "/api/admin/farmers", headers=ah)
        check("List farmers 200", res.status_code == 200)
        check("Total farmers >= 6", res.get_json()["total"] >= 6)
        check("Paginated (<=20 per page)", len(res.get_json()["farmers"]) <= 20)
        check("No password_hash in farmer records",
              "password_hash" not in res.get_json()["farmers"][0])

        # Search
        res = api(client, "GET", "/api/admin/farmers?search=Farmer3", headers=ah)
        check("Search finds Farmer3", res.get_json()["total"] >= 1)

        # Suspend + reactivate
        target = res.get_json()["farmers"][0]
        tid = target["id"]
        res = api(client, "POST", f"/api/admin/farmers/{tid}/suspend", headers=ah)
        check("Suspend returns 200", res.status_code == 200)
        check("Suspend sets is_active=False", res.get_json()["farmer"]["is_active"] is False)

        res = api(client, "POST", f"/api/admin/farmers/{tid}/reactivate", headers=ah)
        check("Reactivate returns 200", res.status_code == 200)
        check("Reactivate sets is_active=True", res.get_json()["farmer"]["is_active"] is True)

        # Verify
        res = api(client, "POST", f"/api/admin/farmers/{tid}/verify", headers=ah)
        check("Verify returns 200", res.status_code == 200)

        # Audit logs recorded
        check("Suspend audit logged", AuditLog.query.filter_by(action="suspend").count() >= 1)
        check("Reactivate audit logged", AuditLog.query.filter_by(action="reactivate").count() >= 1)
        check("Verify audit logged", AuditLog.query.filter_by(action="verify_farmer").count() >= 1)

        # ==================================================================
        print("\n--- 4. Companies & verification ---")
        res = api(client, "GET", "/api/admin/companies", headers=ah)
        check("List companies 200", res.status_code == 200)
        check("Companies list non-empty", len(res.get_json()["companies"]) >= 1)
        check("Company has verification_status",
              "verification_status" in res.get_json()["companies"][0])

        # ==================================================================
        print("\n--- 5. AI control ---")
        res = api(client, "GET", "/api/admin/ai", headers=ah)
        check("AI control 200", res.status_code == 200)
        ai = res.get_json()
        check("AI has total_recommendations", "total_recommendations" in ai)
        check("AI has acceptance_rate", "acceptance_rate" in ai)
        check("AI has model_version", "model_version" in ai)
        check("AI has outcomes_logged", "outcomes_logged" in ai)

        # ==================================================================
        print("\n--- 6. Alert rules (CRUD, audited, validated) ---")
        res = api(client, "GET", "/api/admin/alerts/rules", headers=ah)
        check("List rules 200", res.status_code == 200)
        check("Rules starts empty", res.get_json()["rules"] == [])

        # Missing field → 400
        res = api(client, "POST", "/api/admin/alerts/rules", headers=ah,
                  json_body={"name": "Incomplete"})
        check("Create rule missing field → 400", res.status_code == 400)

        # Valid create
        res = api(client, "POST", "/api/admin/alerts/rules", headers=ah,
                  json_body={
            "name": "Heavy rain", "rule_type": "weather", "metric": "rainfall_mm",
            "operator": ">", "threshold": 50.0, "priority": "CRITICAL",
        })
        check("Create rule 201", res.status_code == 201)
        rule = res.get_json()["rule"]
        check("Rule threshold stored", rule["threshold"] == 50.0)
        check("Rule enabled by default", rule["enabled"] is True)
        check("Create rule audited",
              AuditLog.query.filter_by(action="create_alert_rule").count() >= 1)

        rid = rule["id"]
        # Toggle
        res = api(client, "PATCH", f"/api/admin/alerts/rules/{rid}", headers=ah,
                  json_body={"enabled": False})
        check("Toggle rule 200", res.status_code == 200)
        check("Rule now disabled", res.get_json()["rule"]["enabled"] is False)

        # 404 on nonexistent
        res = api(client, "DELETE", "/api/admin/alerts/rules/99999", headers=ah)
        check("Delete nonexistent rule → 404", res.status_code == 404)

        # Delete the real one
        res = api(client, "DELETE", f"/api/admin/alerts/rules/{rid}", headers=ah)
        check("Delete rule 200", res.status_code == 200)
        check("Delete rule audited",
              AuditLog.query.filter_by(action="delete_alert_rule").count() >= 1)
        check("Rule removed from DB", _db.session.get(AlertRule, rid) is None)

        # ==================================================================
        print("\n--- 7. Audit logs (viewer + filter + no secrets) ---")
        res = api(client, "GET", "/api/admin/audit-logs", headers=ah)
        check("Audit logs 200", res.status_code == 200)
        check("Audit logs non-empty", res.get_json()["total"] >= 5)  # many actions above
        check("Audit log has actor_role",
              "actor_role" in res.get_json()["logs"][0])

        # Filter by action
        res = api(client, "GET", "/api/admin/audit-logs?action=suspend", headers=ah)
        check("Audit filter by action works",
              all(l["action"] == "suspend" for l in res.get_json()["logs"]))

        # No password leak
        res = api(client, "GET", "/api/admin/audit-logs", headers=ah)
        check("Audit logs never expose passwords",
              "password" not in str(res.get_json()).lower())

        # ==================================================================
        print("\n--- 8. Moderation queue ---")
        res = api(client, "GET", "/api/admin/moderation", headers=ah)
        check("Moderation 200", res.status_code == 200)
        check("Moderation queue starts empty", res.get_json()["count"] == 0)

        # Create + hide a post
        post = community_service.create_post(
            author_uid=farmer["id"],
            payload={"title": "Spam", "body": "buy now",
                     "post_type": "discussion", "crop": "tomato"})
        community_service.moderate_post(post.id, admin_uid=1, action="hide")
        res = api(client, "GET", "/api/admin/moderation", headers=ah)
        check("Hidden post appears in queue", res.get_json()["count"] >= 1)

        # ==================================================================
        print("\n--- 9. System health ---")
        res = api(client, "GET", "/api/admin/system-health", headers=ah)
        check("System health 200", res.status_code == 200)
        check("Status ok", res.get_json()["status"] == "ok")
        check("DB connected", res.get_json()["db_connected"] is True)

        # Record a metric
        m = admin_service.record_system_metric("api_latency_ms", 38.2, "ms")
        check("Metric recorded", m["metric_value"] == 38.2)
        check("Metric in DB", SystemMetric.query.count() >= 1)

        # ==================================================================
        print("\n--- 10. Rate-limiting ---")
        check("Limiter attached to app", hasattr(app, "limiter"))
        # Disabled in test config → rapid calls don't 429
        ok = True
        for _ in range(30):
            r = client.post("/api/auth/login", json={"phone": "x", "password": "x"})
            if r.status_code == 429:
                ok = False
                break
        check("Rate-limit disabled in test (no 429 spam)", ok)

        # ==================================================================
        print(f"\n{'='*60}")
        print(f"Phase 6 E2E: {passed}/{total} checks passed")
        print(f"{'='*60}")
        if passed != total:
            print("FAILURES DETECTED")
            sys.exit(1)
        print("ALL PHASE 6 E2E CHECKS PASSED ✅")

        _db.session.remove()
        _db.drop_all()


if __name__ == "__main__":
    main()
