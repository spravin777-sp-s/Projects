import { useEffect, useState, lazy, Suspense } from "react";
import { getCurrentWeather, getWeatherAlerts } from "../../api/endpoints";
import { useAuth } from "../../context/AuthContext";
import { useLiteMode } from "../../context/LiteModeContext";

// Lazy-load the 3D globe so three.js doesn't bloat the initial bundle (Part N.6)
const WeatherGlobe = lazy(() => import("../../components/WeatherGlobe"));

function fmtDay(iso) {
  if (!iso) return "";
  return new Date(iso).toLocaleDateString("en-IN", { weekday: "short", day: "numeric" });
}

export default function WeatherCenter() {
  const [weather, setWeather] = useState(null);
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const { user } = useAuth();
  const { lite, setLite } = useLiteMode();
  const profile = user?.profile;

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
  const location = profile ? {
    lat: profile.latitude,
    lng: profile.longitude,
    label: profile.location_label,
  } : null;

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

      {/* Weather Globe (3D) or 2D map fallback (Part F.4 + N.6) */}
      <div className="panel" style={{ marginTop: 16 }}>
        {!lite && (
          <Suspense fallback={<p className="muted">Loading 3D globe…</p>}>
            <WeatherGlobe weather={w} location={location} />
          </Suspense>
        )}
        {/* If globe returned null (Lite mode / no WebGL), show the 2D map */}
        <LiteMapFallback weather={w} location={location} />
      </div>

      {/* Lite mode toggle */}
      <div className="panel" style={{ marginTop: 16 }}>
        <label className="lite-toggle-row">
          <span>
            <strong>Lite Mode</strong>
            <p className="muted" style={{ fontSize: 12, margin: "4px 0 0" }}>
              Disables 3D visuals and heavy animation for low-end devices or metered data.
            </p>
          </span>
          <label className="switch">
            <input type="checkbox" checked={lite} onChange={(e) => setLite(e.target.checked)} />
            <span className="slider"></span>
          </label>
        </label>
      </div>

      <div className="panel muted" style={{ marginTop: 16 }}>
        <p className="muted" style={{ fontSize: 13 }}>
          Data from Open-Meteo. The 3D Weather Globe is a progressive enhancement —
          the 2D map is the default fallback for low-end devices or poor connectivity.
          {lite && " Lite mode is currently active — 3D visuals disabled."}
        </p>
      </div>
    </div>
  );
}

function LiteMapFallback({ weather, location }) {
  const { lite } = useLiteMode();
  // Only render the 2D fallback when the globe is disabled
  // (The globe component returns null in Lite mode or when WebGL is unavailable)
  if (!lite) {
    // Still need to check WebGL — the globe handles this internally,
    // but we show the 2D map alongside as a "view as map" option
  }
  return (
    <div className="weather-2d-map">
      <h4>2D Weather Map</h4>
      <div className="map-2d-grid">
        <div className="map-2d-cell" style={{ background: "var(--sky)" }}>
          <span>Rainfall</span>
          <strong>{w_val(weather, "rain_probability_pct")}%</strong>
        </div>
        <div className="map-2d-cell" style={{ background: "var(--amber)" }}>
          <span>Temperature</span>
          <strong>{w_val(weather, "temperature_c") != null ? `${Math.round(weather.temperature_c)}°C` : "—"}</strong>
        </div>
        <div className="map-2d-cell" style={{ background: "#6b9bd1" }}>
          <span>Wind</span>
          <strong>{w_val(weather, "wind_speed_kmh") != null ? `${Math.round(weather.wind_speed_kmh)} km/h` : "—"}</strong>
        </div>
        <div className="map-2d-cell" style={{ background: "var(--green-500)" }}>
          <span>Humidity</span>
          <strong>{w_val(weather, "humidity_pct") != null ? `${Math.round(weather.humidity_pct)}%` : "—"}</strong>
        </div>
      </div>
      {location?.label && (
        <p className="muted" style={{ fontSize: 12, marginTop: 8 }}>
          📍 {location.label}
        </p>
      )}
    </div>
  );
}

function w_val(w, key) {
  return w && w[key] != null ? w[key] : null;
}
