from tests.conftest import auth_headers


def _onboard_farmer(client, headers, lat=18.52, lon=73.85, crop="tomato"):
    """Complete farmer onboarding with a location so weather can fetch."""
    res = client.post("/api/onboarding/farmer/complete", headers=headers, json={
        "latitude": lat, "longitude": lon, "location_label": "Pune, MH", "crop": crop,
    })
    assert res.status_code == 200


def test_weather_current(client):
    headers, _ = auth_headers(client, phone="9000000021")
    _onboard_farmer(client, headers)
    res = client.get("/api/weather/current", headers=headers)
    # Live API may be unavailable in test env; accept 200 or 503
    assert res.status_code in (200, 503)
    if res.status_code == 200:
        w = res.get_json()["weather"]
        assert "temperature_c" in w
        assert "weather_description" in w


def test_weather_alerts_list(client):
    headers, _ = auth_headers(client, phone="9000000022")
    _onboard_farmer(client, headers)
    res = client.get("/api/weather/alerts", headers=headers)
    assert res.status_code == 200
    assert "alerts" in res.get_json()


def test_weather_map_data(client):
    headers, _ = auth_headers(client, phone="9000000023")
    _onboard_farmer(client, headers)
    res = client.get("/api/weather/map", headers=headers)
    assert res.status_code in (200, 503)
    if res.status_code == 200:
        data = res.get_json()
        assert "center" in data
        assert "current" in data
