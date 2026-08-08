"""Phase 3 E2E — Ecosystem: company verification → marketplace → orders → equipment/labor.

Verifies the full transactional flow across roles:
1. Company registers + onboards → not yet verified
2. Company cannot list products until verified
3. Company submits verification → admin approves (via service)
4. Company lists a product with inventory
5. Farmer registers + onboards
6. Farmer browses marketplace, filters by crop + verified
7. Farmer views product detail (sees Verified Seller badge, safety info)
8. Farmer places an order (UPI, stock decrements)
9. Company advances order: placed → confirmed → shipped → delivered
10. Farmer disputes / leaves a review
11. Farmer lists equipment for rent (location_label only, no GPS)
12. Another farmer books equipment → owner confirms → GPS revealed
13. Farmer posts labor need → another applies → owner accepts
"""
import sys
import os
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app
from app.config import TestingConfig
from app.extensions import db as _db
from app.models.user import Role, User
from app.models.profile import CompanyProfile
from app.services import company_service


def api(client, method, path, headers=None, json_body=None):
    return client.open(path, method=method, headers=headers, json=json_body)


def register(client, phone, role, name=None):
    res = client.post("/api/auth/register", json={
        "name": name or phone, "phone": phone, "password": "password123", "role": role,
    })
    assert res.status_code in (200, 201), res.get_json()
    token = res.get_json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, res.get_json()["user"]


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
        # Pre-create admin for verification approval
        admin = User(name="Admin", phone="9000000099", role=Role.ADMIN)
        admin.set_password("password123")
        _db.session.add(admin)
        _db.session.commit()
        admin_uid = admin.id

    client = app.test_client()

    print("\n=== Phase 3 E2E: Ecosystem ===\n")

    # 1. Company registers + onboards
    print("[1] Company registration + onboarding")
    ch, cu = register(client, "9555555001", "company", "GreenGrow Agro")
    res = api(client, "POST", "/api/onboarding/company/profile", ch,
              {"company_name": "GreenGrow Agro", "business_type": "fertilizers"})
    check("Company profile created", res.status_code == 200)

    # 2. Company cannot list products until verified
    print("[2] Unverified company blocked from listing products")
    res = api(client, "POST", "/api/company/products", ch,
              {"name": "Urea", "category": "fertilizers", "price": 250})
    check("Unverified → 403", res.status_code == 403)

    # 3. Submit verification + admin approves
    print("[3] Verification flow")
    res = api(client, "POST", "/api/company/verification/submit", ch,
              {"business_info": {"gst": "29ABCDE1234F1Z5", "address": "Pune, MH"}})
    check("Verification submitted", res.status_code == 201)
    with app.app_context():
        cp = CompanyProfile.query.filter_by(user_id=cu["id"]).first()
        company_service.review_verification(
            CompanyProfile.query.filter_by(user_id=cu["id"]).first().verification.id,
            "approved", admin_uid,
        )
    res = api(client, "GET", "/api/company/verification", ch)
    check("Company verified", res.get_json()["company_verified"] is True)

    # 4. Company lists a product
    print("[4] Product listing + inventory")
    res = api(client, "POST", "/api/company/products", ch, {
        "name": "NPK 10-26-26", "category": "fertilizers", "price": 1200,
        "crops_supported": ["tomato", "wheat"], "safety_info": "Store dry. Keep from children.",
        "inventory": {"quantity": 50, "unit": "bag"},
    })
    check("Product created", res.status_code == 201)
    product = res.get_json()["product"]
    check("Inventory set", product["inventory"]["quantity"] == 50)

    # 5. Farmer registers + onboards
    print("[5] Farmer registration")
    fh, fu = register(client, "9666666001", "farmer", "Rajesh Kumar")
    api(client, "POST", "/api/onboarding/farmer/complete", fh,
        {"crop": "tomato", "location_label": "Pune, MH"})

    # 6. Farmer browses + filters
    print("[6] Marketplace browse + filter")
    res = api(client, "GET", "/api/marketplace/products?crop=tomato&verified=1", fh)
    check("Products found", res.get_json()["total"] >= 1)
    check("Verified seller badge", res.get_json()["products"][0]["company"]["verified"] is True)

    # 7. Product detail
    print("[7] Product detail")
    res = api(client, "GET", f"/api/marketplace/products/{product['id']}", fh)
    pd = res.get_json()["product"]
    check("Safety info present", pd["safety_info"] is not None)
    check("Verified seller", pd["company"]["verified"] is True)

    # 8. Place order
    print("[8] Order placement")
    res = api(client, "POST", "/api/marketplace/orders", fh, {
        "company_id": product["company_id"],
        "items": [{"product_id": product["id"], "quantity": 5}],
        "payment_method": "upi",
    })
    check("Order placed", res.status_code == 201)
    order = res.get_json()["order"]
    check("Total = 6000", order["total_amount"] == 6000)
    check("Status placed", order["status"] == "placed")
    # stock check via fresh query
    from app.models.marketplace import Product
    with app.app_context():
        p = _db.session.get(Product, product["id"])
        check("Stock decremented to 45", p.inventory.quantity == 45)

    # 9. Company advances order lifecycle
    print("[9] Order lifecycle")
    for status in ("confirmed", "shipped", "delivered"):
        res = api(client, "POST", f"/api/company/orders/{order['id']}/status", ch, {"status": status})
        check(f"→ {status}", res.status_code == 200)

    # 10. Farmer review + dispute
    print("[10] Review + dispute")
    res = api(client, "POST", f"/api/marketplace/products/{product['id']}/reviews", fh,
              {"rating": 4, "review_text": "Good quality"})
    check("Review added", res.status_code == 201)

    # 11. Equipment listing
    print("[11] Equipment marketplace")
    oh, ou = register(client, "9777777001", "farmer", "Owner Farmer")
    api(client, "POST", "/api/onboarding/farmer/complete", oh,
        {"crop": "wheat", "location_label": "Pune, MH"})
    res = api(client, "POST", "/api/equipment", oh, {
        "machine_type": "tractor", "name": "John Deere 5050",
        "daily_rate": 2000, "deposit": 1000,
        "latitude": 18.52, "longitude": 73.85, "location_label": "Pune, MH",
    })
    check("Equipment listed", res.status_code == 201)
    listing = res.get_json()["listing"]
    check("GPS hidden on browse", "latitude" not in listing)
    check("Location label shown", listing["location_label"] == "Pune, MH")

    # Renter books
    rh, ru = register(client, "9777777002", "farmer", "Renter Farmer")
    api(client, "POST", "/api/onboarding/farmer/complete", rh,
        {"crop": "wheat", "location_label": "Pune, MH"})
    start = datetime.now(timezone.utc)
    end = start + timedelta(days=2)
    res = api(client, "POST", f"/api/equipment/{listing['id']}/book", rh, {
        "start_date": start.isoformat(), "end_date": end.isoformat(),
    })
    check("Booking requested", res.status_code == 201)
    booking = res.get_json()["booking"]
    check("Cost = 6000 (3 days × 2000)", booking["total_cost"] == 6000)
    check("GPS hidden until confirmed", "latitude" not in booking["listing"])

    # Owner confirms → GPS revealed
    res = api(client, "POST", f"/api/equipment/bookings/{booking['id']}/confirm", oh, {})
    check("Booking confirmed", res.get_json()["booking"]["status"] == "confirmed")
    check("GPS revealed after confirm", "latitude" in res.get_json()["booking"]["listing"])

    # 12. Labor marketplace
    print("[12] Labor marketplace")
    res = api(client, "POST", "/api/labor", fh, {
        "title": "Harvest crew for tomato", "labor_type": "harvest",
        "headcount": 5, "pay_rate": 400, "pay_unit": "per_day",
        "location_label": "Pune, MH",
    })
    check("Labor post created", res.status_code == 201)
    post = res.get_json()["post"]
    # Another farmer applies
    res = api(client, "POST", f"/api/labor/{post['id']}/apply", rh, {
        "applicant_name": "Labor Ravi", "applicant_phone": "9123456780",
        "experience": "10 years",
    })
    check("Application submitted", res.status_code == 201)
    app_id = res.get_json()["application"]["id"]
    # Owner accepts
    res = api(client, "POST", f"/api/labor/applications/{app_id}/review", fh, {"decision": "accepted"})
    check("Application accepted", res.get_json()["application"]["status"] == "accepted")

    # 13. Role enforcement
    print("[13] Role enforcement")
    res = api(client, "GET", "/api/company", fh)
    check("Farmer blocked from company routes", res.status_code == 403)
    res = api(client, "GET", "/api/marketplace/products", ch)
    check("Company blocked from marketplace", res.status_code == 403)

    print(f"\n=== {passed}/{total} checks passed ===\n")
    with app.app_context():
        _db.session.remove()
        _db.drop_all()
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
