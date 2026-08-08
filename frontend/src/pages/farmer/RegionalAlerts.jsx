import { useEffect, useState, useCallback } from "react";
import { listRegionalAlerts } from "../../api/endpoints";

const PRIORITY_COLORS = {
  critical: "badge-crit", high: "badge-warn",
  medium: "badge-info", low: "badge-ok",
};

export default function RegionalAlerts() {
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState({ crop: "", priority: "" });

  const load = useCallback(() => {
    setLoading(true);
    const params = {};
    if (filter.crop) params.crop = filter.crop;
    if (filter.priority) params.priority = filter.priority;
    listRegionalAlerts(params)
      .then((d) => setAlerts(d.alerts))
      .finally(() => setLoading(false));
  }, [filter]);

  useEffect(() => { load(); }, [load]);

  return (
    <div>
      <div className="dash-head">
        <div>
          <h1 className="page-title">Regional Pest &amp; Disease Alerts</h1>
          <p className="page-sub">Aggregated from opted-in scans across nearby farms. No individual farm data is exposed.</p>
        </div>
      </div>
      <div className="epi-note">
        This is a network effect — the more farmers scan, the more valuable the network is for everyone nearby.
      </div>
      <div className="filter-row mb">
        <input
          placeholder="Filter by crop…"
          value={filter.crop}
          onChange={(e) => setFilter({ ...filter, crop: e.target.value })}
        />
        <select value={filter.priority} onChange={(e) => setFilter({ ...filter, priority: e.target.value })}>
          <option value="">All priorities</option>
          <option value="critical">Critical</option>
          <option value="high">High</option>
          <option value="medium">Medium</option>
          <option value="low">Low</option>
        </select>
      </div>
      {loading && <p className="muted">Loading alerts…</p>}
      {!loading && alerts.length === 0 && (
        <div className="card">
          <p className="muted">No active regional alerts near you right now.</p>
          <p className="muted">Keep scanning your crops — opted-in scans help detect outbreaks early for everyone.</p>
        </div>
      )}
      {alerts.map((a) => (
        <div key={a.id} className="card mb">
          <div className="card-head">
            <h3>{a.detected_issue.replace(/_/g, " ")} — {a.crop_name}</h3>
            <span className={"badge " + (PRIORITY_COLORS[a.priority] || "badge-info")}>{a.priority}</span>
          </div>
          {a.issue_description && <p className="muted">{a.issue_description}</p>}
          <div className="grid-3">
            <div>
              <p className="field-label">Farms affected</p>
              <p className="stat-num">{a.affected_farm_count}</p>
            </div>
            <div>
              <p className="field-label">Total scans</p>
              <p className="stat-num">{a.total_scans}</p>
            </div>
            <div>
              <p className="field-label">Region</p>
              <p>{a.region_label || "Nearby"}</p>
            </div>
          </div>
          <p className="muted mt">Radius: {a.radius_km}km · Window: {a.window_start ? new Date(a.window_start).toLocaleDateString("en-IN") : "—"}</p>
        </div>
      ))}
    </div>
  );
}
