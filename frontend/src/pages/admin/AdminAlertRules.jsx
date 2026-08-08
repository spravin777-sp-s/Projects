import { useEffect, useState } from "react";
import {
  listAlertRules, createAlertRule, toggleAlertRule, deleteAlertRule,
} from "../../api/endpoints";

export default function AdminAlertRules() {
  const [rules, setRules] = useState(null);
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");
  const [form, setForm] = useState({
    name: "", rule_type: "weather", metric: "", operator: ">", threshold: "", priority: "HIGH",
  });

  const load = () => {
    listAlertRules()
      .then(setRules)
      .catch((e) => setError(e.response?.data?.error || "Failed to load rules"));
  };

  useEffect(() => { load(); }, []);

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    setMsg("");
    if (!form.name || !form.metric || !form.threshold) {
      setError("Name, metric, and threshold are required");
      return;
    }
    try {
      await createAlertRule({
        ...form,
        threshold: parseFloat(form.threshold),
      });
      setMsg("Rule created. Audit logged.");
      setForm({ ...form, name: "", metric: "", threshold: "" });
      load();
    } catch (e) {
      setError(e.response?.data?.error || "Failed to create rule");
    }
  };

  const toggle = async (id, enabled) => {
    try {
      await toggleAlertRule(id, !enabled);
      load();
    } catch (e) {
      setError(e.response?.data?.error || "Failed to toggle rule");
    }
  };

  const remove = async (id) => {
    if (!confirm("Delete this alert rule?")) return;
    try {
      await deleteAlertRule(id);
      setMsg("Rule deleted. Audit logged.");
      load();
    } catch (e) {
      setError(e.response?.data?.error || "Failed to delete rule");
    }
  };

  return (
    <div>
      <h1>Alert Rules</h1>
      <p className="sub muted">Configure weather/crop risk thresholds (Part L.4)</p>

      {msg && <div className="success">{msg}</div>}
      {error && <div className="error">{error}</div>}

      <div className="panel">
        <h3>Create Rule</h3>
        <form onSubmit={submit} className="form-grid">
          <div className="field">
            <label>Name</label>
            <input value={form.name} onChange={set("name")} placeholder="Heavy rain warning" />
          </div>
          <div className="field">
            <label>Type</label>
            <select value={form.rule_type} onChange={set("rule_type")}>
              <option value="weather">Weather</option>
              <option value="crop">Crop</option>
              <option value="pest">Pest</option>
            </select>
          </div>
          <div className="field">
            <label>Metric</label>
            <input value={form.metric} onChange={set("metric")} placeholder="rainfall_mm" />
          </div>
          <div className="field">
            <label>Operator</label>
            <select value={form.operator} onChange={set("operator")}>
              <option value=">">{">"} greater than</option>
              <option value="<">{"<"} less than</option>
              <option value=">=">{">="} greater or equal</option>
              <option value="<=">{"<="} less or equal</option>
            </select>
          </div>
          <div className="field">
            <label>Threshold</label>
            <input type="number" step="0.1" value={form.threshold}
              onChange={set("threshold")} placeholder="50" />
          </div>
          <div className="field">
            <label>Priority</label>
            <select value={form.priority} onChange={set("priority")}>
              <option value="HIGH">High</option>
              <option value="CRITICAL">Critical</option>
              <option value="MEDIUM">Medium</option>
              <option value="LOW">Low</option>
            </select>
          </div>
          <button className="btn" type="submit">Create Rule</button>
        </form>
      </div>

      <h2 className="section-title">Existing Rules</h2>
      {!rules ? (
        <div className="panel"><p className="muted">Loading…</p></div>
      ) : rules.length === 0 ? (
        <div className="panel"><p className="muted">No alert rules configured.</p></div>
      ) : (
        <div className="panel" style={{ padding: 0 }}>
          <table className="admin-table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Type</th>
                <th>Condition</th>
                <th>Priority</th>
                <th>Enabled</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {rules.map((r) => (
                <tr key={r.id}>
                  <td>{r.name}</td>
                  <td>{r.rule_type}</td>
                  <td className="mono">{r.metric} {r.operator} {r.threshold}</td>
                  <td><span className="badge-priority">{r.priority}</span></td>
                  <td>
                    <span className={r.enabled ? "badge-ok" : "badge-muted"}>
                      {r.enabled ? "On" : "Off"}
                    </span>
                  </td>
                  <td>
                    <button className="btn-sm" onClick={() => toggle(r.id, r.enabled)}>
                      {r.enabled ? "Disable" : "Enable"}
                    </button>
                    <button className="btn-sm btn-warn" onClick={() => remove(r.id)}>Delete</button>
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
