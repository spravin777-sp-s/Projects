import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { createFarm, createField, listFarms, assignCrop } from "../../api/endpoints";

const SOIL_TYPES = ["Loamy", "Sandy", "Clay", "Silty", "Peaty", "Chalky", "Black (Regur)"];
const IRRIGATION = ["Drip", "Sprinkler", "Flood", "Furrow", "Rainfed"];
const CROPS = ["tomato", "corn", "wheat", "rice", "cotton", "sugarcane", "apple", "cashew", "mango", "banana", "chilli", "onion"];

export default function FarmsPage() {
  const [farms, setFarms] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [showFarm, setShowFarm] = useState(false);
  const [farmForm, setFarmForm] = useState({ name: "", total_area_acres: "", ownership_type: "owned", farming_method: "conventional" });

  const [expanded, setExpanded] = useState(null);
  const [fieldForm, setFieldForm] = useState({ name: "", area_acres: "", soil_type: "Loamy", irrigation_type: "Drip" });
  const [cropForm, setCropForm] = useState({ farmId: null, fieldId: null, crop_name: "tomato", variety: "", season: "kharif" });

  const load = () => {
    setLoading(true);
    listFarms().then(setFarms).finally(() => setLoading(false));
  };

  useEffect(() => { load(); }, []);

  const addFarm = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await createFarm({
        ...farmForm,
        total_area_acres: farmForm.total_area_acres ? Number(farmForm.total_area_acres) : null,
      });
      setShowFarm(false);
      setFarmForm({ name: "", total_area_acres: "", ownership_type: "owned", farming_method: "conventional" });
      load();
    } catch (err) {
      setError(err.response?.data?.error || "Could not create farm.");
    }
  };

  const addField = async (farmId, e) => {
    e.preventDefault();
    setError("");
    try {
      await createField(farmId, {
        ...fieldForm,
        area_acres: fieldForm.area_acres ? Number(fieldForm.area_acres) : null,
      });
      setFieldForm({ name: "", area_acres: "", soil_type: "Loamy", irrigation_type: "Drip" });
      load();
    } catch (err) {
      setError(err.response?.data?.error || "Could not create field.");
    }
  };

  const addCrop = async (farmId, fieldId, e) => {
    e.preventDefault();
    setError("");
    try {
      await assignCrop(farmId, fieldId, cropForm);
      setCropForm({ ...cropForm, farmId: null, fieldId: null, crop_name: "tomato", variety: "", season: "kharif" });
      load();
    } catch (err) {
      setError(err.response?.data?.error || "Could not assign crop.");
    }
  };

  if (loading) return <p className="muted">Loading farms…</p>;

  return (
    <div>
      <h1 className="page-title">My Farm</h1>
      <p className="page-sub">Farms, fields and what's growing on each.</p>
      {error && <div className="error">{error}</div>}

      <div style={{ marginBottom: 16 }}>
        <button className="btn secondary" style={{ width: "auto" }} onClick={() => setShowFarm((s) => !s)}>
          {showFarm ? "Cancel" : "+ Add farm"}
        </button>
      </div>

      {showFarm && (
        <div className="panel" style={{ marginBottom: 16 }}>
          <h3>New farm</h3>
          <form onSubmit={addFarm}>
            <div className="field"><label>Farm name</label>
              <input value={farmForm.name} onChange={(e) => setFarmForm({ ...farmForm, name: e.target.value })} placeholder="e.g. Green Valley Farm" />
            </div>
            <div className="field"><label>Total area (acres)</label>
              <input type="number" step="0.1" value={farmForm.total_area_acres} onChange={(e) => setFarmForm({ ...farmForm, total_area_acres: e.target.value })} />
            </div>
            <div className="field"><label>Ownership</label>
              <select value={farmForm.ownership_type} onChange={(e) => setFarmForm({ ...farmForm, ownership_type: e.target.value })}>
                <option value="owned">Owned</option>
                <option value="leased">Leased</option>
                <option value="shared">Shared</option>
              </select>
            </div>
            <div className="field"><label>Farming method</label>
              <select value={farmForm.farming_method} onChange={(e) => setFarmForm({ ...farmForm, farming_method: e.target.value })}>
                <option value="conventional">Conventional</option>
                <option value="organic">Organic</option>
                <option value="natural">Natural farming</option>
              </select>
            </div>
            <button className="btn" type="submit">Create farm</button>
          </form>
        </div>
      )}

      {farms.length === 0 && <p className="empty">No farms yet. Add your first farm above.</p>}

      {farms.map((farm) => (
        <div className="panel" key={farm.id} style={{ marginBottom: 16 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <div>
              <h3 style={{ margin: 0 }}>{farm.name}</h3>
              <p className="muted" style={{ margin: "4px 0 0", fontSize: 13 }}>
                {farm.total_area_acres ? `${farm.total_area_acres} acres · ` : ""}{farm.ownership_type} · {farm.farming_method}
              </p>
            </div>
            <button className="btn secondary" style={{ width: "auto", padding: "6px 12px", fontSize: 13 }}
              onClick={() => setExpanded(expanded === farm.id ? null : farm.id)}>
              {expanded === farm.id ? "Hide fields" : `${farm.fields?.length || 0} field(s)`}
            </button>
          </div>

          {expanded === farm.id && (
            <div style={{ marginTop: 16 }}>
              {farm.fields?.length === 0 && <p className="empty" style={{ padding: "8px 0" }}>No fields yet.</p>}
              <ul className="list">
                {farm.fields?.map((fld) => (
                  <li key={fld.id} style={{ alignItems: "flex-start", flexDirection: "column" }}>
                    <div style={{ width: "100%", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                      <span>
                        {fld.name}{fld.area_acres ? ` · ${fld.area_acres} acres` : ""}
                        {fld.soil_type ? ` · ${fld.soil_type} soil` : ""}
                      </span>
                      <Link to={`/farmer/farm/${farm.id}/field/${fld.id}`} className="btn secondary" style={{ width: "auto", padding: "6px 10px", fontSize: 13 }}>
                        View
                      </Link>
                    </div>
                    {fld.crop_assignments?.length > 0 && (
                      <div style={{ fontSize: 13, color: "var(--neutral-500)" }}>
                        Crops: {fld.crop_assignments.map((c) => c.crop_name).join(", ")}
                      </div>
                    )}
                    <form onSubmit={(e) => addCrop(farm.id, fld.id, e)} style={{ display: "flex", gap: 6, flexWrap: "wrap", marginTop: 8 }}>
                      <select value={cropForm.fieldId === fld.id ? cropForm.crop_name : "tomato"} onChange={(e) => setCropForm({ ...cropForm, farmId: farm.id, fieldId: fld.id, crop_name: e.target.value })}>
                        {CROPS.map((c) => <option key={c} value={c}>{c}</option>)}
                      </select>
                      <input placeholder="variety (opt)" value={cropForm.fieldId === fld.id ? cropForm.variety : ""} onChange={(e) => setCropForm({ ...cropForm, farmId: farm.id, fieldId: fld.id, variety: e.target.value })} style={{ width: 120 }} />
                      <button className="btn" style={{ width: "auto", padding: "6px 12px", fontSize: 13 }} type="submit">Assign crop</button>
                    </form>
                  </li>
                ))}
              </ul>

              <form onSubmit={(e) => addField(farm.id, e)} style={{ marginTop: 12, display: "flex", gap: 8, flexWrap: "wrap", alignItems: "flex-end" }}>
                <div className="field" style={{ margin: 0 }}>
                  <label style={{ fontSize: 12 }}>New field name</label>
                  <input value={fieldForm.name} onChange={(e) => setFieldForm({ ...fieldForm, name: e.target.value })} placeholder="e.g. North Field" />
                </div>
                <div className="field" style={{ margin: 0 }}>
                  <label style={{ fontSize: 12 }}>Acres</label>
                  <input type="number" step="0.1" style={{ width: 90 }} value={fieldForm.area_acres} onChange={(e) => setFieldForm({ ...fieldForm, area_acres: e.target.value })} />
                </div>
                <div className="field" style={{ margin: 0 }}>
                  <label style={{ fontSize: 12 }}>Soil</label>
                  <select value={fieldForm.soil_type} onChange={(e) => setFieldForm({ ...fieldForm, soil_type: e.target.value })}>
                    {SOIL_TYPES.map((s) => <option key={s}>{s}</option>)}
                  </select>
                </div>
                <div className="field" style={{ margin: 0 }}>
                  <label style={{ fontSize: 12 }}>Irrigation</label>
                  <select value={fieldForm.irrigation_type} onChange={(e) => setFieldForm({ ...fieldForm, irrigation_type: e.target.value })}>
                    {IRRIGATION.map((s) => <option key={s}>{s}</option>)}
                  </select>
                </div>
                <button className="btn" style={{ width: "auto", padding: "10px 14px", fontSize: 13 }} type="submit">+ Add field</button>
              </form>
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
