import { useEffect, useState } from "react";
import { listAdminCompanies, reviewCompanyVerification } from "../../api/endpoints";

export default function AdminCompanies() {
  const [companies, setCompanies] = useState(null);
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");

  const load = () => {
    listAdminCompanies()
      .then(setCompanies)
      .catch((e) => setError(e.response?.data?.error || "Failed to load companies"));
  };

  useEffect(() => { load(); }, []);

  return (
    <div>
      <h1>Companies & Verification</h1>
      <p className="sub muted">Review company verification applications (Part K.5).</p>

      {msg && <div className="success">{msg}</div>}
      {error && <div className="error">{error}</div>}

      {!companies ? (
        <div className="panel"><p className="muted">Loading…</p></div>
      ) : companies.length === 0 ? (
        <div className="panel"><p className="muted">No companies registered.</p></div>
      ) : (
        <div className="panel" style={{ padding: 0 }}>
          <table className="admin-table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Phone</th>
                <th>Verification</th>
              </tr>
            </thead>
            <tbody>
              {companies.map((c) => (
                <tr key={c.id}>
                  <td>{c.name}</td>
                  <td>{c.phone}</td>
                  <td>
                    <span className={
                      c.verification_status === "approved" ? "badge-ok"
                      : c.verification_status === "pending" ? "badge-warn"
                      : "badge-muted"
                    }>
                      {c.verification_status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
