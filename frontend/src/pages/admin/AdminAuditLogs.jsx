import { useEffect, useState } from "react";
import { listAuditLogs } from "../../api/endpoints";

export default function AdminAuditLogs() {
  const [data, setData] = useState(null);
  const [action, setAction] = useState("");
  const [page, setPage] = useState(1);
  const [error, setError] = useState("");

  const load = () => {
    listAuditLogs({ action: action || undefined, page })
      .then(setData)
      .catch((e) => setError(e.response?.data?.error || "Failed to load audit logs"));
  };

  useEffect(() => { load(); }, [page]); // eslint-disable-line

  const doFilter = (e) => {
    e.preventDefault();
    setPage(1);
    load();
  };

  return (
    <div>
      <h1>Audit Logs</h1>
      <p className="sub muted">Append-only record of admin actions (Part L.2)</p>

      <form onSubmit={doFilter} className="inline-form">
        <input
          value={action}
          onChange={(e) => setAction(e.target.value)}
          placeholder="Filter by action (e.g. suspend, create_alert_rule)…"
        />
        <button className="btn" type="submit">Filter</button>
      </form>

      {error && <div className="error">{error}</div>}

      {!data ? (
        <div className="panel"><p className="muted">Loading…</p></div>
      ) : data.logs.length === 0 ? (
        <div className="panel"><p className="muted">No audit entries.</p></div>
      ) : (
        <>
          <div className="panel" style={{ padding: 0 }}>
            <table className="admin-table">
              <thead>
                <tr>
                  <th>Time</th>
                  <th>Action</th>
                  <th>Actor Role</th>
                  <th>Resource</th>
                  <th>Detail</th>
                </tr>
              </thead>
              <tbody>
                {data.logs.map((l) => (
                  <tr key={l.id}>
                    <td className="muted small">
                      {l.created_at ? new Date(l.created_at).toLocaleString("en-IN") : "—"}
                    </td>
                    <td className="mono">{l.action}</td>
                    <td>{l.actor_role || "—"}</td>
                    <td className="mono">
                      {l.resource_type ? `${l.resource_type}#${l.resource_id}` : "—"}
                    </td>
                    <td className="small">{l.detail || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="pager">
            <button className="btn-sm" disabled={page <= 1}
              onClick={() => setPage(page - 1)}>Prev</button>
            <span className="muted">Page {data.page} of {data.pages}</span>
            <button className="btn-sm" disabled={page >= data.pages}
              onClick={() => setPage(page + 1)}>Next</button>
          </div>
        </>
      )}
    </div>
  );
}
