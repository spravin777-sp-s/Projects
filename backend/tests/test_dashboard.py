from tests.conftest import auth_headers


def _onboard_farmer(client, headers, lat=18.52, lon=73.85, crop="tomato"):
    res = client.post("/api/onboarding/farmer/complete", headers=headers, json={
        "latitude": lat, "longitude": lon, "location_label": "Pune, MH", "crop": crop,
    })
    assert res.status_code == 200


def _make_farm(client, headers, name="Test Farm"):
    res = client.post("/api/farms", headers=headers, json={"name": name, "total_area_acres": 5})
    return res.get_json()["farm"]


def _make_field(client, headers, farm_id, name="North"):
    res = client.post(f"/api/farms/{farm_id}/fields", headers=headers, json={
        "name": name, "area_acres": 2, "soil_type": "loamy", "irrigation_type": "drip",
    })
    return res.get_json()["field"]


def test_dashboard_empty_farmer(client):
    headers, _ = auth_headers(client, phone="9000000041")
    _onboard_farmer(client, headers)
    res = client.get("/api/dashboard", headers=headers)
    assert res.status_code == 200
    data = res.get_json()
    assert data["farm_stats"]["farm_count"] == 0
    assert data["farm_stats"]["field_count"] == 0
    assert "brief" in data
    assert data["brief"]["is_ai"] is False
    # weather may or may not be available depending on network
    assert "weather" in data


def test_dashboard_with_farm_and_tasks(client):
    headers, _ = auth_headers(client, phone="9000000042")
    _onboard_farmer(client, headers)
    farm = _make_farm(client, headers)
    field = _make_field(client, headers, farm["id"])

    # assign a crop
    client.post(f"/api/farms/{farm['id']}/fields/{field['id']}/crops", headers=headers, json={
        "crop_name": "tomato", "season": "kharif",
    })

    # create a task
    client.post("/api/tasks", headers=headers, json={
        "title": "Irrigate today", "task_type": "irrigation", "farm_id": farm["id"],
    })

    # set a budget and add an expense
    client.post("/api/finance/budget", headers=headers, json={"total_budget": 50000})
    client.post("/api/finance/expenses", headers=headers, json={
        "amount": 2000, "category": "seeds",
    })
    client.post("/api/finance/income", headers=headers, json={"amount": 10000})

    res = client.get("/api/dashboard", headers=headers)
    assert res.status_code == 200
    data = res.get_json()

    assert data["farm_stats"]["farm_count"] == 1
    assert data["farm_stats"]["field_count"] == 1
    assert data["farm_stats"]["active_crop_count"] == 1
    assert len(data["tasks_today"]) == 1
    assert data["task_counts"]["pending"] >= 1
    assert data["finance"]["total_budget"] == 50000
    assert data["finance"]["total_expenses"] == 2000
    assert data["finance"]["total_income"] == 10000
    assert data["finance"]["profit"] == 8000
    assert any("tomato" in line for line in data["brief"]["lines"])


def test_dashboard_requires_auth(client):
    res = client.get("/api/dashboard")
    assert res.status_code == 401
