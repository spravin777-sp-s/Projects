import { useEffect, useState } from "react";
import { getAdminAIControl } from "../../api/endpoints";

export default function AdminAIControl() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getAdminAIControl()
      .then(setData)
      .catch((e) => setError(e.response?.data?.error || "Failed to load AI stats"));
  }, []);

  if (error) return <div className="panel"><div className="error">{error}</div></div>;
  if (!data) return <div className="panel"><p className="muted">Loading AI stats…</p></div>;

  const rate = data.acceptance_rate.toFixed(1);

  return (
    <div>
      <h1>AI Control</h1>
      <p className="sub muted">Model health, recommendation stats (Part L.3)</p>

      <div className="stat-grid">
        <div className="panel stat-card">
          <div className="stat-value">{data.total_recommendations}</div>
          <div className="stat-label">Total Recommendations</div>
        </div>
        <div className="panel stat-card">
          <div className="stat-value">{data.accepted}</div>
          <div className="stat-label">Accepted</div>
        </div>
        <div className="panel stat-card">
          <div className="stat-value">{data.ignored}</div>
          <div className="stat-label">Ignored</div>
        </div>
        <div className="panel stat-card">
          <div className="stat-value">{rate}%</div>
          <div className="stat-label">Acceptance Rate</div>
        </div>
        <div className="panel stat-card">
          <div className="stat-value">{data.outcomes_logged}</div>
          <div className="stat-label">Outcomes Logged</div>
          <div className="stat-sub muted">Closing the loop</div>
        </div>
        <div className="panel stat-card">
          <div className="stat-value">{data.recent_7d}</div>
          <div className="stat-label">Recent (7d)</div>
        </div>
      </div>

      <div className="panel">
        <h3>Model Info</h3>
        <p><strong>Version:</strong> {data.model_version}</p>
        <p><strong>LLM configured:</strong> {data.is_llm_configured ? "Yes" : "No (rule-based)"}</p>
      </div>
    </div>
  );
}
