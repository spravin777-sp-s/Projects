from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.extensions import db
from app.models.profile import FarmerProfile
from app.models.weather import WeatherAlert, WeatherData
from app.services.weather_service import describe_weather_code, get_weather_for_user
from app.utils.validators import uid_from_identity

weather_bp = Blueprint("weather", __name__)


def _get_location(uid):
    profile = FarmerProfile.query.filter_by(user_id=uid).first()
    if profile and profile.latitude is not None and profile.longitude is not None:
        return profile.latitude, profile.longitude
    return None, None


@weather_bp.route("/current", methods=["GET"])
@jwt_required()
def get_current_weather():
    uid = uid_from_identity(get_jwt_identity())
    lat, lon = _get_location(uid)
    force = request.args.get("refresh") == "1"

    # If no location on file, use India default (farmer can still see weather)
    data = get_weather_for_user(uid, lat, lon, force_refresh=force)
    if data is None:
        return jsonify({"error": "Weather data unavailable. Try again later."}), 503

    result = data.to_dict()
    desc, emoji = describe_weather_code(data.weather_code)
    result["weather_description"] = desc
    result["weather_emoji"] = emoji
    return jsonify({"weather": result})


@weather_bp.route("/alerts", methods=["GET"])
@jwt_required()
def list_weather_alerts():
    uid = uid_from_identity(get_jwt_identity())
    active_only = request.args.get("active") != "0"
    q = WeatherAlert.query.filter_by(owner_id=uid)
    if active_only:
        q = q.filter_by(is_active=True)
    alerts = q.order_by(WeatherAlert.created_at.desc()).all()
    return jsonify({"alerts": [a.to_dict() for a in alerts]})


@weather_bp.route("/map", methods=["GET"])
@jwt_required()
def weather_map_data():
    """Simplified weather map data: current conditions + daily for 7 days.

    In Phase 5 this becomes a 3D globe; here it's the 2D map fallback (spec Part F.3/N.6).
    """
    uid = uid_from_identity(get_jwt_identity())
    lat, lon = _get_location(uid)
    data = get_weather_for_user(uid, lat, lon)
    if data is None:
        return jsonify({"error": "Weather data unavailable"}), 503

    desc, emoji = describe_weather_code(data.weather_code)
    return jsonify({
        "center": {"lat": data.latitude, "lon": data.longitude},
        "current": {
            "temperature_c": data.temperature_c,
            "rain_probability_pct": data.rain_probability_pct,
            "wind_speed_kmh": data.wind_speed_kmh,
            "humidity_pct": data.humidity_pct,
            "weather_description": desc,
            "weather_emoji": emoji,
        },
        "daily": data.to_dict().get("daily"),
    })
