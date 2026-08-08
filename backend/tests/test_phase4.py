"""Phase 4 — India-Specific Differentiators.

Spec Part J (Schemes & Insurance, Expert Consultation, Community) + Part E.4
(Regional Pest Network). Covers:
- Government scheme matching (PM-KISAN, PMFBY) against farm profile (J.3)
- eKYC / enrollment status tracking (J.3)
- Insurance policy + weather-triggered claim with 72h window (J.3 + F.2)
- Regional pest network: scan contribution, anonymized aggregation, no farm
  identity exposed (E.4 + N.4)
- Expert consultation: directory, KVK free fallback, scan escalation, rating (J.1)
- Community: posts, replies, expert-verified pinning, upvotes, moderation (J.2)
- Security: epistemic posture (guidance, not advice; official_url always present)
"""
from datetime import datetime, timedelta, timezone

from app.extensions import db as _db
from app.models.community import CommunityPost, CommunityReply
from app.models.experts import Consultation, ExpertProfile
from app.models.profile import FarmerProfile
from app.models.regional_alerts import RegionalPestReport, ScanContribution
from app.models.scan import CropScan
from app.models.schemes import (
    GovernmentScheme,
    InsuranceClaim,
    InsurancePolicy,
    SchemeEligibilityMatch,
)
from app.models.user import Role, User
from app.services import expert_service, regional_alerts_service, schemes_service
from tests.conftest import auth_headers


# ---------- helpers ----------

def _make_admin(app, phone="9000000099"):
    with app.app_context():
        existing = User.query.filter_by(phone=phone).first()
        if existing:
            return existing.id
        admin = User(name="Admin", phone=phone, role=Role.ADMIN)
        admin.set_password("password123")
        _db.session.add(admin)
        _db.session.commit()
        return admin.id


def register_farmer(client, phone="9666666101", crop="tomato", location="Pune, Maharashtra"):
    headers, user = auth_headers(client, phone=phone, role="farmer")
    client.post("/api/onboarding/farmer/complete", headers=headers,
                json={"crop": crop, "location_label": location})
    return headers, user


def register_farmer_with_farm(client, app, phone="9666666101", crop="tomato", acres=5.0,
                              location="Pune, Maharashtra", lat=18.52, lng=73.85):
    headers, user = register_farmer(client, phone=phone, crop=crop, location=location)
    # set GPS + create a farm with land area
    with app.app_context():
        prof = FarmerProfile.query.filter_by(user_id=user["id"]).first()
        prof.latitude = lat
        prof.longitude = lng
        _db.session.commit()
        # create a farm
        from app.models.farm import Farm
        farm = Farm(owner_id=user["id"], name="Test Farm", total_area_acres=acres)
        _db.session.add(farm)
        _db.session.commit()
    return headers, user


def _make_scan_with_issue(app, owner_id, crop_name="tomato", issue="leaf_curl", lat=18.52, lng=73.85):
    """Create a scan directly in the DB with a detected issue + farmer location."""
    with app.app_context():
        prof = FarmerProfile.query.filter_by(user_id=owner_id).first()
        if prof:
            prof.latitude = lat
            prof.longitude = lng
        scan = CropScan(
            owner_id=owner_id,
            crop_name=crop_name,
            detected_issue=issue,
            issue_description="Test issue",
            confidence=0.6,
            health_score=70.0,
            status="analyzed",
        )
        _db.session.add(scan)
        _db.session.commit()
        return scan.id


# ==========================================================================
# Government Schemes & Insurance (Part J.3)
# ==========================================================================

class TestSchemes:
    def test_scheme_catalog_seeded_with_official_urls(self, client, app):
        headers, _ = register_farmer(client)
        res = client.get("/api/schemes/", headers=headers)
        assert res.status_code == 200
        schemes = res.get_json()["schemes"]
        # PM-KISAN and PMFBY seeded
        codes = [s["code"] for s in schemes]
        assert "pm-kisan" in codes
        assert "pmfby" in codes
        # Every scheme MUST have an official_url (epistemic posture, Part N.5)
        for s in schemes:
            assert s["official_url"], f"Scheme {s['code']} missing official_url"
        # Guidance note present
        assert "guidance" in res.get_json()["note"].lower() or "advice" in res.get_json()["note"].lower()

    def test_scheme_matching_landholding_farmer(self, client, app):
        headers, user = register_farmer_with_farm(client, app, acres=5.0)
        res = client.get("/api/schemes/matches", headers=headers)
        assert res.status_code == 200
        matches = res.get_json()["matches"]
        # PM-KISAN should match (landholding farmer with land on file)
        pmkisan = [m for m in matches if m["scheme"]["code"] == "pm-kisan"]
        assert len(pmkisan) == 1
        assert pmkisan[0]["eligible"] is True
        assert "has_farm_on_file" in pmkisan[0]["match_reasons"]

    def test_scheme_matching_no_farm_low_confidence(self, client, app):
        """Farmer with no farm on file gets lower confidence + gaps."""
        headers, user = register_farmer(client)  # no farm created
        res = client.get("/api/schemes/matches", headers=headers)
        matches = res.get_json()["matches"]
        pmkisan = [m for m in matches if m["scheme"]["code"] == "pm-kisan"][0]
        assert "no_farm_registered" in pmkisan["gaps"]
        assert pmkisan["confidence"] < 1.0

    def test_ekyc_enrollment_tracking(self, client, app):
        headers, user = register_farmer_with_farm(client, app)
        client.get("/api/schemes/matches", headers=headers)
        with app.app_context():
            match = SchemeEligibilityMatch.query.filter_by(farmer_id=user["id"]).first()
            match_id = match.id
        # Update eKYC status
        res = client.patch(f"/api/schemes/matches/{match_id}/enrollment", headers=headers,
                           json={"ekyc_status": "pending", "enrollment_status": "ekyc_pending"})
        assert res.status_code == 200
        assert res.get_json()["match"]["ekyc_status"] == "pending"
        assert res.get_json()["match"]["enrollment_status"] == "ekyc_pending"

    def test_insurance_policy_and_claim_72h_window(self, client, app):
        headers, user = register_farmer_with_farm(client, app)
        # Create a policy
        res = client.post("/api/schemes/insurance/policies", headers=headers, json={
            "crop_name": "tomato", "season": "kharif", "sum_insured": 50000,
            "premium_amount": 1000, "insurance_type": "pmfby",
        })
        assert res.status_code == 201
        policy_id = res.get_json()["policy"]["id"]

        # File a weather-triggered claim → gets 72h deadline
        res = client.post("/api/schemes/insurance/claims", headers=headers, json={
            "policy_id": policy_id, "trigger": "weather_event",
            "damage_description": "Heavy rain flooded field", "affected_area_acres": 3.0,
        })
        assert res.status_code == 201
        claim = res.get_json()["claim"]
        assert claim["deadline_at"] is not None  # 72h deadline set for weather events
        assert claim["within_72h_window"] is True
        assert "pmfby.gov.in" in res.get_json()["note"].lower()

        # Submit the claim
        res = client.post(f"/api/schemes/insurance/claims/{claim['id']}/submit", headers=headers)
        assert res.status_code == 200
        assert res.get_json()["claim"]["status"] == "submitted"

    def test_claim_past_72h_warns_not_blocks(self, client, app):
        """Past the 72h window → warning, but submission still succeeds."""
        headers, user = register_farmer_with_farm(client, app)
        res = client.post("/api/schemes/insurance/policies", headers=headers, json={
            "crop_name": "tomato", "season": "kharif", "sum_insured": 50000,
        })
        policy_id = res.get_json()["policy"]["id"]
        # Create claim with weather trigger
        res = client.post("/api/schemes/insurance/claims", headers=headers, json={
            "policy_id": policy_id, "trigger": "weather_event",
        })
        claim_id = res.get_json()["claim"]["id"]
        # Move the deadline into the past
        with app.app_context():
            claim = _db.session.get(InsuranceClaim, claim_id)
            claim.deadline_at = datetime.now(timezone.utc) - timedelta(hours=1)
            _db.session.commit()
        # Submit — should warn but still succeed
        res = client.post(f"/api/schemes/insurance/claims/{claim_id}/submit", headers=headers)
        assert res.status_code == 200
        assert res.get_json()["claim"]["status"] == "submitted"
        assert "72" in res.get_json()["warning"]

    def test_role_enforcement_company_blocked(self, client, app):
        headers, _ = auth_headers(client, phone="9555555101", role="company")
        res = client.get("/api/schemes/matches", headers=headers)
        assert res.status_code == 403


# ==========================================================================
# Regional Pest & Disease Network (Part E.4 + N.4)
# ==========================================================================

class TestRegionalAlerts:
    def test_contribute_scan_and_aggregate(self, client, app):
        """Multiple farms' opted-in scans aggregate into an anonymized report."""
        # Farmer 1 — tomato, leaf_curl, Pune
        h1, u1 = register_farmer_with_farm(client, app, phone="9666666201", crop="tomato", lat=18.52, lng=73.85)
        # Farmer 2 — tomato, leaf_curl, Pune
        h2, u2 = register_farmer_with_farm(client, app, phone="9666666202", crop="tomato", lat=18.53, lng=73.86)
        # Farmer 3 — corn, different issue
        h3, u3 = register_farmer_with_farm(client, app, phone="9666666203", crop="corn", lat=18.54, lng=73.87)

        scan1 = _make_scan_with_issue(app, u1["id"], crop_name="tomato", issue="leaf_curl", lat=18.52, lng=73.85)
        scan2 = _make_scan_with_issue(app, u2["id"], crop_name="tomato", issue="leaf_curl", lat=18.53, lng=73.86)
        scan3 = _make_scan_with_issue(app, u3["id"], crop_name="corn", issue="fall_armyworm", lat=18.54, lng=73.87)

        # Both tomato farmers opt in
        res = client.post("/api/regional-alerts/contributions", headers=h1, json={"scan_id": scan1, "consent": True})
        assert res.status_code == 201
        res = client.post("/api/regional-alerts/contributions", headers=h2, json={"scan_id": scan2, "consent": True})
        assert res.status_code == 201

        # Aggregate
        with app.app_context():
            created = regional_alerts_service.aggregate_regional_alerts()
            assert created >= 1
            report = RegionalPestReport.query.filter_by(
                crop_name="tomato", detected_issue="leaf_curl", status="active"
            ).first()
            assert report is not None
            assert report.affected_farm_count >= 2
            # No farmer identity in the report
            report_dict = report.to_dict()
            assert "farmer_id" not in report_dict
            assert "owner_id" not in report_dict

    def test_no_farmer_identity_exposed_in_alerts(self, client, app):
        """The alert list never exposes farmer IDs or farm-level detail."""
        h1, u1 = register_farmer_with_farm(client, app, phone="9666666211")
        h2, u2 = register_farmer_with_farm(client, app, phone="9666666212", lat=18.53, lng=73.86)
        scan1 = _make_scan_with_issue(app, u1["id"], lat=18.52, lng=73.85)
        scan2 = _make_scan_with_issue(app, u2["id"], lat=18.53, lng=73.86)
        client.post("/api/regional-alerts/contributions", headers=h1, json={"scan_id": scan1})
        client.post("/api/regional-alerts/contributions", headers=h2, json={"scan_id": scan2})
        with app.app_context():
            regional_alerts_service.aggregate_regional_alerts()
        # Farmer 3 (different person) views alerts
        h3, _ = register_farmer(client, phone="9666666213")
        res = client.get("/api/regional-alerts/", headers=h3)
        assert res.status_code == 200
        for alert in res.get_json()["alerts"]:
            assert "farmer_id" not in alert
            assert "owner_id" not in alert
            assert "user_id" not in alert

    def test_withdraw_contribution(self, client, app):
        h1, u1 = register_farmer_with_farm(client, app, phone="9666666221")
        scan1 = _make_scan_with_issue(app, u1["id"], lat=18.52, lng=73.85)
        client.post("/api/regional-alerts/contributions", headers=h1, json={"scan_id": scan1})
        res = client.post(f"/api/regional-alerts/contributions/{scan1}/withdraw", headers=h1)
        assert res.status_code == 200
        assert res.get_json()["status"] == "withdrawn"
        with app.app_context():
            contrib = ScanContribution.query.filter_by(scan_id=scan1).first()
            assert contrib.consent_given is False

    def test_healthy_scan_not_contributed(self, client, app):
        """A scan with no detected issue (healthy) can't contribute."""
        h1, u1 = register_farmer_with_farm(client, app, phone="9666666231")
        with app.app_context():
            scan = CropScan(owner_id=u1["id"], crop_name="tomato", detected_issue="healthy",
                            status="analyzed", health_score=90.0)
            _db.session.add(scan)
            _db.session.commit()
            scan_id = scan.id
        res = client.post("/api/regional-alerts/contributions", headers=h1, json={"scan_id": scan_id})
        assert res.status_code == 400

    def test_below_threshold_no_report(self, client, app):
        """A single farm's scan (< 2 farms) doesn't create a report."""
        h1, u1 = register_farmer_with_farm(client, app, phone="9666666241")
        scan1 = _make_scan_with_issue(app, u1["id"], lat=18.52, lng=73.85)
        client.post("/api/regional-alerts/contributions", headers=h1, json={"scan_id": scan1})
        with app.app_context():
            regional_alerts_service.aggregate_regional_alerts()
            report = RegionalPestReport.query.filter_by(detected_issue="leaf_curl", status="active").first()
            assert report is None  # network-effect threshold not met


# ==========================================================================
# Expert & Agronomist Consultation (Part J.1)
# ==========================================================================

class TestExperts:
    def _make_expert(self, app, name="Dr. Patil", expert_type="agronomist", is_kvk=False, uid=None):
        with app.app_context():
            expert = expert_service.create_expert_profile({
                "name": name,
                "expert_type": expert_type,
                "specialization": "Plant pathology",
                "crops_expertise": ["tomato", "wheat"],
                "region_served": "Maharashtra",
                "organization": "KVK Pune" if is_kvk else "Independent",
                "is_kvk": is_kvk,
                "verified": True,
                "voice_call_fee": None if is_kvk else 300,
                "async_question_fee": None if is_kvk else 100,
                "user_id": uid,
            })
            return expert.id

    def test_list_experts_kvk_first(self, client, app):
        self._make_expert(app, name="Dr. Paid", is_kvk=False)
        self._make_expert(app, name="Dr. KVK", is_kvk=True)
        headers, _ = register_farmer(client)
        res = client.get("/api/experts/", headers=headers)
        assert res.status_code == 200
        experts = res.get_json()["experts"]
        # KVK listed first (free government fallback)
        assert experts[0]["is_kvk"] is True

    def test_request_consultation_kvk_free(self, client, app):
        expert_id = self._make_expert(app, name="Dr. KVK", is_kvk=True)
        headers, _ = register_farmer(client)
        res = client.post("/api/experts/consultations", headers=headers, json={
            "expert_id": expert_id, "consultation_type": "async_question",
            "subject": "Tomato leaf curl", "question": "My tomato leaves are curling, what should I do?",
        })
        assert res.status_code == 201
        consultation = res.get_json()["consultation"]
        assert consultation["fee"] == 0.0  # KVK is free
        assert consultation["status"] == "requested"

    def test_request_consultation_paid(self, client, app):
        expert_id = self._make_expert(app, name="Dr. Paid", is_kvk=False)
        headers, _ = register_farmer(client)
        res = client.post("/api/experts/consultations", headers=headers, json={
            "expert_id": expert_id, "consultation_type": "async_question",
            "question": "Nitrogen deficiency?",
        })
        assert res.status_code == 201
        assert res.get_json()["consultation"]["fee"] == 100  # paid expert's async fee

    def test_scan_escalation_to_expert(self, client, app):
        """A scan can be pre-attached to a consultation (escalation path)."""
        expert_id = self._make_expert(app, name="Dr. KVK", is_kvk=True)
        headers, user = register_farmer_with_farm(client, app)
        scan_id = _make_scan_with_issue(app, user["id"])
        res = client.post("/api/experts/consultations", headers=headers, json={
            "expert_id": expert_id, "consultation_type": "async_question",
            "scan_id": scan_id, "subject": "Low-confidence scan — please review",
            "question": "AI flagged this but wasn't sure. Can you verify?",
            "attachment_note": "Scan from Field A",
        })
        assert res.status_code == 201
        assert res.get_json()["consultation"]["scan_id"] == scan_id

    def test_expert_reply_and_farmer_rating(self, client, app):
        """Expert replies, farmer rates → expert's rolling average updates."""
        # Create an expert with a user account (so they can reply)
        headers, expert_user = auth_headers(client, phone="9555555301", role="farmer")
        expert_id = self._make_expert(app, name="Dr. Reply", is_kvk=True, uid=expert_user["id"])
        # Farmer requests consultation
        fheaders, _ = register_farmer(client, phone="9666666301")
        res = client.post("/api/experts/consultations", headers=fheaders, json={
            "expert_id": expert_id, "consultation_type": "async_question",
            "question": "What's wrong with my crop?",
        })
        consultation_id = res.get_json()["consultation"]["id"]
        # Expert replies
        consultation, error = expert_service.reply_to_consultation(
            consultation_id, expert_user["id"], "This looks like nitrogen deficiency. Apply urea."
        )
        assert error is None
        assert consultation.status == "completed"
        # Farmer rates
        res = client.post(f"/api/experts/consultations/{consultation_id}/rate", headers=fheaders,
                          json={"rating": 5})
        assert res.status_code == 200
        assert res.get_json()["consultation"]["farmer_rating"] == 5
        with app.app_context():
            expert = _db.session.get(ExpertProfile, expert_id)
            assert expert.rating_avg == 5.0
            assert expert.rating_count == 1

    def test_invalid_rating_rejected(self, client, app):
        expert_id = self._make_expert(app, name="Dr. Rate", is_kvk=True)
        headers, _ = register_farmer(client)
        res = client.post("/api/experts/consultations", headers=headers, json={
            "expert_id": expert_id, "question": "test",
        })
        cid = res.get_json()["consultation"]["id"]
        res = client.post(f"/api/experts/consultations/{cid}/rate", headers=headers, json={"rating": 7})
        assert res.status_code == 400


# ==========================================================================
# Community & Knowledge Layer (Part J.2)
# ==========================================================================

class TestCommunity:
    def test_create_post_and_list(self, client, app):
        headers, _ = register_farmer(client)
        res = client.post("/api/community/posts", headers=headers, json={
            "title": "Has anyone dealt with fall armyworm in maize?",
            "body": "It's spreading fast in my area. Any remedies?",
            "post_type": "question", "crop_name": "corn", "region_label": "Pune",
        })
        assert res.status_code == 201
        post_id = res.get_json()["post"]["id"]

        # List posts
        res = client.get("/api/community/posts", headers=headers)
        assert res.status_code == 200
        assert any(p["id"] == post_id for p in res.get_json()["posts"])

    def test_reply_and_expert_verified_pinning(self, client, app):
        """Expert/admin replies get verified=True and pin the post."""
        # Farmer creates a post
        fheaders, _ = register_farmer(client, phone="9666666401")
        res = client.post("/api/community/posts", headers=fheaders, json={
            "title": "Tomato leaves yellowing", "post_type": "question", "crop_name": "tomato",
        })
        post_id = res.get_json()["post"]["id"]

        # Another farmer replies
        fheaders2, _ = register_farmer(client, phone="9666666402")
        res = client.post(f"/api/community/posts/{post_id}/replies", headers=fheaders2, json={
            "body": "Maybe nitrogen deficiency?",
        })
        assert res.status_code == 201
        assert res.get_json()["is_expert_verified"] is False  # farmer reply, not verified

        # Admin replies → expert-verified
        admin_uid = _make_admin(app, phone="9000000041")
        # Admin can't self-register; login instead
        res = client.post("/api/auth/login", json={"phone": "9000000041", "password": "password123"})
        aheaders = {"Authorization": f"Bearer {res.get_json()['access_token']}"}
        res = client.post(f"/api/community/posts/{post_id}/replies", headers=aheaders, json={
            "body": "Confirmed: nitrogen deficiency. Apply urea at 20kg/acre.",
        })
        assert res.status_code == 201
        assert res.get_json()["is_expert_verified"] is True

        # Post should now have has_expert_verified_reply = True
        res = client.get(f"/api/community/posts/{post_id}", headers=fheaders)
        assert res.get_json()["post"]["has_expert_verified_reply"] is True

        # Expert-verified reply should be listed first
        replies = res.get_json()["replies"]
        assert replies[0]["is_expert_verified"] is True

    def test_upvote_post_and_reply(self, client, app):
        headers, _ = register_farmer(client, phone="9666666411")
        res = client.post("/api/community/posts", headers=headers, json={
            "title": "Great harvest this season!", "post_type": "success_story",
        })
        post_id = res.get_json()["post"]["id"]
        res = client.post(f"/api/community/posts/{post_id}/upvote", headers=headers)
        assert res.status_code == 200
        assert res.get_json()["upvotes"] == 1

        # Reply + upvote
        res = client.post(f"/api/community/posts/{post_id}/replies", headers=headers, json={"body": "Congrats!"})
        reply_id = res.get_json()["reply"]["id"]
        res = client.post(f"/api/community/replies/{reply_id}/upvote", headers=headers)
        assert res.status_code == 200
        assert res.get_json()["upvotes"] == 1

    def test_post_filtering_by_crop(self, client, app):
        headers, _ = register_farmer(client, phone="9666666421")
        client.post("/api/community/posts", headers=headers, json={
            "title": "Tomato question", "crop_name": "tomato", "post_type": "question",
        })
        client.post("/api/community/posts", headers=headers, json={
            "title": "Wheat question", "crop_name": "wheat", "post_type": "question",
        })
        res = client.get("/api/community/posts?crop=tomato", headers=headers)
        posts = res.get_json()["posts"]
        assert all(p["crop_name"] == "tomato" for p in posts)

    def test_moderation_hide_post(self, client, app):
        """Admin can hide a post via the service (routes in Phase 6 Admin OS)."""
        headers, user = register_farmer(client, phone="9666666431")
        res = client.post("/api/community/posts", headers=headers, json={
            "title": "Spam post", "post_type": "discussion",
        })
        post_id = res.get_json()["post"]["id"]
        admin_uid = _make_admin(app, phone="9000000044")
        with app.app_context():
            from app.services import community_service
            community_service.moderate_post(post_id, admin_uid, "hide", note="spam")
            post = _db.session.get(CommunityPost, post_id)
            assert post.status == "hidden"
        # Hidden post not visible in list
        res = client.get("/api/community/posts", headers=headers)
        assert not any(p["id"] == post_id for p in res.get_json()["posts"])

    def test_role_enforcement_company_blocked(self, client, app):
        headers, _ = auth_headers(client, phone="9555555401", role="company")
        res = client.get("/api/community/posts", headers=headers)
        assert res.status_code == 403
