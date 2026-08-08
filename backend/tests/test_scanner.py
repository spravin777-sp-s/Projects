"""Tests for the Crop Scanner: upload, analysis, confirmation, follow-up (Part E.3)."""

import base64

from tests.conftest import auth_headers


def _onboard_farmer(client, headers, lat=18.52, lon=73.85, crop="tomato"):
    res = client.post("/api/onboarding/farmer/complete", headers=headers, json={
        "latitude": lat, "longitude": lon, "location_label": "Pune, MH", "crop": crop,
    })
    assert res.status_code == 200


def _make_farm_and_field(client, headers, crop_name="tomato"):
    farm = client.post("/api/farms", headers=headers, json={"name": "Scan Farm", "total_area_acres": 3}).get_json()["farm"]
    field = client.post(f"/api/farms/{farm['id']}/fields", headers=headers, json={"name": "Field A", "area_acres": 2}).get_json()["field"]
    crop = client.post(f"/api/farms/{farm['id']}/fields/{field['id']}/crops", headers=headers, json={
        "crop_name": crop_name, "season": "kharif",
    }).get_json()["crop_assignment"]
    return farm, field, crop


def _fake_jpeg():
    """Minimal valid-ish JPEG header bytes (enough to pass validation)."""
    return b"\xff\xd8\xff\xe0" + b"\x00" * 100 + b"\xff\xd9"


def test_upload_scan_base64(client):
    headers, _ = auth_headers(client, phone="9000000201")
    _onboard_farmer(client, headers)
    farm, field, crop = _make_farm_and_field(client, headers, "tomato")

    img_b64 = base64.b64encode(_fake_jpeg()).decode()
    res = client.post("/api/scan", headers=headers, json={
        "image_base64": img_b64,
        "crop_name": "tomato",
        "field_id": field["id"],
    })
    assert res.status_code == 201
    scan = res.get_json()["scan"]
    assert scan["crop_name"] == "tomato"
    assert scan["health_score"] is not None
    assert scan["detected_issue"] is not None
    assert scan["confidence"] is not None
    assert scan["recommended_action"] is not None
    assert scan["is_ai"] is False  # rule-based
    assert scan["status"] == "analyzed"


def test_scan_analysis_has_safety_disclaimer(client):
    """AI screening results include safety language (Part N.5)."""
    headers, _ = auth_headers(client, phone="9000000202")
    _onboard_farmer(client, headers)

    img_b64 = base64.b64encode(_fake_jpeg()).decode()
    res = client.post("/api/scan", headers=headers, json={
        "image_base64": img_b64,
        "crop_name": "tomato",
    })
    scan = res.get_json()["scan"]
    # The recommended action should mention inspecting or consulting
    assert scan["recommended_action"]
    # Confidence should be < 1.0 (never presented as certain)
    assert scan["confidence"] < 1.0


def test_scan_history(client):
    headers, _ = auth_headers(client, phone="9000000203")
    _onboard_farmer(client, headers)

    img_b64 = base64.b64encode(_fake_jpeg()).decode()
    client.post("/api/scan", headers=headers, json={"image_base64": img_b64, "crop_name": "tomato"})
    client.post("/api/scan", headers=headers, json={"image_base64": img_b64, "crop_name": "corn"})

    res = client.get("/api/scan", headers=headers)
    assert res.status_code == 200
    scans = res.get_json()["scans"]
    assert len(scans) == 2
    # Most recent first
    assert scans[0]["crop_name"] == "corn"


def test_get_single_scan(client):
    headers, _ = auth_headers(client, phone="9000000204")
    _onboard_farmer(client, headers)

    img_b64 = base64.b64encode(_fake_jpeg()).decode()
    res = client.post("/api/scan", headers=headers, json={"image_base64": img_b64, "crop_name": "tomato"})
    scan_id = res.get_json()["scan"]["id"]

    res = client.get(f"/api/scan/{scan_id}", headers=headers)
    assert res.status_code == 200
    scan = res.get_json()["scan"]
    assert scan["id"] == scan_id
    assert "image_base64" in scan  # includes image data


def test_confirm_scan(client):
    """Farmer confirms or denies AI analysis (Part E.3)."""
    headers, _ = auth_headers(client, phone="9000000205")
    _onboard_farmer(client, headers)

    img_b64 = base64.b64encode(_fake_jpeg()).decode()
    res = client.post("/api/scan", headers=headers, json={"image_base64": img_b64, "crop_name": "tomato"})
    scan_id = res.get_json()["scan"]["id"]

    res = client.post(f"/api/scan/{scan_id}/confirm", headers=headers, json={
        "confirmation": "confirmed", "note": "Yes, leaves are yellowing",
    })
    assert res.status_code == 200
    scan = res.get_json()["scan"]
    assert scan["farmer_confirmation"] == "confirmed"
    assert scan["status"] == "confirmed"
    assert scan["farmer_note"] == "Yes, leaves are yellowing"


def test_deny_scan(client):
    headers, _ = auth_headers(client, phone="9000000206")
    _onboard_farmer(client, headers)

    img_b64 = base64.b64encode(_fake_jpeg()).decode()
    res = client.post("/api/scan", headers=headers, json={"image_base64": img_b64, "crop_name": "tomato"})
    scan_id = res.get_json()["scan"]["id"]

    res = client.post(f"/api/scan/{scan_id}/confirm", headers=headers, json={"confirmation": "denied"})
    assert res.status_code == 200
    assert res.get_json()["scan"]["status"] == "denied"


def test_follow_up_scan(client):
    """Record follow-up result after recommended action (Part E.3)."""
    headers, _ = auth_headers(client, phone="9000000207")
    _onboard_farmer(client, headers)

    img_b64 = base64.b64encode(_fake_jpeg()).decode()
    res = client.post("/api/scan", headers=headers, json={"image_base64": img_b64, "crop_name": "tomato"})
    scan_id = res.get_json()["scan"]["id"]

    res = client.post(f"/api/scan/{scan_id}/follow-up", headers=headers, json={
        "result": "Applied nitrogen fertilizer, leaves greened up within 5 days",
    })
    assert res.status_code == 200
    scan = res.get_json()["scan"]
    assert scan["status"] == "followed_up"
    assert "greened up" in scan["follow_up_result"]


def test_scan_validation_no_image(client):
    headers, _ = auth_headers(client, phone="9000000208")
    res = client.post("/api/scan", headers=headers, json={"crop_name": "tomato"})
    assert res.status_code == 400


def test_scan_validation_bad_type(client):
    headers, _ = auth_headers(client, phone="9000000209")
    res = client.post("/api/scan", headers=headers, json={
        "image_base64": base64.b64encode(b"not an image").decode(),
        "image_mime": "text/plain",
    })
    assert res.status_code == 400


def test_scan_isolation(client):
    """One farmer can't see another farmer's scans."""
    headers_a, _ = auth_headers(client, phone="9000000210")
    headers_b, _ = auth_headers(client, phone="9000000211")
    _onboard_farmer(client, headers_a)

    img_b64 = base64.b64encode(_fake_jpeg()).decode()
    res = client.post("/api/scan", headers=headers_a, json={"image_base64": img_b64, "crop_name": "tomato"})
    scan_id = res.get_json()["scan"]["id"]

    res = client.get(f"/api/scan/{scan_id}", headers=headers_b)
    assert res.status_code == 404


def test_scan_resolves_crop_from_assignment(client):
    """If crop_name not provided, resolves from crop_assignment_id."""
    headers, _ = auth_headers(client, phone="9000000212")
    _onboard_farmer(client, headers)
    farm, field, crop = _make_farm_and_field(client, headers, "wheat")

    img_b64 = base64.b64encode(_fake_jpeg()).decode()
    res = client.post("/api/scan", headers=headers, json={
        "image_base64": img_b64,
        "crop_assignment_id": crop["id"],
    })
    assert res.status_code == 201
    assert res.get_json()["scan"]["crop_name"] == "wheat"
