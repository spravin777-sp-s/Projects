from tests.conftest import auth_headers


def _make_farm(client, headers, name="Test Farm"):
    res = client.post("/api/farms", headers=headers, json={"name": name, "total_area_acres": 5})
    return res.get_json()["farm"]


def test_set_and_get_budget(client):
    headers, _ = auth_headers(client, phone="9000000031")
    res = client.post("/api/finance/budget", headers=headers, json={
        "total_budget": 100000, "expected_income": 150000, "expected_expenses": 80000,
    })
    assert res.status_code == 200
    assert res.get_json()["budget"]["total_budget"] == 100000

    res = client.get("/api/finance/budget", headers=headers)
    assert res.status_code == 200
    assert res.get_json()["budget"]["total_budget"] == 100000


def test_expense_crud(client):
    headers, _ = auth_headers(client, phone="9000000032")
    farm = _make_farm(client, headers)

    res = client.post("/api/finance/expenses", headers=headers, json={
        "amount": 5000, "category": "fertilizer", "description": "Urea", "farm_id": farm["id"],
    })
    assert res.status_code == 201
    expense_id = res.get_json()["expense"]["id"]

    res = client.get("/api/finance/expenses", headers=headers)
    assert len(res.get_json()["expenses"]) == 1

    res = client.delete(f"/api/finance/expenses/{expense_id}", headers=headers)
    assert res.status_code == 200

    res = client.get("/api/finance/expenses", headers=headers)
    assert len(res.get_json()["expenses"]) == 0


def test_income_crud(client):
    headers, _ = auth_headers(client, phone="9000000033")
    res = client.post("/api/finance/income", headers=headers, json={
        "amount": 25000, "source": "tomato sale", "description": "Market sale",
    })
    assert res.status_code == 201
    res = client.get("/api/finance/income", headers=headers)
    assert len(res.get_json()["income"]) == 1


def test_expense_validation(client):
    headers, _ = auth_headers(client, phone="9000000034")
    res = client.post("/api/finance/expenses", headers=headers, json={"amount": -100})
    assert res.status_code == 400


def test_finance_summary(client):
    headers, _ = auth_headers(client, phone="9000000035")
    client.post("/api/finance/budget", headers=headers, json={"total_budget": 100000})
    client.post("/api/finance/expenses", headers=headers, json={
        "amount": 5000, "category": "seeds",
    })
    client.post("/api/finance/expenses", headers=headers, json={
        "amount": 3000, "category": "labor",
    })
    client.post("/api/finance/income", headers=headers, json={"amount": 20000})

    res = client.get("/api/finance/summary", headers=headers)
    assert res.status_code == 200
    data = res.get_json()
    assert data["total_budget"] == 100000
    assert data["total_expenses"] == 8000
    assert data["total_income"] == 20000
    assert data["remaining"] == 92000
    assert data["profit"] == 12000
    assert data["expenses_by_category"]["seeds"] == 5000
    assert data["expenses_by_category"]["labor"] == 3000
