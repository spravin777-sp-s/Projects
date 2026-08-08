from tests.conftest import auth_headers


def test_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.get_json()["status"] == "ok"


def test_index(client):
    res = client.get("/")
    assert res.status_code == 200
    assert res.get_json()["phase"] == "4-india-differentiators"


def test_list_roles_excludes_admin(client):
    res = client.get("/api/auth/roles")
    assert res.status_code == 200
    roles = res.get_json()["roles"]
    assert "farmer" in roles
    assert "company" in roles
    assert "admin" not in roles


def test_register_validation(client):
    res = client.post("/api/auth/register", json={})
    assert res.status_code == 400

    res = client.post("/api/auth/register", json={
        "name": "X", "phone": "9000000000", "password": "pw", "role": "farmer"
    })
    assert res.status_code == 400  # name too short / pw too short

    res = client.post("/api/auth/register", json={
        "name": "Admin", "phone": "9000000001", "password": "password123", "role": "admin"
    })
    assert res.status_code == 400


def test_register_login_refresh_me(client):
    headers, user = auth_headers(client)
    assert user["role"] == "farmer"

    res = client.get("/api/auth/me", headers=headers)
    assert res.status_code == 200
    assert res.get_json()["user"]["phone"] == user["phone"]

    login = client.post("/api/auth/login", json={
        "phone": "9000000000", "password": "password123"
    })
    assert login.status_code == 200
    refresh_token = login.get_json()["refresh_token"]
    refresh = client.post("/api/auth/refresh", headers={
        "Authorization": f"Bearer {refresh_token}"
    })
    assert refresh.status_code == 200
    assert "access_token" in refresh.get_json()


def test_duplicate_phone_conflict(client):
    auth_headers(client, phone="9000000002")
    res = client.post("/api/auth/register", json={
        "name": "Dup", "phone": "9000000002", "password": "password123", "role": "farmer"
    })
    assert res.status_code == 409


def test_protected_requires_token(client):
    res = client.get("/api/auth/me")
    assert res.status_code in (401, 422)
