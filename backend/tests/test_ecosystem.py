"""Phase 3 — Ecosystem: marketplace, company OS, equipment & labor marketplace.

Spec Parts I.2, I.3, K. Covers:
- Company verification flow (K.5): submit → (admin review) → approved → marketplace access
- Product CRUD + inventory (K.3, K.4)
- Farmer marketplace: browse, filter, place order, order lifecycle, dispute, reviews (I.2)
- Equipment rental: list, book, confirm reveals location, complete (I.3)
- Labor marketplace: post, apply, review application (I.3)
- Security: only verified companies list products; farmer data not exposed to other farmers
"""
from datetime import datetime, timedelta, timezone

from app.extensions import db as _db
from app.models.company import CompanyVerification
from app.models.marketplace import Inventory, Order, Product, ProductReview
from app.models.equipment_labor import EquipmentBooking, EquipmentListing, LaborApplication, LaborPost
from app.models.profile import CompanyProfile, FarmerProfile
from app.models.user import Role, User
from app.services import company_service
from tests.conftest import auth_headers


# ---------- helpers ----------

def register_company(client, phone="9555555001", name="GreenGrow Agro"):
    headers, user = auth_headers(client, phone=phone, role="company")
    # complete company profile
    client.post("/api/onboarding/company/profile",
                headers=headers,
                json={"company_name": name, "business_type": "fertilizers"})
    return headers, user


def approve_via_service(app, company_profile_id, admin_uid):
    """Approve an existing (or newly-submitted) verification for a company."""
    with app.app_context():
        ver = CompanyVerification.query.filter_by(company_id=company_profile_id).first()
        if not ver:
            ver = company_service.submit_verification(
                company_profile_id,
                business_info={"gst": "29ABCDE1234F1Z5"},
            )
        return company_service.review_verification(ver.id, "approved", admin_uid)


# ---------- Company verification ----------

def test_company_cannot_list_products_until_verified(client, app):
    headers, user = register_company(client)
    res = client.post("/api/company/products", headers=headers, json={
        "name": "Urea Fertilizer", "category": "fertilizers", "price": 250,
    })
    assert res.status_code == 403
    assert "verified" in res.get_json()["error"].lower()


def test_verification_submit_and_approve(client, app):
    headers, user = register_company(client)
    # Submit verification
    res = client.post("/api/company/verification/submit", headers=headers, json={
        "business_info": {"gst": "29ABCDE1234F1Z5", "address": "Pune, MH"},
        "documents": [{"name": "GST Certificate", "url": "https://example.com/gst.pdf"}],
    })
    assert res.status_code == 201
    assert res.get_json()["verification"]["status"] == "pending"

    # Create an admin user to approve (idempotent)
    admin_uid = _make_admin(app, phone="9000000098")
    with app.app_context():
        cp = CompanyProfile.query.filter_by(user_id=user["id"]).first()
        company_profile_id = cp.id

    approve_via_service(app, company_profile_id, admin_uid)

    # Now company is verified — can list products
    res = client.post("/api/company/products", headers=headers, json={
        "name": "Urea Fertilizer", "category": "fertilizers", "price": 250,
        "inventory": {"quantity": 100, "unit": "kg"},
    })
    assert res.status_code == 201
    assert res.get_json()["product"]["name"] == "Urea Fertilizer"

    # Verification status reflects approved
    res = client.get("/api/company/verification", headers=headers)
    assert res.get_json()["company_verified"] is True


def test_duplicate_verification_submission_rejected(client, app):
    headers, user = register_company(client)
    client.post("/api/company/verification/submit", headers=headers,
                json={"business_info": {"gst": "29ABCDE"}})
    res = client.post("/api/company/verification/submit", headers=headers,
                      json={"business_info": {"gst": "29ABCDE"}})
    assert res.status_code == 400
    assert "in progress" in res.get_json()["error"].lower()


# ---------- Product CRUD + inventory ----------

def _make_admin(app, phone="9000000099"):
    """Create an admin user (idempotent per app). Returns admin uid."""
    with app.app_context():
        existing = User.query.filter_by(phone=phone).first()
        if existing:
            return existing.id
        admin = User(name="Admin", phone=phone, role=Role.ADMIN)
        admin.set_password("password123")
        _db.session.add(admin)
        _db.session.commit()
        return admin.id


def _verified_company(client, app, phone="9555555002"):
    """Register a company, get it verified, return (headers, user)."""
    headers, user = register_company(client, phone=phone)
    admin_uid = _make_admin(app)
    with app.app_context():
        cp = CompanyProfile.query.filter_by(user_id=user["id"]).first()
        cid = cp.id
    approve_via_service(app, cid, admin_uid)
    return headers, user


def test_product_crud_and_inventory(client, app):
    headers, _ = _verified_company(client, app)
    # Create
    res = client.post("/api/company/products", headers=headers, json={
        "name": "NPK 10-26-26", "category": "fertilizers", "price": 1200,
        "pack_sizes": ["25kg", "50kg"], "crops_supported": ["tomato", "wheat"],
        "safety_info": "Store in dry place. Keep away from children.",
        "inventory": {"quantity": 50, "unit": "bag"},
    })
    assert res.status_code == 201
    product = res.get_json()["product"]
    pid = product["id"]
    assert product["inventory"]["quantity"] == 50

    # List
    res = client.get("/api/company/products", headers=headers)
    assert len(res.get_json()["products"]) == 1

    # Update
    res = client.put(f"/api/company/products/{pid}", headers=headers, json={"price": 1300})
    assert res.get_json()["product"]["price"] == 1300

    # Update inventory
    res = client.put(f"/api/company/products/{pid}/inventory", headers=headers, json={"quantity": 80})
    assert res.get_json()["inventory"]["quantity"] == 80

    # Delete (soft)
    res = client.delete(f"/api/company/products/{pid}", headers=headers)
    assert res.status_code == 200
    with app.app_context():
        assert _db.session.get(Product, pid).active is False


def test_product_category_validation(client, app):
    headers, _ = _verified_company(client, app, phone="9555555003")
    res = client.post("/api/company/products", headers=headers, json={
        "name": "Bad Product", "category": "not_a_real_category", "price": 10,
    })
    assert res.status_code == 400


def test_company_isolation(client, app):
    """Company A cannot edit Company B's products."""
    h1, _ = _verified_company(client, app, phone="9555555010")
    h2, _ = _verified_company(client, app, phone="9555555011")
    res = client.post("/api/company/products", headers=h1, json={
        "name": "Company A Product", "category": "seeds", "price": 50,
        "inventory": {"quantity": 10, "unit": "kg"},
    })
    pid = res.get_json()["product"]["id"]
    # Company B tries to edit
    res = client.put(f"/api/company/products/{pid}", headers=h2, json={"price": 999})
    assert res.status_code == 404


# ---------- Farmer marketplace: browse, order, dispute, reviews ----------

def _setup_product_for_order(client, app, price=100, qty=20):
    """Create a verified company + product. Returns (company_headers, product, company_id)."""
    cheaders, _ = _verified_company(client, app, phone="9555555020")
    res = client.post("/api/company/products", headers=cheaders, json={
        "name": "Tomato Seeds", "category": "seeds", "price": price,
        "crops_supported": ["tomato"],
        "inventory": {"quantity": qty, "unit": "packet"},
    })
    product = res.get_json()["product"]
    company_id = product["company_id"]
    return cheaders, product, company_id


def test_browse_and_filter_products(client, app):
    _setup_product_for_order(client, app, price=100, qty=20)
    fheaders, _ = auth_headers(client, phone="9666666001", role="farmer")
    client.post("/api/onboarding/farmer/complete", headers=fheaders,
                json={"crop": "tomato", "location_label": "Pune, MH"})

    # Browse all
    res = client.get("/api/marketplace/products", headers=fheaders)
    assert res.status_code == 200
    assert res.get_json()["total"] >= 1

    # Filter by crop
    res = client.get("/api/marketplace/products?crop=tomato", headers=fheaders)
    products = res.get_json()["products"]
    assert all("tomato" in p["crops_supported"] for p in products)

    # Filter by category
    res = client.get("/api/marketplace/products?category=seeds", headers=fheaders)
    assert all(p["category"] == "seeds" for p in res.get_json()["products"])

    # Verified-only filter
    res = client.get("/api/marketplace/products?verified=1", headers=fheaders)
    assert all(p["company"]["verified"] is True for p in res.get_json()["products"])

    # Product detail includes company + verified badge
    res = client.get(f"/api/marketplace/products/{products[0]['id']}", headers=fheaders)
    assert res.get_json()["product"]["company"]["verified"] is True


def test_place_order_and_lifecycle(client, app):
    cheaders, product, company_id = _setup_product_for_order(client, app, price=100, qty=20)
    fheaders, _ = auth_headers(client, phone="9666666002", role="farmer")
    client.post("/api/onboarding/farmer/complete", headers=fheaders,
                json={"crop": "tomato", "location_label": "Pune, MH"})

    # Place order
    res = client.post("/api/marketplace/orders", headers=fheaders, json={
        "company_id": company_id,
        "items": [{"product_id": product["id"], "quantity": 5}],
        "shipping_address": "Farm house, Pune",
        "payment_method": "upi",
    })
    assert res.status_code == 201
    order = res.get_json()["order"]
    assert order["status"] == "placed"
    assert order["total_amount"] == 500  # 5 * 100
    assert order["payment_status"] == "pending"
    oid = order["id"]

    # Inventory decremented
    with app.app_context():
        inv = _db.session.get(Product, product["id"]).inventory
        assert inv.quantity == 15  # 20 - 5

    # Company advances: placed → confirmed → shipped → delivered
    for status in ("confirmed", "shipped", "delivered"):
        res = client.post(f"/api/company/orders/{oid}/status", headers=cheaders, json={"status": status})
        assert res.status_code == 200, res.get_json()
        assert res.get_json()["order"]["status"] == status

    # Delivered → payment_status = paid
    with app.app_context():
        assert _db.session.get(Order, oid).payment_status == "paid"

    # Farmer sees delivered order
    res = client.get("/api/marketplace/orders", headers=fheaders)
    assert res.get_json()["orders"][0]["status"] == "delivered"


def test_invalid_order_transition(client, app):
    cheaders, product, company_id = _setup_product_for_order(client, app, price=100, qty=20)
    fheaders, _ = auth_headers(client, phone="9666666003", role="farmer")
    client.post("/api/onboarding/farmer/complete", headers=fheaders,
                json={"crop": "tomato", "location_label": "Pune, MH"})
    res = client.post("/api/marketplace/orders", headers=fheaders, json={
        "company_id": company_id,
        "items": [{"product_id": product["id"], "quantity": 2}],
    })
    oid = res.get_json()["order"]["id"]
    # Cannot go placed → delivered directly
    res = client.post(f"/api/company/orders/{oid}/status", headers=cheaders, json={"status": "delivered"})
    assert res.status_code == 400


def test_insufficient_stock(client, app):
    _, product, company_id = _setup_product_for_order(client, app, price=100, qty=5)
    fheaders, _ = auth_headers(client, phone="9666666004", role="farmer")
    client.post("/api/onboarding/farmer/complete", headers=fheaders,
                json={"crop": "tomato", "location_label": "Pune, MH"})
    res = client.post("/api/marketplace/orders", headers=fheaders, json={
        "company_id": company_id,
        "items": [{"product_id": product["id"], "quantity": 100}],  # > stock
    })
    assert res.status_code == 400
    assert "stock" in res.get_json()["error"].lower()


def test_cross_company_order_rejected(client, app):
    _, product, company_id = _setup_product_for_order(client, app, price=100, qty=20)
    # Create a second company + product
    h2, _ = _verified_company(client, app, phone="9555555021")
    res2 = client.post("/api/company/products", headers=h2, json={
        "name": "Other Seeds", "category": "seeds", "price": 50,
        "inventory": {"quantity": 10, "unit": "packet"},
    })
    pid2 = res2.get_json()["product"]["id"]
    fheaders, _ = auth_headers(client, phone="9666666005", role="farmer")
    client.post("/api/onboarding/farmer/complete", headers=fheaders,
                json={"crop": "tomato", "location_label": "Pune, MH"})
    # Mix products from two companies in one order
    res = client.post("/api/marketplace/orders", headers=fheaders, json={
        "company_id": company_id,
        "items": [{"product_id": product["id"], "quantity": 1},
                  {"product_id": pid2, "quantity": 1}],
    })
    assert res.status_code == 400


def test_dispute_and_reviews(client, app):
    _, product, company_id = _setup_product_for_order(client, app, price=100, qty=20)
    fheaders, _ = auth_headers(client, phone="9666666006", role="farmer")
    client.post("/api/onboarding/farmer/complete", headers=fheaders,
                json={"crop": "tomato", "location_label": "Pune, MH"})
    res = client.post("/api/marketplace/orders", headers=fheaders, json={
        "company_id": company_id,
        "items": [{"product_id": product["id"], "quantity": 1}],
    })
    oid = res.get_json()["order"]["id"]
    # Dispute
    res = client.post(f"/api/marketplace/orders/{oid}/dispute", headers=fheaders,
                      json={"reason": "Defective seeds"})
    assert res.get_json()["order"]["payment_status"] == "disputed"

    # Add review
    res = client.post(f"/api/marketplace/products/{product['id']}/reviews", headers=fheaders,
                      json={"rating": 4, "review_text": "Good quality"})
    assert res.status_code == 201
    assert res.get_json()["review"]["rating"] == 4

    # Product detail shows aggregate rating
    res = client.get(f"/api/marketplace/products/{product['id']}", headers=fheaders)
    assert res.get_json()["product"]["avg_rating"] == 4.0
    assert res.get_json()["product"]["review_count"] == 1


def test_review_rating_validation(client, app):
    _, product, _ = _setup_product_for_order(client, app)
    fheaders, _ = auth_headers(client, phone="9666666007", role="farmer")
    client.post("/api/onboarding/farmer/complete", headers=fheaders,
                json={"crop": "tomato", "location_label": "Pune, MH"})
    res = client.post(f"/api/marketplace/products/{product['id']}/reviews", headers=fheaders,
                      json={"rating": 7})
    assert res.status_code == 400


# ---------- Equipment marketplace ----------

def test_equipment_listing_and_booking_flow(client, app):
    # Owner lists equipment
    oheaders, _ = auth_headers(client, phone="9777777001", role="farmer")
    client.post("/api/onboarding/farmer/complete", headers=oheaders,
                json={"crop": "wheat", "latitude": 18.52, "longitude": 73.85, "location_label": "Pune, MH"})
    res = client.post("/api/equipment", headers=oheaders, json={
        "machine_type": "tractor", "name": "John Deere 5050",
        "hourly_rate": 300, "daily_rate": 2000, "deposit": 1000,
        "latitude": 18.5204, "longitude": 73.8567, "location_label": "Pune, MH",
        "damage_policy": "Renters liable for damages beyond normal wear.",
    })
    assert res.status_code == 201
    listing = res.get_json()["listing"]
    lid = listing["id"]
    # Browse does NOT expose precise GPS
    assert "latitude" not in listing
    assert listing["location_label"] == "Pune, MH"

    # Renter browses + books
    rheaders, _ = auth_headers(client, phone="9777777002", role="farmer")
    client.post("/api/onboarding/farmer/complete", headers=rheaders,
                json={"crop": "wheat", "location_label": "Pune, MH"})
    start = datetime.now(timezone.utc)
    end = start + timedelta(days=2)
    res = client.post(f"/api/equipment/{lid}/book", headers=rheaders, json={
        "start_date": start.isoformat(), "end_date": end.isoformat(),
        "notes": "Need for harvesting",
    })
    assert res.status_code == 201
    booking = res.get_json()["booking"]
    bid = booking["id"]
    assert booking["status"] == "requested"
    # 3 days * 2000 = 6000
    assert booking["total_cost"] == 6000
    # Precise location NOT revealed until confirmed
    assert "latitude" not in booking["listing"]

    # Owner confirms → location revealed to both
    res = client.post(f"/api/equipment/bookings/{bid}/confirm", headers=oheaders, json={})
    assert res.status_code == 200
    confirmed = res.get_json()["booking"]
    assert confirmed["status"] == "confirmed"
    assert confirmed["listing"]["latitude"] == 18.5204

    # Renter can now see location too
    res = client.get("/api/equipment/bookings", headers=rheaders)
    rb = [b for b in res.get_json()["bookings"] if b["id"] == bid][0]
    assert rb["listing"]["latitude"] == 18.5204

    # Complete
    res = client.post(f"/api/equipment/bookings/{bid}/complete", headers=rheaders, json={})
    assert res.get_json()["booking"]["status"] == "completed"


def test_cannot_rent_own_equipment(client, app):
    oheaders, _ = auth_headers(client, phone="9777777010", role="farmer")
    client.post("/api/onboarding/farmer/complete", headers=oheaders,
                json={"crop": "wheat", "location_label": "Pune, MH"})
    res = client.post("/api/equipment", headers=oheaders, json={
        "machine_type": "tractor", "name": "My Tractor",
        "daily_rate": 1500, "location_label": "Pune, MH",
    })
    lid = res.get_json()["listing"]["id"]
    start = datetime.now(timezone.utc)
    end = start + timedelta(days=1)
    res = client.post(f"/api/equipment/{lid}/book", headers=oheaders, json={
        "start_date": start.isoformat(), "end_date": end.isoformat(),
    })
    assert res.status_code == 400
    assert "own" in res.get_json()["error"].lower()


def test_only_owner_confirms_booking(client, app):
    oheaders, _ = auth_headers(client, phone="9777777020", role="farmer")
    client.post("/api/onboarding/farmer/complete", headers=oheaders,
                json={"crop": "wheat", "location_label": "Pune, MH"})
    res = client.post("/api/equipment", headers=oheaders, json={
        "machine_type": "harvester", "name": "Combine Harvester",
        "daily_rate": 5000, "location_label": "Pune, MH",
    })
    lid = res.get_json()["listing"]["id"]
    rheaders, _ = auth_headers(client, phone="9777777021", role="farmer")
    client.post("/api/onboarding/farmer/complete", headers=rheaders,
                json={"crop": "wheat", "location_label": "Pune, MH"})
    start = datetime.now(timezone.utc)
    end = start + timedelta(days=1)
    bid = client.post(f"/api/equipment/{lid}/book", headers=rheaders, json={
        "start_date": start.isoformat(), "end_date": end.isoformat(),
    }).get_json()["booking"]["id"]
    # Renter (not owner) tries to confirm
    res = client.post(f"/api/equipment/bookings/{bid}/confirm", headers=rheaders, json={})
    assert res.status_code == 400


# ---------- Labor marketplace ----------

def test_labor_post_and_application_flow(client, app):
    # Farmer posts labor need
    fheaders, _ = auth_headers(client, phone="9888888001", role="farmer")
    client.post("/api/onboarding/farmer/complete", headers=fheaders,
                json={"crop": "tomato", "location_label": "Nashik, MH"})
    start = datetime.now(timezone.utc) + timedelta(days=3)
    end = start + timedelta(days=5)
    res = client.post("/api/labor", headers=fheaders, json={
        "title": "Harvest crew needed for 3 acres tomato",
        "labor_type": "harvest", "headcount": 5,
        "pay_rate": 400, "pay_unit": "per_day",
        "start_date": start.isoformat(), "end_date": end.isoformat(),
        "location_label": "Nashik, MH",
    })
    assert res.status_code == 201
    post = res.get_json()["post"]
    pid = post["id"]
    assert post["status"] == "open"

    # Another farmer (acting as labor contractor) applies
    aheaders, _ = auth_headers(client, phone="9888888002", role="farmer")
    client.post("/api/onboarding/farmer/complete", headers=aheaders,
                json={"crop": "tomato", "location_label": "Nashik, MH"})
    res = client.post(f"/api/labor/{pid}/apply", headers=aheaders, json={
        "applicant_name": "Labor Contractor Ravi",
        "applicant_phone": "9123456780",
        "experience": "10 years harvest crew management",
        "availability": "Available from next week",
    })
    assert res.status_code == 201
    aid = res.get_json()["application"]["id"]

    # Owner views post with applications (private to owner)
    res = client.get(f"/api/labor/{pid}", headers=fheaders)
    assert "applications" in res.get_json()["post"]
    assert len(res.get_json()["post"]["applications"]) == 1

    # Non-owner views post — no applications exposed
    res = client.get(f"/api/labor/{pid}", headers=aheaders)
    assert "applications" not in res.get_json()["post"]

    # Owner accepts → post becomes filled
    res = client.post(f"/api/labor/applications/{aid}/review", headers=fheaders,
                      json={"decision": "accepted"})
    assert res.get_json()["application"]["status"] == "accepted"
    with app.app_context():
        assert _db.session.get(LaborPost, pid).status == "filled"


def test_labor_application_review_permission(client, app):
    fheaders, _ = auth_headers(client, phone="9888888010", role="farmer")
    client.post("/api/onboarding/farmer/complete", headers=fheaders,
                json={"crop": "tomato", "location_label": "Nashik, MH"})
    res = client.post("/api/labor", headers=fheaders, json={
        "title": "Planting crew", "labor_type": "planting", "headcount": 3,
        "location_label": "Nashik, MH",
    })
    pid = res.get_json()["post"]["id"]
    aheaders, _ = auth_headers(client, phone="9888888011", role="farmer")
    client.post("/api/onboarding/farmer/complete", headers=aheaders,
                json={"crop": "tomato", "location_label": "Nashik, MH"})
    aid = client.post(f"/api/labor/{pid}/apply", headers=aheaders, json={
        "applicant_name": "Worker", "applicant_phone": "9123456781",
    }).get_json()["application"]["id"]
    # Non-owner tries to review
    res = client.post(f"/api/labor/applications/{aid}/review", headers=aheaders,
                      json={"decision": "accepted"})
    assert res.status_code == 400


# ---------- Role enforcement ----------

def test_company_routes_reject_farmers(client, app):
    fheaders, _ = auth_headers(client, phone="9999999001", role="farmer")
    res = client.get("/api/company", headers=fheaders)
    assert res.status_code == 403


def test_marketplace_routes_reject_companies(client, app):
    cheaders, _ = register_company(client, phone="9555555099")
    res = client.get("/api/marketplace/products", headers=cheaders)
    assert res.status_code == 403
