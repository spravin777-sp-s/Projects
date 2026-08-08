import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { listFarms } from "../../api/endpoints";

export default function CropsPage() {
  const [farms, setFarms] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    listFarms()
      .then(setFarms)
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <p className="muted">Loading crops…</p>;

  // Flatten all crop assignments across farms/fields
  const allCrops = [];
  farms.forEach((farm) => {
    farm.fields?.forEach((field) => {
      field.crop_assignments?.forEach((crop) => {
        allCrops.push({ ...crop, farmName: farm.name, fieldName: field.name, farmId: farm.id, fieldId: field.id });
      });
    });
  });

  const activeStatuses = ["planning", "planted", "growing"];
  const active = allCrops.filter((c) => activeStatuses.includes(c.status));
  const harvested = allCrops.filter((c) => !activeStatuses.includes(c.status));

  return (
    <div>
      <div className="dash-head">
        <div>
          <h1 className="page-title">Crop Management</h1>
          <p className="page-sub">{active.length} active · {allCrops.length} total</p>
        </div>
        <Link to="/farmer/farm" className="btn secondary" style={{ width: "auto" }}>Manage fields</Link>
      </div>

      {allCrops.length === 0 ? (
        <div className="panel">
          <p className="empty">No crops assigned yet. Add a field and assign a crop to start tracking.</p>
          <Link to="/farmer/farm" className="btn" style={{ marginTop: 12, width: "auto" }}>Go to My Farm</Link>
        </div>
      ) : (
        <>
          <div className="panel" style={{ marginBottom: 16 }}>
            <h3>Active Crops</h3>
            <ul className="list">
              {active.map((c) => (
                <li key={c.id}>
                  <div>
                    <strong style={{ textTransform: "capitalize" }}>{c.crop_name}</strong>
                    {c.variety && <span className="muted" style={{ marginLeft: 6 }}>({c.variety})</span>}
                    <div className="muted" style={{ fontSize: 12 }}>
                      {c.farmName} → {c.fieldName} · {c.season || "—"} · {c.status}
                    </div>
                  </div>
                  <Link to={`/farmer/farm/${c.farmId}/field/${c.fieldId}`} className="btn secondary" style={{ width: "auto", padding: "6px 10px", fontSize: 13 }}>View field</Link>
                </li>
              ))}
            </ul>
          </div>

          {harvested.length > 0 && (
            <div className="panel muted">
              <h3>Harvested / Completed</h3>
              <ul className="list">
                {harvested.map((c) => (
                  <li key={c.id}>
                    <span style={{ textTransform: "capitalize" }}>{c.crop_name}</span>
                    <span className="est-tag">{c.status}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </>
      )}

      <div className="panel muted" style={{ marginTop: 16 }}>
        <p className="muted" style={{ fontSize: 13 }}>
          Crop lifecycle tracking (growth stages, health, yield, harvest timing) arrives in Phase 2.
        </p>
      </div>
    </div>
  );
}
