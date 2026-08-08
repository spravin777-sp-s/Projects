"""Tests for the AI layer: brief, recommendations, Q&A, closing-the-loop (Part G)."""

from tests.conftest import auth_headers


def _onboard_farmer(client, headers, lat=18.52, lon=73.85, crop="tomato"):
    res = client.post("/api/onboarding/farmer/complete", headers=headers, json={
        "latitude": lat, "longitude": lon, "location_label": "Pune, MH", "crop": crop,
    })
    assert res.status_code == 200


def _setup_farm_with_crop(client, headers, crop_name="tomato"):
    farm = client.post("/api/farms", headers=headers, json={"name": "Test Farm", "total_area_acres": 5}).get_json()["farm"]
    field = client.post(f"/api/farms/{farm['id']}/fields", headers=headers, json={"name": "North", "area_acres": 2}).get_json()["field"]
    client.post(f"/api/farms/{farm['id']}/fields/{field['id']}/crops", headers=headers, json={
        "crop_name": crop_name, "season": "kharif",
    })
    return farm, field


def test_ai_brief_empty_farm(client):
    headers, _ = auth_headers(client, phone="9000000101")
    res = client.get("/api/ai/brief", headers=headers)
    assert res.status_code == 200
    brief = res.get_json()["brief"]
    assert "lines" in brief
    assert "is_ai" in brief
    assert "reasoning" in brief
    assert brief["is_ai"] is False  # rule-based in dev
    # Should have at least a welcome line
    assert any("farm" in line.lower() for line in brief["lines"])


def test_ai_brief_with_data(client):
    headers, _ = auth_headers(client, phone="9000000102")
    _onboard_farmer(client, headers)
    _setup_farm_with_crop(client, headers)
    client.post("/api/tasks", headers=headers, json={"title": "Irrigate today", "task_type": "irrigation"})

    res = client.get("/api/ai/brief", headers=headers)
    assert res.status_code == 200
    brief = res.get_json()["brief"]
    # Should have multiple lines (weather, crops, tasks)
    assert len(brief["lines"]) >= 2
    # Each line should have a reasoning trace
    assert len(brief["reasoning"]) == len(brief["lines"])
    for r in brief["reasoning"]:
        assert "line" in r
        assert "reasoning" in r
        assert "epistemic_type" in r


def test_ai_brief_epistemic_types(client):
    """Every brief reasoning has an epistemic_type (Part N.5 AI Safety)."""
    headers, _ = auth_headers(client, phone="9000000103")
    _onboard_farmer(client, headers)
    _setup_farm_with_crop(client, headers)

    res = client.get("/api/ai/brief", headers=headers)
    brief = res.get_json()["brief"]
    valid_types = {"fact", "estimate", "prediction", "recommendation", "warning"}
    for r in brief["reasoning"]:
        assert r["epistemic_type"] in valid_types


def test_generate_recommendations(client):
    headers, _ = auth_headers(client, phone="9000000104")
    _onboard_farmer(client, headers)
    _setup_farm_with_crop(client, headers)

    res = client.post("/api/ai/recommendations/generate", headers=headers)
    assert res.status_code == 200
    recs = res.get_json()["recommendations"]
    # With active crops and no tasks, should get a monitoring recommendation
    assert isinstance(recs, list)
    if recs:
        rec = recs[0]
        assert "title" in rec
        assert "body" in rec
        assert "reasoning" in rec
        assert rec["status"] == "issued"
        assert rec["is_ai"] is False


def test_list_recommendations(client):
    headers, _ = auth_headers(client, phone="9000000105")
    _onboard_farmer(client, headers)
    _setup_farm_with_crop(client, headers)
    client.post("/api/ai/recommendations/generate", headers=headers)

    res = client.get("/api/ai/recommendations", headers=headers)
    assert res.status_code == 200
    assert "recommendations" in res.get_json()
    assert len(res.get_json()["recommendations"]) > 0


def test_accept_recommendation_creates_task(client):
    """Accepting a recommendation creates a task — closing the loop (Part G.3)."""
    headers, _ = auth_headers(client, phone="9000000106")
    _onboard_farmer(client, headers)
    _setup_farm_with_crop(client, headers)

    res = client.post("/api/ai/recommendations/generate", headers=headers)
    recs = res.get_json()["recommendations"]
    assert len(recs) > 0
    rec_id = recs[0]["id"]

    res = client.post(f"/api/ai/recommendations/{rec_id}/accept", headers=headers, json={"note": "Will do it"})
    assert res.status_code == 200
    data = res.get_json()
    assert data["recommendation"]["status"] == "accepted"
    assert data["recommendation"]["task_id"] is not None
    assert data["task"]["source"] == "ai"
    assert data["task"]["title"] == data["recommendation"]["title"]
    assert data["recommendation"]["farmer_note"] == "Will do it"


def test_ignore_recommendation(client):
    headers, _ = auth_headers(client, phone="9000000107")
    _onboard_farmer(client, headers)
    _setup_farm_with_crop(client, headers)

    res = client.post("/api/ai/recommendations/generate", headers=headers)
    rec_id = res.get_json()["recommendations"][0]["id"]

    res = client.post(f"/api/ai/recommendations/{rec_id}/ignore", headers=headers, json={"note": "Not needed"})
    assert res.status_code == 200
    assert res.get_json()["recommendation"]["status"] == "ignored"


def test_closing_the_loop_outcome(client):
    """Full loop: generate → accept → log outcome → memory updated (Part G.3)."""
    headers, _ = auth_headers(client, phone="9000000108")
    _onboard_farmer(client, headers)
    _setup_farm_with_crop(client, headers)

    # Generate
    res = client.post("/api/ai/recommendations/generate", headers=headers)
    rec_id = res.get_json()["recommendations"][0]["id"]

    # Accept
    client.post(f"/api/ai/recommendations/{rec_id}/accept", headers=headers)

    # Log outcome
    res = client.post(f"/api/ai/recommendations/{rec_id}/outcome", headers=headers, json={
        "outcome_type": "positive",
        "description": "Irrigation reduction prevented waterlogging",
        "observed_value": "no damage",
    })
    assert res.status_code == 200
    data = res.get_json()
    assert data["outcome"]["outcome_type"] == "positive"
    assert data["outcome"]["recommendation_was_correct"] is True
    assert data["recommendation"]["status"] == "completed"

    # Verify memory was updated with the lesson
    res = client.get("/api/ai/memory?scope=event", headers=headers)
    memories = res.get_json()["memory"]
    assert any("correct" in m["value"] for m in memories)


def test_ai_ask_question(client):
    headers, _ = auth_headers(client, phone="9000000109")
    _onboard_farmer(client, headers)
    _setup_farm_with_crop(client, headers)

    res = client.post("/api/ai/ask", headers=headers, json={"question": "What should I do today?"})
    assert res.status_code == 200
    data = res.get_json()
    assert "answer" in data
    assert "reasoning" in data
    assert "is_ai" in data
    assert "epistemic_type" in data
    assert data["is_ai"] is False


def test_ai_ask_crop_health(client):
    headers, _ = auth_headers(client, phone="9000000110")
    _onboard_farmer(client, headers)
    _setup_farm_with_crop(client, headers)

    res = client.post("/api/ai/ask", headers=headers, json={"question": "How is my crop?"})
    assert res.status_code == 200
    answer = res.get_json()["answer"]
    # Should mention no scans since none uploaded yet
    assert "scan" in answer.lower() or "no active crops" in answer.lower() or "crop" in answer.lower()


def test_ai_ask_validation(client):
    headers, _ = auth_headers(client, phone="9000000111")
    res = client.post("/api/ai/ask", headers=headers, json={"question": ""})
    assert res.status_code == 400


def test_ai_ask_long_question(client):
    headers, _ = auth_headers(client, phone="9000000112")
    res = client.post("/api/ai/ask", headers=headers, json={"question": "x" * 501})
    assert res.status_code == 400


def test_ai_memory_scopes(client):
    headers, _ = auth_headers(client, phone="9000000113")
    _onboard_farmer(client, headers)

    res = client.get("/api/ai/memory", headers=headers)
    assert res.status_code == 200
    assert "memory" in res.get_json()

    res = client.get("/api/ai/memory?scope=long_term", headers=headers)
    assert res.status_code == 200


def test_recommendation_isolation(client):
    """One farmer can't accept another farmer's recommendation."""
    headers_a, _ = auth_headers(client, phone="9000000114")
    headers_b, _ = auth_headers(client, phone="9000000115")
    _onboard_farmer(client, headers_a)
    _setup_farm_with_crop(client, headers_a)

    res = client.post("/api/ai/recommendations/generate", headers=headers_a)
    rec_id = res.get_json()["recommendations"][0]["id"]

    res = client.post(f"/api/ai/recommendations/{rec_id}/accept", headers=headers_b)
    assert res.status_code == 404
