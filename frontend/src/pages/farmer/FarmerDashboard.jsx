import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { getFarmerProfile, listFarms } from "../../api/endpoints";

export default function FarmerDashboard() {
  const { user } = useAuth();
  const [profile, setProfile] = useState(null);
  const [farms, setFarms] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([getFarmerProfile(), listFarms()])
      .then(([p, f]) => {
        setProfile(p.profile);
        setFarms(f);
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <p className="muted">Loading your farm…</p>;

  const completion = profile?.completion_pct ?? 0;
  const greeting = `Good morning, ${user?.name?.split(" ")[0] || "farmer"}.`;
  const cropWord = profile?.onboarding_crop && profile.onboarding_crop !== "not_sure"
    ? profile.onboarding_crop
    : "your crop";

  return (
    <div>
      <h1 className="page-title">{greeting}</h1>
      <p className="page-sub">Your farm today</p>

      <div className="brief">
        <span className="label">AI Daily Brief</span>
        <h2>
          Welcome to your dashboard. Weather and a full AI brief arrive in the next phase — for now your land,
          crop ({cropWord}) and farm setup are ready to go.
        </h2>
        <p>
          {farms.length
            ? `You have ${farms.length} farm${farms.length > 1 ? "s" : ""} with ${farms.reduce((n, f) => n + (f.fields?.length || 0), 0)} field(s).`
            : "Add your first farm and field to start tracking land, crops and money."}
        </p>
        <div className="why">Phase 0 · Foundation — daily AI brief and live weather arrive in Phase 1 & 2.</div>
      </div>

      <div className="stat-grid">
        <div className="stat">
          <div className="k">Weather</div>
          <div className="v muted" style={{ fontSize: 15 }}>— · Rain —%</div>
          <span className="muted" style={{ fontSize: 12 }}>Live in Phase 1</span>
        </div>
        <div className="stat">
          <div className="k">Crop health</div>
          <div className="v green">—%</div>
          <span className="muted" style={{ fontSize: 12 }}>Live in Phase 2</span>
        </div>
        <div className="stat">
          <div className="k">Farm profit</div>
          <div className="v amber">—%</div>
          <span className="muted" style={{ fontSize: 12 }}>Live in Phase 1</span>
        </div>
      </div>

      <div className="dash-grid">
        <div className="panel">
          <h3>Farm setup</h3>
          {farms.length === 0 ? (
            <p className="empty">No farms yet. Add your first farm to get started.</p>
          ) : (
            <ul className="list">
              {farms.map((f) => (
                <li key={f.id}>
                  <span>
                    {f.name}
                    {f.total_area_acres ? ` · ${f.total_area_acres} acres` : ""}
                    {" — "}
                    <span className="muted">{f.fields?.length || 0} field(s)</span>
                  </span>
                  <Link to="/farmer/farm" className="btn secondary" style={{ width: "auto", padding: "6px 10px", fontSize: 13 }}>
                    Manage
                  </Link>
                </li>
              ))}
            </ul>
          )}
          <Link to="/farmer/farm" className="btn" style={{ marginTop: 14 }}>Add or manage farms</Link>
        </div>

        <div className="panel muted">
          <h3>Profile completion</h3>
          <div className="progress-bar"><div style={{ width: `${completion}%` }} /></div>
          <p className="muted" style={{ fontSize: 13, marginTop: 8 }}>
            {completion}% complete. Soil, finance, machinery and preferences unlock contextually — no wall of forms.
          </p>
          <div className="setup-actions">
            <Link to="/farmer/farm" className="btn secondary">Add farm info</Link>
          </div>
        </div>
      </div>
    </div>
  );
}
