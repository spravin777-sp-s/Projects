"""Weather service: fetches live data from Open-Meteo (free, no API key) and caches it.

Open-Meteo docs: https://open-meteo.com/en/docs
Endpoint: https://api.open-meteo.com/v1/forecast
"""

import json
import logging
from datetime import datetime, timedelta, timezone

import requests

from app.extensions import db
from app.models.weather import WeatherAlert, WeatherData

logger = logging.getLogger(__name__)

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
CACHE_TTL_MINUTES = 15  # refresh weather at most every 15 minutes


def _fetch_open_meteo(latitude, longitude):
    """Fetch current + hourly + daily forecast from Open-Meteo.

    Returns a dict with current conditions and JSON-serialized hourly/daily blobs,
    or None if the API call fails.
    """
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": (
            "temperature_2m,relative_humidity_2m,apparent_temperature,"
            "precipitation,weather_code,wind_speed_10m,wind_direction_10m,uv_index"
        ),
        "hourly": "temperature_2m,precipitation_probability,weather_code,wind_speed_10m",
        "daily": (
            "weather_code,temperature_2m_max,temperature_2m_min,"
            "precipitation_probability_max,wind_speed_10m_max,uv_index_max"
        ),
        "timezone": "auto",
        "forecast_days": 7,
    }
    try:
        resp = requests.get(OPEN_METEO_URL, params=params, timeout=8)
        resp.raise_for_status()
        return resp.json()
    except (requests.RequestException, ValueError) as exc:
        logger.warning("Open-Meteo fetch failed for (%s, %s): %s", latitude, longitude, exc)
        return None


def _build_alerts(owner_id, weather_data):
    """Generate simple rule-based weather alerts from the fetched data.

    No AI yet (Phase 2) — these are threshold rules per spec Part F.2.
    Returns a list of unsaved WeatherAlert objects.
    """
    alerts = []
    daily = weather_data.daily_blob_dict()
    current = weather_data

    # Heavy rain risk: tomorrow's rain probability >= 60%
    if daily and len(daily.get("time", [])) > 1:
        tomorrow_rain = daily.get("precipitation_probability_max", [None, None])
        if len(tomorrow_rain) > 1 and tomorrow_rain[1] is not None and tomorrow_rain[1] >= 60:
            alerts.append(WeatherAlert(
                owner_id=owner_id,
                alert_type="heavy_rain",
                title="Heavy Rain Risk",
                body=(
                    f"Rain probability is {int(tomorrow_rain[1])}% tomorrow. "
                    "Recommended: avoid irrigation today, check drainage, "
                    "delay fertilizer application."
                ),
                priority="high",
                severity="warning",
            ))

    # Heatwave: max temp >= 40°C in next 3 days
    if daily and len(daily.get("temperature_2m_max", [])) >= 3:
        maxes = daily["temperature_2m_max"][:3]
        if any(m is not None and m >= 40 for m in maxes):
            alerts.append(WeatherAlert(
                owner_id=owner_id,
                alert_type="heatwave",
                title="Heatwave Alert",
                body=(
                    "Temperatures above 40°C expected in the next 3 days. "
                    "Increase irrigation frequency and shade vulnerable crops."
                ),
                priority="high",
                severity="warning",
            ))

    # High wind: current wind > 35 km/h
    if current.wind_speed_kmh and current.wind_speed_kmh >= 35:
        alerts.append(WeatherAlert(
            owner_id=owner_id,
            alert_type="high_wind",
            title="High Wind Warning",
            body=(
                f"Current wind speed is {int(current.wind_speed_kmh)} km/h. "
                "Delay spraying operations and secure loose equipment."
            ),
            priority="medium",
            severity="advisory",
        ))

    return alerts


def _to_aware(dt):
    """Ensure a datetime is timezone-aware (assume UTC if naive). SQLite strips tzinfo."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def get_weather_for_user(user_id, latitude, longitude, force_refresh=False):
    """Get cached weather for a user, refreshing from Open-Meteo if stale.

    Returns the WeatherData object (may be None if fetch fails and no cache exists).
    Also refreshes rule-based weather alerts on each successful fetch.
    """
    if latitude is None or longitude is None:
        # Fallback to a default location (India center) if farmer skipped GPS
        latitude, longitude = 22.0, 78.0

    cached = WeatherData.query.filter_by(owner_id=user_id).first()
    now = datetime.now(timezone.utc)

    is_stale = (
        cached is None
        or cached.latitude != latitude
        or cached.longitude != longitude
        or cached.fetched_at is None
        or now - _to_aware(cached.fetched_at) > timedelta(minutes=CACHE_TTL_MINUTES)
    )

    if not is_stale and not force_refresh:
        return cached

    raw = _fetch_open_meteo(latitude, longitude)
    if raw is None:
        # Return stale cache if we have one, else None
        return cached

    current = raw.get("current", {})
    hourly = raw.get("hourly")
    daily = raw.get("daily")

    if cached is None:
        cached = WeatherData(owner_id=user_id, latitude=latitude, longitude=longitude)
        db.session.add(cached)

    cached.latitude = latitude
    cached.longitude = longitude
    cached.temperature_c = current.get("temperature_2m")
    cached.feels_like_c = current.get("apparent_temperature")
    cached.humidity_pct = current.get("relative_humidity_2m")
    cached.rain_probability_pct = (
        hourly.get("precipitation_probability", [None])[0]
        if hourly and hourly.get("precipitation_probability") else None
    )
    cached.precipitation_mm = current.get("precipitation")
    cached.wind_speed_kmh = current.get("wind_speed_10m")
    cached.wind_direction_deg = current.get("wind_direction_10m")
    cached.uv_index = current.get("uv_index")
    cached.weather_code = current.get("weather_code")
    cached.hourly = json.dumps(hourly) if hourly else None
    cached.daily = json.dumps(daily) if daily else None
    cached.fetched_at = now

    # Attach a helper for alert generation
    cached.daily_blob_dict = lambda: daily if daily else None

    db.session.flush()

    # Refresh alerts: deactivate old ones of same types, add new active ones
    new_alerts = _build_alerts(user_id, cached)
    if new_alerts:
        new_types = {a.alert_type for a in new_alerts}
        WeatherAlert.query.filter_by(
            owner_id=user_id, is_active=True
        ).filter(WeatherAlert.alert_type.in_(new_types)).update(
            {"is_active": False}, synchronize_session=False
        )
        for alert in new_alerts:
            db.session.add(alert)

    db.session.commit()
    return cached


# WMO weather code → human-readable description
WMO_CODES = {
    0: ("Clear sky", "☀️"),
    1: ("Mainly clear", "🌤️"),
    2: ("Partly cloudy", "⛅"),
    3: ("Overcast", "☁️"),
    45: ("Fog", "🌫️"),
    48: ("Depositing rime fog", "🌫️"),
    51: ("Light drizzle", "🌦️"),
    53: ("Moderate drizzle", "🌦️"),
    55: ("Dense drizzle", "🌧️"),
    56: ("Light freezing drizzle", "🌧️"),
    57: ("Dense freezing drizzle", "🌧️"),
    61: ("Slight rain", "🌦️"),
    63: ("Moderate rain", "🌧️"),
    65: ("Heavy rain", "🌧️"),
    66: ("Light freezing rain", "🌧️"),
    67: ("Heavy freezing rain", "🌧️"),
    71: ("Slight snow fall", "🌨️"),
    73: ("Moderate snow fall", "🌨️"),
    75: ("Heavy snow fall", "❄️"),
    77: ("Snow grains", "🌨️"),
    80: ("Slight rain showers", "🌦️"),
    81: ("Moderate rain showers", "🌧️"),
    82: ("Violent rain showers", "⛈️"),
    85: ("Slight snow showers", "🌨️"),
    86: ("Heavy snow showers", "❄️"),
    95: ("Thunderstorm", "⛈️"),
    96: ("Thunderstorm with slight hail", "⛈️"),
    99: ("Thunderstorm with heavy hail", "⛈️"),
}


def describe_weather_code(code):
    """Return (description, emoji) for a WMO weather code."""
    if code is None:
        return ("Unknown", "❓")
    return WMO_CODES.get(code, ("Unknown", "❓"))
