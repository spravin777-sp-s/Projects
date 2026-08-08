"""Phase 4 E2E — India-Specific Differentiators.

Verifies the full flow across the four India-specific feature areas:
1. Government Schemes & Insurance: catalog seeded → farmer matches PM-KISAN/PMFBY →
   eKYC tracking → insurance policy → weather-triggered claim with 72h window → submit
2. Regional Pest Network: two farms' scans contribute → aggregate → anonymized alert
   visible to a third farmer (no farm identity exposed) → withdrawal
3. Expert Consultation: directory lists KVK first → farmer requests free KVK consult →
   expert replies → farmer rates → rating_avg updates → scan escalation path
4. Community: farmer posts question → another replies (not verified) → admin replies
   (expert-verified, pinned first) → upvotes → crop filtering → moderation hides spam

Epistemic posture checks throughout: official_url present, guidance-not-advice notes,
72h deadline warnings.
"""
import sys
import os
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app
from app.config import TestingConfig
from app.extensions import db as _db
from app.models.user import Role, User
from app.models.profile import FarmerProfile
from app.models.farm import Farm
from app.models.scan import CropScan
from app.services import regional_alerts_service, expert_service, community_service


def api(client, method, path, headers=None, json_body=None):
    return client.open(path, method=method, headers=headers, json=json_body)


def register(client, phone, role, name=None):
    res = client.post("/api/auth/register", json={
        "name": name or phone, "phone": phone, "password": "password123", "role": role,
    })
    assert res.status_code in (200, 201), res.get_json()
    token = res.get_json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, res.get_json()["user"]


def farmer_with_farm(client, app, phone, crop="tomato", acres=5.0, lat=18.52, lng=73.85):
    headers, user = register(client, phone, "farmer", name=f"Farmer {phone}")
    api(client, "POST", "/api/onboarding/farmer/complete", headers,
        {"crop": crop, "location_label": "Pune, Maharashtra"})
    with app.app_context():
        prof = FarmerProfile.query.filter_by(user_id=user["id"]).first()
        prof.latitude = lat
        prof.longitude = lng
        farm = Farm(owner_id=user["id"], name="Test Farm", total_area_acres=acres)
        _db.session.add(farm)
        _db.session.commit()
    return headers, user


def make_scan(app, owner_id, crop="tomato", issue="leaf_curl", lat=18.52, lng=73.85):
    with app.app_context():
        prof = FarmerProfile.query.filter_by(user_id=owner_id).first()
        if prof:
            prof.latitude = lat
            prof.longitude = lng
        scan = CropScan(
            owner_id=owner_id, crop_name=crop, detected_issue=issue,
            issue_description="Test issue", confidence=0.6, health_score=70.0, status="analyzed",
        )
        _db.session.add(scan)
        _db.session.commit()
        return scan.id


def main():
    app = create_app(TestingConfig())
    passed = 0
    total = 0

    def check(label, condition):
        nonlocal passed, total
        total += 1
        status = "✓" if condition else "✗"
        if condition:
            passed += 1
        print(f"  {status} {label}")
        assert condition, f"FAILED: {label}"

    with app.app_context():
        _db.create_all()
        admin = User(name="Admin", phone="9000000099", role=Role.ADMIN)
        admin.set_password("password123")
        _db.session.add(admin)
        _db.session.commit()
        admin_uid = admin.id

    client = app.test_client()

    print("\n=== Phase 4 E2E: India-Specific Differentiators ===\n")

    # =========================================================================
    # 1. GOVERNMENT SCHEMES & INSURANCE
    # =========================================================================
    print("[1] Government Schemes & Insurance")
    fh, fu = farmer_with_farm(client, app, "9666666001", acres=5.0)

    # Catalog seeded with official URLs
    res = api(client, "GET", "/api/schemes/", fh)
    schemes = res.get_json()["schemes"]
    codes = [s["code"] for s in schemes]
    check("Scheme catalog seeded (PM-KISAN)", "pm-kisan" in codes)
    check("Scheme catalog seeded (PMFBY)", "pmfby" in codes)
    check("Every scheme has official_url", all(s["official_url"] for s in schemes))
    check("Guidance note present", "guidance" in res.get_json()["note"].lower() or "advice" in res.get_json()["note"].lower())

    # Matching
    res = api(client, "GET", "/api/schemes/matches", fh)
    matches = res.get_json()["matches"]
    pmkisan = [m for m in matches if m["scheme"]["code"] == "pm-kisan"][0]
    check("PM-KISAN matched as eligible", pmkisan["eligible"] is True)
    check("Match reason includes farm on file", "has_farm_on_file" in pmkisan["match_reasons"])
    check("Official portal link present", "pmkisan.gov.in" in pmkisan["scheme"]["official_url"])

    # eKYC tracking
    res = api(client, "PATCH", f"/api/schemes/matches/{pmkisan['id']}/enrollment", fh,
              {"ekyc_status": "pending", "enrollment_status": "ekyc_pending"})
    check("eKYC status updated", res.status_code == 200)
    check("eKYC status reflected", res.get_json()["match"]["ekyc_status"] == "pending")

    # Insurance policy
    res = api(client, "POST", "/api/schemes/insurance/policies", fh, {
        "crop_name": "tomato", "season": "kharif", "sum_insured": 50000,
        "premium_amount": 1000, "insurance_type": "pmfby",
    })
    check("Insurance policy created", res.status_code == 201)
    policy_id = res.get_json()["policy"]["id"]

    # Weather-triggered claim with 72h window
    res = api(client, "POST", "/api/schemes/insurance/claims", fh, {
        "policy_id": policy_id, "trigger": "weather_event",
        "damage_description": "Heavy rain flooded field", "affected_area_acres": 3.0,
    })
    check("Claim filed", res.status_code == 201)
    claim = res.get_json()["claim"]
    check("72h deadline set", claim["deadline_at"] is not None)
    check("Within 72h window", claim["within_72h_window"] is True)
    check("PMFBY link in note", "pmfby.gov.in" in res.get_json()["note"].lower())

    # Submit claim
    res = api(client, "POST", f"/api/schemes/insurance/claims/{claim['id']}/submit", fh)
    check("Claim submitted", res.status_code == 200)
    check("Claim status = submitted", res.get_json()["claim"]["status"] == "submitted")

    # Company blocked
    ch, _ = register(client, "9555555001", "company", "TestCo")
    res = api(client, "GET", "/api/schemes/matches", ch)
    check("Company blocked from schemes", res.status_code == 403)

    # =========================================================================
    # 2. REGIONAL PEST NETWORK
    # =========================================================================
    print("\n[2] Regional Pest & Disease Network")
    h1, u1 = farmer_with_farm(client, app, "9666666101", lat=18.52, lng=73.85)
    h2, u2 = farmer_with_farm(client, app, "9666666102", lat=18.53, lng=73.86)
    h3, u3 = farmer_with_farm(client, app, "9666666103", crop="corn", lat=18.54, lng=73.87)

    scan1 = make_scan(app, u1["id"], lat=18.52, lng=73.85)
    scan2 = make_scan(app, u2["id"], lat=18.53, lng=73.86)
    scan3 = make_scan(app, u3["id"], crop="corn", issue="fall_armyworm", lat=18.54, lng=73.87)

    # Both tomato farmers opt in
    res = api(client, "POST", "/api/regional-alerts/contributions", h1, {"scan_id": scan1, "consent": True})
    check("Scan 1 contributed", res.status_code == 201)
    res = api(client, "POST", "/api/regional-alerts/contributions", h2, {"scan_id": scan2, "consent": True})
    check("Scan 2 contributed", res.status_code == 201)

    # Healthy scan can't contribute
    with app.app_context():
        healthy = CropScan(owner_id=u3["id"], crop_name="corn", detected_issue="healthy",
                           status="analyzed", health_score=90.0)
        _db.session.add(healthy)
        _db.session.commit()
        healthy_id = healthy.id
    res = api(client, "POST", "/api/regional-alerts/contributions", h3, {"scan_id": healthy_id})
    check("Healthy scan rejected", res.status_code == 400)

    # Aggregate
    with app.app_context():
        created = regional_alerts_service.aggregate_regional_alerts()
        check("Report created on aggregation", created >= 1)
        from app.models.regional_alerts import RegionalPestReport
        report = RegionalPestReport.query.filter_by(
            crop_name="tomato", detected_issue="leaf_curl", status="active"
        ).first()
        check("Report has affected_farm_count >= 2", report.affected_farm_count >= 2)
        report_dict = report.to_dict()
        check("No farmer_id in report", "farmer_id" not in report_dict)
        check("No owner_id in report", "owner_id" not in report_dict)

    # Third farmer sees alerts — no farm identity
    res = api(client, "GET", "/api/regional-alerts/", h3)
    check("Alerts list OK", res.status_code == 200)
    alerts = res.get_json()["alerts"]
    check("At least one alert visible", len(alerts) >= 1)
    for a in alerts:
        check(f"Alert {a['id']} has no farmer_id", "farmer_id" not in a)
        check(f"Alert {a['id']} has no owner_id", "owner_id" not in a)

    # Withdraw
    res = api(client, "POST", f"/api/regional-alerts/contributions/{scan1}/withdraw", h1)
    check("Contribution withdrawn", res.status_code == 200)
    check("Status = withdrawn", res.get_json()["status"] == "withdrawn")

    # =========================================================================
    # 3. EXPERT CONSULTATION
    # =========================================================================
    print("\n[3] Expert & Agronomist Consultation")
    with app.app_context():
        kvk_expert = expert_service.create_expert_profile({
            "name": "Dr. KVK Patil", "expert_type": "agronomist", "specialization": "Plant pathology",
            "crops_expertise": ["tomato", "wheat"], "region_served": "Maharashtra",
            "organization": "KVK Pune", "is_kvk": True, "verified": True,
            "voice_call_fee": None, "async_question_fee": None,
        })
        paid_expert = expert_service.create_expert_profile({
            "name": "Dr. Paid Rao", "expert_type": "agronomist", "specialization": "Soil science",
            "crops_expertise": ["rice"], "region_served": "Maharashtra",
            "organization": "Independent", "is_kvk": False, "verified": True,
            "voice_call_fee": 300, "async_question_fee": 100,
        })
        kvk_id = kvk_expert.id
        paid_id = paid_expert.id

    # Directory — KVK first
    res = api(client, "GET", "/api/experts/", fh)
    check("Expert directory OK", res.status_code == 200)
    experts = res.get_json()["experts"]
    check("KVK listed first (free fallback)", experts[0]["is_kvk"] is True)

    # Free KVK consultation
    res = api(client, "POST", "/api/experts/consultations", fh, {
        "expert_id": kvk_id, "consultation_type": "async_question",
        "subject": "Tomato leaf curl", "question": "My tomato leaves are curling, what should I do?",
    })
    check("KVK consultation requested", res.status_code == 201)
    consult = res.get_json()["consultation"]
    check("KVK is free", consult["fee"] == 0.0)
    consult_id = consult["id"]

    # Scan escalation
    esc_scan = make_scan(app, fu["id"], issue="low_confidence")
    res = api(client, "POST", "/api/experts/consultations", fh, {
        "expert_id": kvk_id, "consultation_type": "async_question",
        "scan_id": esc_scan, "subject": "Low-confidence scan",
        "question": "AI wasn't sure — can you verify?", "attachment_note": "Scan from Field A",
    })
    check("Scan escalation accepted", res.status_code == 201)
    check("Scan attached to consultation", res.get_json()["consultation"]["scan_id"] == esc_scan)

    # Expert replies + farmer rates
    with app.app_context():
        expert_user = User(name="Dr. KVK Patil", phone="9555555201", role=Role.FARMER)
        expert_user.set_password("password123")
        _db.session.add(expert_user)
        _db.session.commit()
        expert_uid = expert_user.id
        # give the expert profile a user_id so they can reply
        from app.models.experts import ExpertProfile
        ep = _db.session.get(ExpertProfile, kvk_id)
        ep.user_id = expert_uid
        _db.session.commit()
        consultation, err = expert_service.reply_to_consultation(
            consult_id, expert_uid, "This looks like nitrogen deficiency. Apply urea."
        )
        check("Expert replied", err is None)
        check("Consultation completed", consultation.status == "completed")

    # Rate
    res = api(client, "POST", f"/api/experts/consultations/{consult_id}/rate", fh, {"rating": 5})
    check("Rating submitted", res.status_code == 200)
    check("Rating = 5", res.get_json()["consultation"]["farmer_rating"] == 5)
    with app.app_context():
        from app.models.experts import ExpertProfile
        ep = _db.session.get(ExpertProfile, kvk_id)
        check("Expert rating_avg updated", ep.rating_avg == 5.0)
        check("Expert rating_count = 1", ep.rating_count == 1)

    # =========================================================================
    # 4. COMMUNITY
    # =========================================================================
    print("\n[4] Community & Knowledge Layer")
    cfh, _ = farmer_with_farm(client, app, "9666666201")
    res = api(client, "POST", "/api/community/posts", cfh, {
        "title": "Has anyone dealt with fall armyworm in maize?",
        "body": "It's spreading fast in my area.", "post_type": "question", "crop_name": "corn",
    })
    check("Post created", res.status_code == 201)
    post_id = res.get_json()["post"]["id"]

    # Another farmer replies (not verified)
    cfh2, _ = farmer_with_farm(client, app, "9666666202")
    res = api(client, "POST", f"/api/community/posts/{post_id}/replies", cfh2, {"body": "Try neem oil."})
    check("Farmer reply created", res.status_code == 201)
    check("Farmer reply not expert-verified", res.get_json()["is_expert_verified"] is False)

    # Admin replies (expert-verified)
    res = client.post("/api/auth/login", json={"phone": "9000000099", "password": "password123"})
    ah = {"Authorization": f"Bearer {res.get_json()['access_token']}"}
    res = api(client, "POST", f"/api/community/posts/{post_id}/replies", ah,
              {"body": "Confirmed: fall armyworm. Apply appropriate pesticide per label."})
    check("Admin reply created", res.status_code == 201)
    check("Admin reply is expert-verified", res.get_json()["is_expert_verified"] is True)

    # Post detail — expert reply pinned first
    res = api(client, "GET", f"/api/community/posts/{post_id}", cfh)
    post = res.get_json()["post"]
    replies = res.get_json()["replies"]
    check("Post has expert-verified reply flag", post["has_expert_verified_reply"] is True)
    check("Expert reply listed first", replies[0]["is_expert_verified"] is True)

    # Upvote
    res = api(client, "POST", f"/api/community/posts/{post_id}/upvote", cfh)
    check("Post upvoted", res.status_code == 200)
    check("Upvote count = 1", res.get_json()["upvotes"] == 1)

    # Crop filter
    api(client, "POST", "/api/community/posts", cfh, {
        "title": "Tomato question", "crop_name": "tomato", "post_type": "question",
    })
    res = api(client, "GET", "/api/community/posts?crop=tomato", cfh)
    check("Crop filter works", all(p["crop_name"] == "tomato" for p in res.get_json()["posts"]))

    # Moderation
    res = api(client, "POST", "/api/community/posts", cfh, {"title": "Spam", "post_type": "discussion"})
    spam_id = res.get_json()["post"]["id"]
    with app.app_context():
        community_service.moderate_post(spam_id, admin_uid, "hide", note="spam")
    res = api(client, "GET", "/api/community/posts", cfh)
    check("Hidden post not in list", not any(p["id"] == spam_id for p in res.get_json()["posts"]))

    # Company blocked
    res = api(client, "GET", "/api/community/posts", ch)
    check("Company blocked from community", res.status_code == 403)

    print(f"\n{'='*50}")
    print(f"Phase 4 E2E: {passed}/{total} checks passed")
    print(f"{'='*50}\n")
    if passed != total:
        sys.exit(1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
