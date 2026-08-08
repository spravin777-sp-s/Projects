from tests.conftest import auth_headers


def _make_farm(client, headers, name="Green Valley Farm"):
    res = client.post("/api/farms", headers=headers, json={
        "name": name,
        "total_area_acres": 12.5,
        "ownership_type": "owned",
        "farming_method": "conventional",
    })
    assert res.status_code == 201
    return res.get_json()["farm"]


def test_farm_crud(client):
    headers, _ = auth_headers(client, phone="9666666666")
    farm = _make_farm(client, headers)
    fid = farm["id"]

    # list
    res = client.get("/api/farms", headers=headers)
    assert res.status_code == 200
    assert len(res.get_json()["farms"]) == 1

    # get
    res = client.get(f"/api/farms/{fid}", headers=headers)
    assert res.status_code == 200
    assert res.get_json()["farm"]["name"] == "Green Valley Farm"

    # update
    res = client.put(f"/api/farms/{fid}", headers=headers, json={"name": "Green Valley Updated"})
    assert res.status_code == 200
    assert res.get_json()["farm"]["name"] == "Green Valley Updated"

    # delete
    res = client.delete(f"/api/farms/{fid}", headers=headers)
    assert res.status_code == 200
    res = client.get(f"/api/farms/{fid}", headers=headers)
    assert res.status_code == 404


def test_field_and_crop_crud(client):
    headers, _ = auth_headers(client, phone="9777777777")
    farm = _make_farm(client, headers)
    fid = farm["id"]

    # create field
    res = client.post(f"/api/farms/{fid}/fields", headers=headers, json={
        "name": "North Field", "area_acres": 4.0, "soil_type": "loamy", "irrigation_type": "drip"
    })
    assert res.status_code == 201
    field = res.get_json()["field"]
    field_id = field["id"]
    assert field["name"] == "North Field"

    # get field
    res = client.get(f"/api/farms/{fid}/fields/{field_id}", headers=headers)
    assert res.status_code == 200

    # update field
    res = client.put(f"/api/farms/{fid}/fields/{field_id}", headers=headers, json={"area_acres": 4.5})
    assert res.status_code == 200
    assert res.get_json()["field"]["area_acres"] == 4.5

    # assign crop (step toward lifecycle; status planning)
    res = client.post(f"/api/farms/{fid}/fields/{field_id}/crops", headers=headers, json={
        "crop_name": "tomato", "variety": "Pusa Ruby", "season": "kharif"
    })
    assert res.status_code == 201
    assert res.get_json()["crop_assignment"]["crop_name"] == "tomato"
    assert res.get_json()["crop_assignment"]["status"] == "planning"

    # delete field cascades crop assignments
    res = client.delete(f"/api/farms/{fid}/fields/{field_id}", headers=headers)
    assert res.status_code == 200
    res = client.get(f"/api/farms/{fid}/fields/{field_id}", headers=headers)
    assert res.status_code == 404


def test_farm_isolation_between_users(client):
    headers_a, _ = auth_headers(client, phone="9888888888")
    headers_b, _ = auth_headers(client, phone="9999999999")

    farm = _make_farm(client, headers_a)
    fid = farm["id"]

    # user B cannot see user A's farm
    res = client.get(f"/api/farms/{fid}", headers=headers_b)
    assert res.status_code == 404

    # user B cannot update/delete either
    res = client.delete(f"/api/farms/{fid}", headers=headers_b)
    assert res.status_code == 404

    # farm still exists for owner
    res = client.get(f"/api/farms/{fid}", headers=headers_a)
    assert res.status_code == 200


def test_create_farm_validation(client):
    headers, _ = auth_headers(client, phone="9000000000")
    res = client.post("/api/farms", headers=headers, json={"name": ""})
    assert res.status_code == 400
