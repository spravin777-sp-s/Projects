import { useEffect, useState, useCallback } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { getDashboard, completeTask, acceptRecommendation, ignoreRecommendation } from "../../api/endpoints";
import GamificationWidget from "../../components/GamificationWidget";

const PRIORITY_COLORS = { low: "var(--neutral-500)", medium: "var(--sky)", high: "var(--amber)", critical: "var(--red)" };

function fmtINR(n) {
  if (n == null) return "—";
  const sign = n < 0 ? "-" : "";
  return sign + "₹" + Math.abs(Math.round(n)).toLocaleString("en-IN");
}

export default function FarmerDashboard() {
  const { user } = useAuth();
  const [dash, setDash] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(() => {
    setLoading(true);
    getDashboard()
      .then(setDash)
      .catch((e) => setError(e.response?.data?.error || "Failed to load dashboard"))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => { load(); }, [load]);

  if (loading) return <p className="muted">Loading your farm…</p>;
  if (error) return <p className="error">{error}</p>;
  if (!dash) return null;

  const greeting = `Good morning, ${user?.name?.split(" ")[0] || "farmer"}.`;
  const w = dash.weather?.current;
  const fin = dash.finance;
  const completion = dash.profile_completion ?? 0;

  const handleComplete = async (taskId) => {
    await completeTask(taskId);
    load();
  };

  const handleAcceptRec = async (recId) => {
    await acceptRecommendation(recId);
    load();
  };

  const handleIgnoreRec = async (recId) => {
    await ignoreRecommendation(recId);
    load();
  };

  return (
    <div>
      <div className="dash-head">
        <div>
          <h1 className="page-title">{greeting}</h1>
          <p className="page-sub">
            {w ? (
              <>
                {dash.weather.emoji} {w.temperature_c != null ? `${Math.round(w.temperature_c)}°C` : "—"}
                {w.rain_probability_pct != null ? ` · Rain ${Math.round(w.rain_probability_pct)}%` : ""}
                {" · "}
                {dash.weather.description}
              </>
            ) : "Your farm today"}
          </p>
        </div>
        <button className="btn secondary" onClick={load} style={{ width: "auto" }}>↻ Refresh</button>
      </div>

      {/* AI Daily Brief — rule-based now, AI in Phase 2 */}
      <div className="brief">
        <span className="label">Daily Farm Brief</span>
        <ul className="brief-lines">
          {dash.brief.lines.map((line, i) => <li key={i}>{line}</li>)}
        </ul>
        <div className="why">
          {dash.brief.is_ai ? "AI-generated · tap any line for Why?" : "Rule-based summary · connects to LLM when API key is configured."}
        </div>
      </div>

      {/* Master metrics */}
      <div className="stat-grid">
        <div className="stat">
          <div className="k">Weather</div>
          <div className="v sky">{w?.temperature_c != null ? `${Math.round(w.temperature_c)}°C` : "—"}</div>
          <span className="muted" style={{ fontSize: 12 }}>
            {w?.rain_probability_pct != null ? `Rain ${Math.round(w.rain_probability_pct)}%` : "—"} · {dash.weather?.description || ""}
          </span>
        </div>
        <div className="stat">
          <div className="k">Farm profit</div>
          <div className={fin.profit >= 0 ? "v green" : "v red"}>
            {fmtINR(fin.profit)}
          </div>
          <span className="muted" style={{ fontSize: 12 }}>
            {fin.has_budget ? `Budget: ${fmtINR(fin.total_budget)}` : "Set a budget in Finance"}
          </span>
        </div>
        <div className="stat">
          <div className="k">Tasks today</div>
          <div className="v">{dash.task_counts.today}</div>
          <span className="muted" style={{ fontSize: 12 }}>
            {dash.task_counts.pending} pending · {dash.notifications.unread_count} alerts
          </span>
        </div>
      </div>

      {/* Alerts */}
      {dash.alerts.length > 0 && (
        <div className="panel" style={{ marginTop: 16 }}>
          <h3>⚠ Weather Alerts</h3>
          <ul className="list">
            {dash.alerts.map((a) => (
              <li key={a.id}>
                <div>
                  <strong style={{ color: PRIORITY_COLORS[a.priority] }}>{a.title}</strong>
                  <p className="muted" style={{ fontSize: 13, margin: "2px 0 0" }}>{a.body}</p>
                </div>
                <Link to="/farmer/weather" className="btn secondary" style={{ width: "auto", padding: "6px 10px", fontSize: 13 }}>View</Link>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Two-column: tasks + finance */}
      <div className="dash-grid" style={{ marginTop: 16 }}>
        <div className="panel">
          <h3>Today's Tasks</h3>
          {dash.tasks_today.length === 0 ? (
            <p className="empty">No tasks due today.</p>
          ) : (
            <ul className="list">
              {dash.tasks_today.map((t) => (
                <li key={t.id}>
                  <div>
                    <span style={{ color: PRIORITY_COLORS[t.priority] }}>●</span> {t.title}
                    <span className="muted" style={{ fontSize: 12, marginLeft: 6 }}>{t.task_type}</span>
                  </div>
                  <div className="row-actions">
                    <button className="btn secondary" style={{ width: "auto", padding: "6px 10px", fontSize: 13 }} onClick={() => handleComplete(t.id)}>Done</button>
                  </div>
                </li>
              ))}
            </ul>
          )}
          <Link to="/farmer/tasks" className="btn secondary" style={{ marginTop: 14, width: "auto", fontSize: 13 }}>All tasks</Link>
        </div>

        <div className="panel">
          <h3>Financial Snapshot</h3>
          <div className="fin-mini">
            <div className="fin-row"><span className="muted">Budget</span><strong>{fmtINR(fin.total_budget)}</strong></div>
            <div className="fin-row"><span className="muted">Spent</span><strong style={{ color: "var(--red)" }}>{fmtINR(fin.total_expenses)}</strong></div>
            <div className="fin-row"><span className="muted">Income</span><strong style={{ color: "var(--green-700)" }}>{fmtINR(fin.total_income)}</strong></div>
            <div className="fin-row"><span className="muted">Remaining</span><strong>{fmtINR(fin.remaining)}</strong></div>
            <div className="fin-row"><span className="muted">Profit</span><strong className={fin.profit >= 0 ? "green" : "red"} style={{ color: fin.profit >= 0 ? "var(--green-700)" : "var(--red)" }}>{fmtINR(fin.profit)}</strong></div>
          </div>
          <Link to="/farmer/finance" className="btn secondary" style={{ marginTop: 14, width: "auto", fontSize: 13 }}>Manage finance</Link>
        </div>
      </div>

      {/* Active crops + profile */}
      <div className="dash-grid" style={{ marginTop: 16 }}>
        <div className="panel">
          <h3>Active Crops ({dash.farm_stats.active_crop_count})</h3>
          {dash.crops.length === 0 ? (
            <p className="empty">No active crops. Assign a crop to a field.</p>
          ) : (
            <ul className="list">
              {dash.crops.map((c) => (
                <li key={c.id}>
                  <span style={{ textTransform: "capitalize" }}>
                    {c.crop_name}{c.variety ? ` (${c.variety})` : ""}
                  </span>
                  <span className="est-tag">{c.status}</span>
                </li>
              ))}
            </ul>
          )}
          <Link to="/farmer/crops" className="btn secondary" style={{ marginTop: 14, width: "auto", fontSize: 13 }}>View crops</Link>
        </div>

        <div className="panel muted">
          <h3>Profile Completion</h3>
          <div className="progress-bar"><div style={{ width: `${completion}%` }} /></div>
          <p className="muted" style={{ fontSize: 13, marginTop: 8 }}>
            {completion}% complete. Deep setup unlocks contextually — soil, finance, machinery.
          </p>
          <div className="setup-actions">
            <Link to="/farmer/farm" className="btn secondary">Manage farm</Link>
            <Link to="/farmer/finance" className="btn secondary">Set budget</Link>
          </div>
        </div>
      </div>

      {/* AI Recommendations (Part G.2 — AI Action Engine) */}
      {dash.recommendations && dash.recommendations.length > 0 && (
        <div className="panel" style={{ marginTop: 16 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <h3 style={{ margin: 0 }}>🤖 AI Recommendations ({dash.recommendations.length})</h3>
            <Link to="/farmer/ai" className="btn secondary" style={{ width: "auto", fontSize: 13, padding: "6px 10px" }}>All</Link>
          </div>
          <ul className="list" style={{ marginTop: 12 }}>
            {dash.recommendations.slice(0, 3).map((rec) => (
              <li key={rec.id} style={{ flexDirection: "column", alignItems: "stretch" }}>
                <div style={{ width: "100%" }}>
                  <span style={{ color: PRIORITY_COLORS[rec.priority] }}>●</span> <strong>{rec.title}</strong>
                  <p className="muted" style={{ fontSize: 13, marginTop: 4 }}>{rec.body}</p>
                </div>
                {rec.status === "issued" && (
                  <div className="row-actions" style={{ marginTop: 8 }}>
                    <button className="btn" style={{ width: "auto", padding: "6px 10px", fontSize: 13 }} onClick={() => handleAcceptRec(rec.id)}>✓ Accept → Task</button>
                    <button className="btn secondary" style={{ width: "auto", padding: "6px 10px", fontSize: 13 }} onClick={() => handleIgnoreRec(rec.id)}>✕ Ignore</button>
                  </div>
                )}
                {rec.status === "accepted" && rec.task_id && (
                  <div className="muted" style={{ fontSize: 12, marginTop: 6 }}>→ Task created (#{rec.task_id})</div>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Gamification widget (Part O.5) — streaks & badges, never punitive */}
      <GamificationWidget />
    </div>
  );
}
