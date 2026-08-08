from datetime import datetime, timedelta, timezone

from tests.conftest import auth_headers


def test_create_and_list_task(client):
    headers, _ = auth_headers(client, phone="9000000001")
    due = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()

    res = client.post("/api/tasks", headers=headers, json={
        "title": "Irrigate tomato field",
        "task_type": "irrigation",
        "priority": "high",
        "due_at": due,
        "notes": "Before the heat",
    })
    assert res.status_code == 201
    task = res.get_json()["task"]
    assert task["title"] == "Irrigate tomato field"
    assert task["status"] == "pending"
    assert task["priority"] == "high"
    assert task["source"] == "manual"

    res = client.get("/api/tasks", headers=headers)
    assert res.status_code == 200
    assert len(res.get_json()["tasks"]) == 1


def test_complete_task(client):
    headers, _ = auth_headers(client, phone="9000000002")
    res = client.post("/api/tasks", headers=headers, json={"title": "Inspect crop"})
    task_id = res.get_json()["task"]["id"]

    res = client.post(f"/api/tasks/{task_id}/complete", headers=headers)
    assert res.status_code == 200
    assert res.get_json()["task"]["status"] == "completed"
    assert res.get_json()["task"]["completed_at"] is not None


def test_update_task(client):
    headers, _ = auth_headers(client, phone="9000000003")
    res = client.post("/api/tasks", headers=headers, json={"title": "Spray fertilizer"})
    task_id = res.get_json()["task"]["id"]

    res = client.put(f"/api/tasks/{task_id}", headers=headers, json={
        "title": "Spray fertilizer (updated)", "priority": "critical", "status": "scheduled",
    })
    assert res.status_code == 200
    assert res.get_json()["task"]["title"] == "Spray fertilizer (updated)"
    assert res.get_json()["task"]["priority"] == "critical"
    assert res.get_json()["task"]["status"] == "scheduled"


def test_task_validation(client):
    headers, _ = auth_headers(client, phone="9000000004")
    res = client.post("/api/tasks", headers=headers, json={"title": ""})
    assert res.status_code == 400


def test_task_isolation(client):
    headers_a, _ = auth_headers(client, phone="9000000005")
    headers_b, _ = auth_headers(client, phone="9000000006")
    res = client.post("/api/tasks", headers=headers_a, json={"title": "Private task"})
    task_id = res.get_json()["task"]["id"]

    # user B can't see or touch user A's task
    res = client.put(f"/api/tasks/{task_id}", headers=headers_b, json={"title": "hacked"})
    assert res.status_code == 404
    res = client.delete(f"/api/tasks/{task_id}", headers=headers_b)
    assert res.status_code == 404


def test_today_filter(client):
    headers, _ = auth_headers(client, phone="9000000007")
    # task due today
    client.post("/api/tasks", headers=headers, json={
        "title": "Today task", "due_at": datetime.now(timezone.utc).isoformat(),
    })
    # task due next week
    client.post("/api/tasks", headers=headers, json={
        "title": "Future task",
        "due_at": (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(),
    })

    res = client.get("/api/tasks?today=1", headers=headers)
    assert res.status_code == 200
    titles = [t["title"] for t in res.get_json()["tasks"]]
    assert "Today task" in titles
    assert "Future task" not in titles
