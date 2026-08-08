from tests.conftest import auth_headers


def test_crops_list(client):
    res = client.get("/api/onboarding/crops")
    assert res.status_code == 200
    data = res.get_json()
    assert "tomato" in data["crops"]
    assert data["not_sure"] == "not_sure"


def test_complete_farmer_onboarding(client):
    headers, _user = auth_headers(client, phone="9111111111")

    # missing crop
    res = client.post("/api/onboarding/farmer/complete", headers=headers, json={
        "latitude": 12.97, "longitude": 77.59
    })
    assert res.status_code == 400

    # bad crop
    res = client.post("/api/onboarding/farmer/complete", headers=headers, json={
        "crop": "space-tomato"
    })
    assert res.status_code == 400

    # GPS optional + valid crop
    res = client.post("/api/onboarding/farmer/complete", headers=headers, json={
        "crop": "tomato", "location_label": "Bengaluru, KA"
    })
    assert res.status_code == 200, res.get_json()
    body = res.get_json()
    assert body["profile"]["onboarding_complete"] is True
    assert body["profile"]["onboarding_crop"] == "tomato"
    assert body["next"] == "/farmer"


def test_not_sure_crop_allowed(client):
    headers, _ = auth_headers(client, phone="9222222222")
    res = client.post("/api/onboarding/farmer/complete", headers=headers, json={"crop": "not_sure"})
    assert res.status_code == 200
    assert res.get_json()["profile"]["onboarding_crop"] == "not_sure"


def test_onboarding_requires_farmer_role(client):
    headers, _ = auth_headers(client, phone="9333333333", role="company")
    res = client.post("/api/onboarding/farmer/complete", headers=headers, json={"crop": "tomato"})
    assert res.status_code == 403


def test_get_farmer_profile(client):
    headers, _ = auth_headers(client, phone="9444444444")
    res = client.get("/api/onboarding/farmer/profile", headers=headers)
    assert res.status_code == 200
    assert res.get_json()["onboarding_complete"] is False


def test_company_onboarding(client):
    headers, _ = auth_headers(client, phone="9555555555", role="company")
    res = client.post("/api/onboarding/company/profile", headers=headers, json={
        "company_name": "AgriCo", "business_type": "manufacturer"
    })
    assert res.status_code == 200
    assert res.get_json()["profile"]["company_name"] == "AgriCo"
