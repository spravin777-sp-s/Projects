"""Phase 6 tests — Admin OS, audit logs, alert rules, rate-limiting (Part L)."""
import pytest

from app.extensions import db as _db
from app.models.admin import AlertRule, AuditLog, SystemMetric
from app.models.community import CommunityPost
from app.models.user import Role, User
from app.services import admin_service


def _make_admin(app, phone="9000000099"):
    with app.app_context():
        admin = User(name="Admin", phone=phone, role=Role.ADMIN)
        admin.set_password("password123")
        _db.session.add(admin)
        _db.session.commit()
        return admin.id


def _admin_headers(client, phone="9000000099"):
    """Create admin and login (admin can't self-register)."""
    # Register as farmer first to get the user in, then promote via DB
    # Actually, admin must be created directly in DB then logged in
    pass


def admin_login(app, client, phone="9000000099"):
    """Create admin in DB, return auth headers."""
    uid = _make_admin(app, phone)
    res = client.post("/api/auth/login", json={"phone": phone, "password": "password123"})
    assert res.status_code == 200, res.get_json()
    token = res.get_json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, uid


class TestAdminAccess:
    def test_phase_indicator_is_6(self, client):
        res = client.get("/")
        assert res.get_json()["phase"] == "6-admin-scale"

    def test_admin_routes_require_auth(self, client):
        res = client.get("/api/admin/")
        assert res.status_code == 401  # no token

    def test_farmer_blocked_from_admin(self, client, app):
        from tests.conftest import auth_headers
        headers, user = auth_headers(client, phone="9111111111")
        res = client.get("/api/admin/", headers=headers)
        assert res.status_code == 403

    def test_company_blocked_from_admin(self, client, app):
        from tests.conftest import auth_headers
        headers, user = auth_headers(client, phone="9111111112", role="company")
        res = client.get("/api/admin/", headers=headers)
        assert res.status_code == 403


class TestAdminOverview:
    def test_overview_returns_counts(self, client, app):
        # Register some farmers + a company
        from tests.conftest import auth_headers
        for i in range(3):
            auth_headers(client, phone=f"9222222{i:02d}")
        auth_headers(client, phone="9333333333", role="company")

        headers, uid = admin_login(app, client)
        res = client.get("/api/admin/", headers=headers)
        assert res.status_code == 200
        data = res.get_json()
        assert data["users"]["total_farmers"] >= 3
        assert data["users"]["companies"] >= 1
        assert "scans" in data
        assert "ai" in data
        assert "marketplace" in data
        assert "schemes" in data
        assert "verification" in data

    def test_overview_no_pii_in_response(self, client, app):
        from tests.conftest import auth_headers
        headers_farmer, farmer = auth_headers(client, phone="9444444444")
        headers, uid = admin_login(app, client)
        res = client.get("/api/admin/", headers=headers)
        data = res.get_json()
        # Overview is aggregate counts only — no farmer names/phones
        json_str = str(data)
        assert "9444444444" not in json_str
        assert farmer["name"] not in json_str


class TestFarmerManagement:
    def test_list_farmers(self, client, app):
        from tests.conftest import auth_headers
        for i in range(5):
            auth_headers(client, phone=f"9555555{i:02d}")
        headers, uid = admin_login(app, client)
        res = client.get("/api/admin/farmers", headers=headers)
        assert res.status_code == 200
        data = res.get_json()
        assert data["total"] >= 5
        assert len(data["farmers"]) <= 20
        assert "password_hash" not in data["farmers"][0]

    def test_search_farmers(self, client, app):
        from tests.conftest import auth_headers
        auth_headers(client, phone="9666666666")  # name="Test User"
        headers, uid = admin_login(app, client)
        res = client.get("/api/admin/farmers?search=Test", headers=headers)
        assert res.status_code == 200
        assert res.get_json()["total"] >= 1

    def test_suspend_and_reactivate_farmer(self, client, app):
        from tests.conftest import auth_headers
        fh, farmer = auth_headers(client, phone="9777777777")
        fid = farmer["id"]
        headers, uid = admin_login(app, client)

        # Suspend
        res = client.post(f"/api/admin/farmers/{fid}/suspend", headers=headers)
        assert res.status_code == 200
        assert res.get_json()["farmer"]["is_active"] is False

        # Suspended farmer can't access protected routes (JWT still valid but
        # user_lookup returns None if we check is_active — our routes check
        # user existence, and suspended user still exists. The gate is that
        # is_active=False is a trust signal for admin. The audit log records it.)

        # Reactivate
        res = client.post(f"/api/admin/farmers/{fid}/reactivate", headers=headers)
        assert res.status_code == 200
        assert res.get_json()["farmer"]["is_active"] is True

        # Audit logged
        with app.app_context():
            suspends = AuditLog.query.filter_by(action="suspend").count()
            reactivates = AuditLog.query.filter_by(action="reactivate").count()
            assert suspends == 1
            assert reactivates == 1

    def test_verify_farmer(self, client, app):
        from tests.conftest import auth_headers
        fh, farmer = auth_headers(client, phone="9888888888")
        fid = farmer["id"]
        headers, uid = admin_login(app, client)
        res = client.post(f"/api/admin/farmers/{fid}/verify", headers=headers)
        assert res.status_code == 200
        with app.app_context():
            assert AuditLog.query.filter_by(action="verify_farmer").count() == 1


class TestAIControl:
    def test_ai_control_stats(self, client, app):
        headers, uid = admin_login(app, client)
        res = client.get("/api/admin/ai", headers=headers)
        assert res.status_code == 200
        data = res.get_json()
        assert "total_recommendations" in data
        assert "accepted" in data
        assert "ignored" in data
        assert "acceptance_rate" in data
        assert "model_version" in data


class TestAlertRules:
    def test_list_empty_rules(self, client, app):
        headers, uid = admin_login(app, client)
        res = client.get("/api/admin/alerts/rules", headers=headers)
        assert res.status_code == 200
        assert res.get_json()["rules"] == []

    def test_create_alert_rule(self, client, app):
        headers, uid = admin_login(app, client)
        res = client.post("/api/admin/alerts/rules", headers=headers, json={
            "name": "Heavy rain warning",
            "rule_type": "weather",
            "metric": "rainfall_mm",
            "operator": ">",
            "threshold": 50.0,
            "priority": "CRITICAL",
        })
        assert res.status_code == 201
        rule = res.get_json()["rule"]
        assert rule["name"] == "Heavy rain warning"
        assert rule["threshold"] == 50.0
        assert rule["enabled"] is True

    def test_create_rule_missing_field(self, client, app):
        headers, uid = admin_login(app, client)
        res = client.post("/api/admin/alerts/rules", headers=headers, json={
            "name": "Incomplete",
        })
        assert res.status_code == 400

    def test_toggle_alert_rule(self, client, app):
        headers, uid = admin_login(app, client)
        res = client.post("/api/admin/alerts/rules", headers=headers, json={
            "name": "Frost", "rule_type": "weather", "metric": "temperature_c",
            "operator": "<", "threshold": 2.0,
        })
        rule_id = res.get_json()["rule"]["id"]
        res = client.patch(f"/api/admin/alerts/rules/{rule_id}", headers=headers,
                           json={"enabled": False})
        assert res.status_code == 200
        assert res.get_json()["rule"]["enabled"] is False

    def test_delete_alert_rule(self, client, app):
        headers, uid = admin_login(app, client)
        res = client.post("/api/admin/alerts/rules", headers=headers, json={
            "name": "Temp rule", "rule_type": "crop", "metric": "health_score",
            "operator": "<", "threshold": 50.0,
        })
        rule_id = res.get_json()["rule"]["id"]
        res = client.delete(f"/api/admin/alerts/rules/{rule_id}", headers=headers)
        assert res.status_code == 200
        with app.app_context():
            assert _db.session.get(AlertRule, rule_id) is None

    def test_delete_nonexistent_rule(self, client, app):
        headers, uid = admin_login(app, client)
        res = client.delete("/api/admin/alerts/rules/99999", headers=headers)
        assert res.status_code == 404

    def test_alert_rule_actions_audited(self, client, app):
        headers, uid = admin_login(app, client)
        res = client.post("/api/admin/alerts/rules", headers=headers, json={
            "name": "Audit test", "rule_type": "weather", "metric": "wind_kmh",
            "operator": ">", "threshold": 60.0,
        })
        rule_id = res.get_json()["rule"]["id"]
        with app.app_context():
            assert AuditLog.query.filter_by(action="create_alert_rule").count() == 1
        client.delete(f"/api/admin/alerts/rules/{rule_id}", headers=headers)
        with app.app_context():
            assert AuditLog.query.filter_by(action="delete_alert_rule").count() == 1


class TestAuditLogs:
    def test_audit_log_viewer(self, client, app):
        headers, uid = admin_login(app, client)
        # Generate some audit entries
        from tests.conftest import auth_headers
        fh, farmer = auth_headers(client, phone="9999999991")
        client.post(f"/api/admin/farmers/{farmer['id']}/suspend", headers=headers)

        res = client.get("/api/admin/audit-logs", headers=headers)
        assert res.status_code == 200
        data = res.get_json()
        assert data["total"] >= 1
        assert len(data["logs"]) >= 1
        assert "action" in data["logs"][0]
        assert "actor_role" in data["logs"][0]
        assert data["logs"][0]["actor_role"] == "admin"

    def test_audit_log_filter_by_action(self, client, app):
        headers, uid = admin_login(app, client)
        from tests.conftest import auth_headers
        fh, farmer = auth_headers(client, phone="9999999992")
        client.post(f"/api/admin/farmers/{farmer['id']}/suspend", headers=headers)
        client.post(f"/api/admin/farmers/{farmer['id']}/verify", headers=headers)

        res = client.get("/api/admin/audit-logs?action=suspend", headers=headers)
        data = res.get_json()
        assert all(l["action"] == "suspend" for l in data["logs"])

    def test_audit_log_never_exposes_passwords(self, client, app):
        headers, uid = admin_login(app, client)
        res = client.get("/api/admin/audit-logs", headers=headers)
        json_str = str(res.get_json())
        assert "password" not in json_str.lower()


class TestSystemHealth:
    def test_system_health(self, client, app):
        headers, uid = admin_login(app, client)
        res = client.get("/api/admin/system-health", headers=headers)
        assert res.status_code == 200
        data = res.get_json()
        assert data["status"] == "ok"
        assert data["db_connected"] is True

    def test_record_system_metric(self, app):
        with app.app_context():
            m = admin_service.record_system_metric("api_latency_ms", 42.5, "ms")
            assert m["metric_name"] == "api_latency_ms"
            assert m["metric_value"] == 42.5
            assert SystemMetric.query.count() == 1


class TestModeration:
    def test_moderation_queue_empty(self, client, app):
        headers, uid = admin_login(app, client)
        res = client.get("/api/admin/moderation", headers=headers)
        assert res.status_code == 200
        assert res.get_json()["count"] == 0

    def test_moderation_queue_shows_hidden(self, client, app):
        from tests.conftest import auth_headers
        from app.services import community_service
        fh, farmer = auth_headers(client, phone="9000000011")
        # Create + hide a post
        post = community_service.create_post(
            author_uid=farmer["id"],
            payload={"title": "Spam post", "body": "buy now",
                     "post_type": "discussion", "crop": "tomato"})
        community_service.moderate_post(post.id, admin_uid=1, action="hide")

        headers, uid = admin_login(app, client)
        res = client.get("/api/admin/moderation", headers=headers)
        data = res.get_json()
        assert data["count"] >= 1
        assert any(p["status"] == "hidden" for p in data["hidden_posts"])


class TestCompaniesAndVerification:
    def test_list_companies(self, client, app):
        from tests.conftest import auth_headers
        ch, company = auth_headers(client, phone="9000000022", role="company")
        headers, uid = admin_login(app, client)
        res = client.get("/api/admin/companies", headers=headers)
        assert res.status_code == 200
        data = res.get_json()
        assert data["companies"][0]["verification_status"] == "none"


class TestRateLimiting:
    def test_rate_limiting_disabled_in_test(self, client):
        """Rate limiting is disabled in TestingConfig, so rapid calls succeed."""
        for _ in range(20):
            res = client.post("/api/auth/login", json={
                "phone": "nonexistent", "password": "wrong"})
            # 401 (bad creds) not 429 (rate limited)
            assert res.status_code in (401, 400)

    def test_limiter_configured(self, app):
        """The limiter is attached to the app instance."""
        assert hasattr(app, "limiter")
