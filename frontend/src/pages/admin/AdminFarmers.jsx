import { useEffect, useState } from "react";
import {
  listAdminFarmers, suspendFarmer, reactivateFarmer, verifyFarmer,
} from "../../api/endpoints";

export default function AdminFarmers() {
  const [data, setData] = useState(null);
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");

  const load = () => {
    listAdminFarmers({ search, page })
      .then(setData)
      .catch((e) => setError(e.response?.data?.error || "Failed to load farmers"));
  };

  useEffect(() => { load(); }, [page]); // eslint-disable-line

  const doSearch = (e) => {
    e.preventDefault();
    setPage(1);
    load();
  };

  const act = async (fn, id, label) => {
    setMsg("");
    setError("");
    try {
      await fn(id);
      setMsg(`${label} — done. Audit logged.`);
      load();
    } catch (e) {
      setError(e.response?.data?.error || `${label} failed`);
    }
  };

  return (
    <div>
      <h1>Farmer Management</h1>
      <p className="sub muted">Search, suspend, verify (Part L.3). All actions audit-logged.</p>

      <form onSubmit={doSearch} className="inline-form">
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search by name or phone…"
        />
        <button className="btn" type="submit">Search</button>
      </form>

      {msg && <div className="success">{msg}</div>}
      {error && <div className="error">{error}</div>}

      {!data ? (
        <div className="panel"><p className="muted">Loading…</p></div>
      ) : data.farmers.length === 0 ? (
        <div className="panel"><p className="muted">No farmers found.</p></div>
      ) : (
        <>
          <div className="panel" style={{ padding: 0 }}>
            <table className="admin-table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Phone</th>
                  <th>Status</th>
                  <th>Joined</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {data.farmers.map((f) => (
                  <tr key={f.id}>
                    <td>{f.name}</td>
                    <td>{f.phone}</td>
                    <td>
                      <span className={f.is_active ? "badge-ok" : "badge-warn"}>
                        {f.is_active ? "Active" : "Suspended"}
                      </span>
                    </td>
                    <td className="muted">
                      {f.created_at ? new Date(f.created_at).toLocaleDateString("en-IN") : "—"}
                    </td>
                    <td>
                      <button className="btn-sm"
                        onClick={() => act(verifyFarmer, f.id, "Verify")}>Verify</button>
                      {f.is_active ? (
                        <button className="btn-sm btn-warn"
                          onClick={() => act(suspendFarmer, f.id, "Suspend")}>Suspend</button>
                      ) : (
                        <button className="btn-sm btn-ok"
                          onClick={() => act(reactivateFarmer, f.id, "Reactivate")}>Reactivate</button>
                      )}
                    </td>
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
