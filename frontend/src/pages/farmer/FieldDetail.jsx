import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { getFarm } from "../../api/endpoints";

export default function FieldDetail() {
  const { farmId, fieldId } = useParams();
  const [farm, setFarm] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    getFarm(farmId)
      .then(setFarm)
      .catch((e) => setError(e.response?.data?.error || "Could not load farm."))
      .finally(() => setLoading(false));
  }, [farmId]);

  if (loading) return <p className="muted">Loading field…</p>;
  if (error) return <div className="error">{error}</div>;

  const field = farm?.fields?.find((f) => String(f.id) === String(fieldId));
  if (!field) return <p className="empty">Field not found.</p>;

  return (
    <div>
      <Link to="/farmer/farm" className="muted" style={{ fontSize: 14 }}>← Back to farms</Link>
      <h1 className="page-title" style={{ marginTop: 8 }}>{field.name}</h1>
      <p className="page-sub">{farm.name}</p>

      <div className="dash-grid">
        <div className="panel">
          <h3>Field overview</h3>
          <ul className="list">
            <li><span>Area</span><span>{field.area_acres ? `${field.area_acres} acres` : "—"}</span></li>
            <li><span>Soil</span><span>{field.soil_type || "—"}</span></li>
            <li><span>Irrigation</span><span>{field.irrigation_type || "—"}</span></li>
            <li><span>Water source</span><span>{field.water_source || "—"}</span></li>
            <li><span>Elevation</span><span>{field.elevation_m ? `${field.elevation_m} m` : "—"}</span></li>
            <li><span>Previous crop</span><span>{field.previous_crop || "—"}</span></li>
          </ul>
        </div>

        <div className="panel muted">
          <h3>Crop lifecycle</h3>
          <p className="muted" style={{ fontSize: 13 }}>
            Each field gets its own digital twin: growth, health, soil, irrigation, fertilizer, pests, tasks,
            yield, financials and AI recommendations — arriving across Phases 1–2.
          </p>
        </div>
      </div>

      <div className="panel" style={{ marginTop: 16 }}>
        <h3>Crops on this field</h3>
        {field.crop_assignments?.length ? (
          <ul className="list">
            {field.crop_assignments.map((c) => (
              <li key={c.id}>
                <span>
                  {c.crop_name}{c.variety ? ` (${c.variety})` : ""}
                  {" — "}
                  <span className="muted" style={{ textTransform: "capitalize" }}>{c.status}</span>
                  {c.season ? ` · ${c.season}` : ""}
                </span>
                <span className="est-tag" style={{ background: "var(--neutral-100)", color: "var(--neutral-500)" }}>
                  Lifecycle tracking: Phase 1
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="empty">No crops assigned yet.</p>
        )}
      </div>
    </div>
  );
}
