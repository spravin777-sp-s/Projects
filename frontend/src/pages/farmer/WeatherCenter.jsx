import { useEffect, useState } from "react";
import { getCurrentWeather, getWeatherAlerts } from "../../api/endpoints";

function fmtDay(iso) {
  if (!iso) return "";
  return new Date(iso).toLocaleDateString("en-IN", { weekday: "short", day: "numeric" });
}

export default function WeatherCenter() {
  const [weather, setWeather] = useState(null);
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = () => {
    setLoading(true);
    Promise.all([getCurrentWeather(), getWeatherAlerts()])
      .then(([w, a]) => { setWeather(w); setAlerts(a); })
      .catch((e) => setError(e.response?.data?.error || "Weather unavailable"))
      .finally(() => setLoading(false));
  };

  useEffect(() => { load(); }, []);

  if (loading) return <p className="muted">Loading weather…</p>;
  if (error) return (
    <div>
      <p className="error">{error}</p>
      <button className="btn secondary" style={{ width: "auto" }} onClick={load}>Retry</button>
    </div>
  );

  const w = weather;
  const daily = w?.daily;
  const hourly = w?.hourly;

  return (
    <div>
      <div className="dash-head">
        <div>
          <h1 className="page-title">Weather Center</h1>
          <p className="page-sub">What does this weather mean for your farm?</p>
        </div>
        <button className="btn secondary" style={{ width: "auto" }} onClick={load}>↻ Refresh</button>
      </div>

      {/* Current conditions */}
      <div className="weather-hero">
        <div className="weather-main">
          <span className="weather-emoji">{w?.weather_emoji}</span>
          <div>
            <div className="weather-temp">{w?.temperature_c != null ? `${Math.round(w.temperature_c)}°C` : "—"}</div>
            <div className="weather-desc">{w?.weather_description}</div>
          </div>
        </div>
        <div className="weather-meta">
          <div>Feels like: <strong>{w?.feels_like_c != null ? `${Math.round(w.feels_like_c)}°C` : "—"}</strong></div>
          <div>Humidity: <strong>{w?.humidity_pct != null ? `${Math.round(w.humidity_pct)}%` : "—"}</strong></div>
          <div>Rain prob: <strong>{w?.rain_probability_pct != null ? `${Math.round(w.rain_probability_pct)}%` : "—"}</strong></div>
          <div>Wind: <strong>{w?.wind_speed_kmh != null ? `${Math.round(w.wind_speed_kmh)} km/h` : "—"}</strong></div>
          <div>UV index: <strong>{w?.uv_index != null ? Math.round(w.uv_index) : "—"}</strong></div>
          <div className="muted" style={{ fontSize: 12 }}>Updated: {w?.fetched_at ? new Date(w.fetched_at).toLocaleTimeString("en-IN") : "—"}</div>
        </div>
      </div>

      {/* Alerts */}
      {alerts.length > 0 && (
        <div className="panel" style={{ marginTop: 16 }}>
          <h3>⚠ Active Alerts</h3>
          <ul className="list">
            {alerts.map((a) => (
              <li key={a.id}>
                <div>
                  <strong>{a.title}</strong>
                  <p className="muted" style={{ fontSize: 13, margin: "2px 0 0" }}>{a.body}</p>
                  <span className="est-tag">{a.severity}</span>
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* 7-day forecast */}
      {daily && daily.time && (
        <div className="panel" style={{ marginTop: 16 }}>
          <h3>7-Day Forecast</h3>
          <div className="forecast-grid">
            {daily.time.slice(0, 7).map((day, i) => (
              <div key={i} className="forecast-day">
                <div className="forecast-date">{fmtDay(day)}</div>
                <div className="forecast-temps">
                  <strong>{daily.temperature_2m_max?.[i] != null ? `${Math.round(daily.temperature_2m_max[i])}°` : "—"}</strong>
                  <span className="muted">{daily.temperature_2m_min?.[i] != null ? `${Math.round(daily.temperature_2m_min[i])}°` : "—"}</span>
                </div>
                <div className="muted" style={{ fontSize: 11 }}>
                  {daily.precipitation_probability_max?.[i] != null ? `${Math.round(daily.precipitation_probability_max[i])}%` : ""}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Hourly (next 24h) */}
      {hourly && hourly.time && (
        <div className="panel" style={{ marginTop: 16 }}>
          <h3>Next 24 Hours</h3>
          <div className="hourly-scroll">
            {hourly.time.slice(0, 24).map((t, i) => (
              <div key={i} className="hourly-cell">
                <div className="muted" style={{ fontSize: 11 }}>{new Date(t).getHours()}:00</div>
                <div style={{ fontWeight: 600, fontSize: 14 }}>{hourly.temperature_2m?.[i] != null ? `${Math.round(hourly.temperature_2m[i])}°` : "—"}</div>
                <div className="muted" style={{ fontSize: 11 }}>{hourly.precipitation_probability?.[i] != null ? `${hourly.precipitation_probability[i]}%` : ""}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="panel muted" style={{ marginTop: 16 }}>
        <p className="muted" style={{ fontSize: 13 }}>
          Data from Open-Meteo. The 2D map view is the default; the cinematic 3D Weather Globe arrives in Phase 5 as a progressive enhancement.
        </p>
      </div>
    </div>
  );
}
