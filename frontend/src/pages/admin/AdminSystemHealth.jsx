import { useEffect, useState } from "react";
import { getSystemHealth } from "../../api/endpoints";

export default function AdminSystemHealth() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getSystemHealth()
      .then(setData)
      .catch((e) => setError(e.response?.data?.error || "Failed to load system health"));
  }, []);

  if (error) return <div className="panel"><div className="error">{error}</div></div>;
  if (!data) return <div className="panel"><p className="muted">Loading system health…</p></div>;

  return (
    <div>
      <h1>System Health</h1>
      <p className="sub muted">Platform health snapshot (Part L.2)</p>

      <div className="stat-grid">
        <div className="panel stat-card">
          <div className="stat-value">{data.status.toUpperCase()}</div>
          <div className="stat-label">Status</div>
        </div>
        <div className="panel stat-card">
          <div className="stat-value">{data.db_connected ? "Connected" : "Down"}</div>
          <div className="stat-label">Database</div>
        </div>
      </div>

      {data.metrics && Object.keys(data.metrics).length > 0 && (
        <div className="panel">
          <h3>Latest Metrics</h3>
          {Object.entries(data.metrics).map(([key, m]) => (
            <p key={key}>
              <strong>{key}:</strong> {m.metric_value}{m.unit ? ` ${m.unit}` : ""}
              <span className="muted small">
                {" "}— sampled {m.sampled_at ? new Date(m.sampled_at).toLocaleString("en-IN") : ""}
              </span>
            </p>
          ))}
        </div>
      )}

      <div className="panel">
        <p className="muted small">Snapshot taken: {data.timestamp ? new Date(data.timestamp).toLocaleString("en-IN") : ""}</p>
      </div>
    </div>
  );
}
