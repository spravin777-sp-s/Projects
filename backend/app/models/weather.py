from datetime import datetime, timezone

from app.extensions import db


class WeatherData(db.Model):
    """Cached weather snapshot for a farmer's location (lat/lon)."""

    __tablename__ = "weather_data"

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)

    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)

    # Current conditions
    temperature_c = db.Column(db.Float, nullable=True)
    feels_like_c = db.Column(db.Float, nullable=True)
    humidity_pct = db.Column(db.Float, nullable=True)
    rain_probability_pct = db.Column(db.Float, nullable=True)
    precipitation_mm = db.Column(db.Float, nullable=True)
    wind_speed_kmh = db.Column(db.Float, nullable=True)
    wind_direction_deg = db.Column(db.Float, nullable=True)
    uv_index = db.Column(db.Float, nullable=True)
    weather_code = db.Column(db.Integer, nullable=True)  # WMO code

    # JSON blobs for hourly/daily forecasts
    hourly = db.Column(db.Text, nullable=True)  # JSON string
    daily = db.Column(db.Text, nullable=True)  # JSON string

    fetched_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True
    )

    def to_dict(self):
        import json

        return {
            "id": self.id,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "temperature_c": self.temperature_c,
            "feels_like_c": self.feels_like_c,
            "humidity_pct": self.humidity_pct,
            "rain_probability_pct": self.rain_probability_pct,
            "precipitation_mm": self.precipitation_mm,
            "wind_speed_kmh": self.wind_speed_kmh,
            "wind_direction_deg": self.wind_direction_deg,
            "uv_index": self.uv_index,
            "weather_code": self.weather_code,
            "hourly": json.loads(self.hourly) if self.hourly else None,
            "daily": json.loads(self.daily) if self.daily else None,
            "fetched_at": self.fetched_at.isoformat() if self.fetched_at else None,
        }


class WeatherAlert(db.Model):
    """A weather-derived alert for the farmer's farm/fields."""

    __tablename__ = "weather_alerts"

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)

    alert_type = db.Column(db.String(40), nullable=False)
    # heavy_rain / frost / heatwave / high_wind / drought_risk
    title = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, nullable=True)
    priority = db.Column(db.String(10), nullable=False, default="medium")
    severity = db.Column(db.String(20), nullable=False, default="watch")
    # watch / warning / advisory
    is_active = db.Column(db.Boolean, default=True, nullable=False, index=True)
    field_id = db.Column(db.Integer, db.ForeignKey("fields.id"), nullable=True)

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "owner_id": self.owner_id,
            "alert_type": self.alert_type,
            "title": self.title,
            "body": self.body,
            "priority": self.priority,
            "severity": self.severity,
            "is_active": self.is_active,
            "field_id": self.field_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
