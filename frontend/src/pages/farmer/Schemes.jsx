import { useEffect, useState, useCallback } from "react";
import {
  getSchemeMatches, updateSchemeEnrollment,
  listInsurancePolicies, addInsurancePolicy,
  fileInsuranceClaim, submitInsuranceClaim, listInsuranceClaims,
} from "../../api/endpoints";

const fmtINR = (n) => "₹" + Number(n || 0).toLocaleString("en-IN");
const fmtDate = (d) => (d ? new Date(d).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "—");

export default function Schemes() {
  const [tab, setTab] = useState("schemes");
  return (
    <div>
      <div className="dash-head">
        <div>
          <h1 className="page-title">Schemes &amp; Insurance</h1>
          <p className="page-sub">Government scheme eligibility, eKYC, and crop insurance with claim filing.</p>
        </div>
      </div>
      <div className="epi-note">
        Scheme details are guidance, not legal advice. Always confirm on the official portal before acting.
      </div>
      <div className="tab-bar">
        {["schemes", "insurance", "claims"].map((t) => (
          <button key={t} className={"tab" + (tab === t ? " active" : "")} onClick={() => setTab(t)}>{t}</button>
        ))}
      </div>
      {tab === "schemes" && <SchemesTab />}
      {tab === "insurance" && <InsuranceTab />}
      {tab === "claims" && <ClaimsTab />}
    </div>
  );
}

function SchemesTab() {
  const [matches, setMatches] = useState([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(() => {
    setLoading(true);
    getSchemeMatches()
      .then((d) => setMatches(d.matches))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => { load(); }, [load]);

  const handleEkyc = (matchId) => {
    updateSchemeEnrollment(matchId, { ekyc_status: "pending", enrollment_status: "ekyc_pending" })
      .then(() => load());
  };

  if (loading) return <p className="muted">Loading eligibility…</p>;

  return (
    <div>
      {matches.length === 0 && <p className="muted">No schemes matched yet. Complete your farm profile for better matching.</p>}
      {matches.map((m) => (
        <div key={m.id} className="card mb">
          <div className="card-head">
            <h3>{m.scheme.name}</h3>
            {m.eligible
              ? <span className="badge badge-ok">Eligible</span>
              : <span className="badge badge-warn">Review eligibility</span>}
          </div>
          <p className="muted">{m.scheme.benefit_summary}</p>
          <div className="grid-2">
            <div>
              <p className="field-label">Category</p>
              <p>{m.scheme.category.replace(/_/g, " ")}</p>
            </div>
            <div>
              <p className="field-label">Confidence</p>
              <p>{Math.round(m.confidence * 100)}%</p>
            </div>
          </div>
          {m.match_reasons.length > 0 && (
            <p className="muted"><strong>Matched on:</strong> {m.match_reasons.join(", ")}</p>
          )}
          {m.gaps.length > 0 && (
            <p className="muted"><strong>Data gaps:</strong> {m.gaps.join(", ")}</p>
          )}
          <div className="row-gap">
            <span className="badge badge-info">eKYC: {m.ekyc_status || "not started"}</span>
            <span className="badge badge-info">Enrollment: {m.enrollment_status}</span>
          </div>
          <div className="row-gap mt">
            {m.eligible && m.enrollment_status === "not_started" && (
              <button className="btn-primary" onClick={() => handleEkyc(m.id)}>Complete eKYC</button>
            )}
            <a href={m.scheme.official_url} target="_blank" rel="noopener noreferrer" className="btn-ghost">
              Official portal →
            </a>
          </div>
        </div>
      ))}
    </div>
  );
}

function InsuranceTab() {
  const [policies, setPolicies] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({ crop_name: "", season: "kharif", sum_insured: "", premium_amount: "", insurance_type: "pmfby" });

  const load = useCallback(() => {
    setLoading(true);
    listInsurancePolicies().then(setPolicies).finally(() => setLoading(false));
  }, []);

  useEffect(() => { load(); }, [load]);

  const handleAdd = async (e) => {
    e.preventDefault();
    await addInsurancePolicy({
      crop_name: form.crop_name,
      season: form.season,
      sum_insured: form.sum_insured ? parseFloat(form.sum_insured) : null,
      premium_amount: form.premium_amount ? parseFloat(form.premium_amount) : null,
      insurance_type: form.insurance_type,
    });
    setForm({ crop_name: "", season: "kharif", sum_insured: "", premium_amount: "", insurance_type: "pmfby" });
    setShowForm(false);
    load();
  };

  if (loading) return <p className="muted">Loading policies…</p>;

  return (
    <div>
      <div className="row-between mb">
        <p className="muted">PMFBY premiums: ~2% Kharif, ~1.5% Rabi, ~5% commercial/horticultural.</p>
        <button className="btn-primary" onClick={() => setShowForm(!showForm)}>+ Add policy</button>
      </div>
      {showForm && (
        <form className="card mb" onSubmit={handleAdd}>
          <div className="grid-2">
            <div>
              <label className="field-label">Crop</label>
              <input value={form.crop_name} onChange={(e) => setForm({ ...form, crop_name: e.target.value })} placeholder="e.g. tomato" required />
            </div>
            <div>
              <label className="field-label">Season</label>
              <select value={form.season} onChange={(e) => setForm({ ...form, season: e.target.value })}>
                <option value="kharif">Kharif</option>
                <option value="rabi">Rabi</option>
                <option value="commercial">Commercial</option>
              </select>
            </div>
            <div>
              <label className="field-label">Sum insured (₹)</label>
              <input type="number" value={form.sum_insured} onChange={(e) => setForm({ ...form, sum_insured: e.target.value })} />
            </div>
            <div>
              <label className="field-label">Premium (₹)</label>
              <input type="number" value={form.premium_amount} onChange={(e) => setForm({ ...form, premium_amount: e.target.value })} />
            </div>
          </div>
          <button type="submit" className="btn-primary mt">Save policy</button>
        </form>
      )}
      {policies.length === 0 && !showForm && <p className="muted">No insurance policies yet. Add one to track premiums and file claims.</p>}
      {policies.map((p) => (
        <div key={p.id} className="card mb">
          <div className="card-head">
            <h3>{p.insurance_type.toUpperCase()} — {p.crop_name}</h3>
            <span className={"badge " + (p.status === "active" ? "badge-ok" : "badge-warn")}>{p.status}</span>
          </div>
          <div className="grid-2">
            <div><p className="field-label">Sum insured</p><p>{fmtINR(p.sum_insured)}</p></div>
            <div><p className="field-label">Premium</p><p>{fmtINR(p.premium_amount)}</p></div>
            <div><p className="field-label">Premium due</p><p>{fmtDate(p.premium_due_date)}</p></div>
            <div><p className="field-label">Coverage</p><p>{fmtDate(p.coverage_start)} – {fmtDate(p.coverage_end)}</p></div>
          </div>
          {p.claims && p.claims.length > 0 && (
            <p className="muted mt">{p.claims.length} claim(s) on this policy</p>
          )}
          <a href="https://pmfby.gov.in/" target="_blank" rel="noopener noreferrer" className="btn-ghost mt">PMFBY portal →</a>
        </div>
      ))}
    </div>
  );
}

function ClaimsTab() {
  const [claims, setClaims] = useState([]);
  const [policies, setPolicies] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({ policy_id: "", trigger: "weather_event", damage_description: "", affected_area_acres: "" });
  const [warn, setWarn] = useState("");

  const load = useCallback(() => {
    setLoading(true);
    Promise.all([listInsuranceClaims(), listInsurancePolicies()])
      .then(([c, p]) => { setClaims(c); setPolicies(p); })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => { load(); }, [load]);

  const handleFile = async (e) => {
    e.preventDefault();
    setWarn("");
    const res = await fileInsuranceClaim({
      policy_id: parseInt(form.policy_id),
      trigger: form.trigger,
      damage_description: form.damage_description,
      affected_area_acres: form.affected_area_acres ? parseFloat(form.affected_area_acres) : null,
    });
    setShowForm(false);
    setForm({ policy_id: "", trigger: "weather_event", damage_description: "", affected_area_acres: "" });
    load();
  };

  const handleSubmit = async (claimId) => {
    setWarn("");
    const res = await submitInsuranceClaim(claimId);
    if (res.warning) setWarn(res.warning);
    load();
  };

  if (loading) return <p className="muted">Loading claims…</p>;

  return (
    <div>
      {warn && <div className="epi-note" style={{ borderColor: "var(--warn)" }}>{warn}</div>}
      <div className="row-between mb">
        <p className="muted">Localized crop damage must be reported within 72 hours to stay eligible.</p>
        <button className="btn-primary" onClick={() => setShowForm(!showForm)} disabled={policies.length === 0}>+ File claim</button>
      </div>
      {showForm && (
        <form className="card mb" onSubmit={handleFile}>
          <div className="grid-2">
            <div>
              <label className="field-label">Policy</label>
              <select value={form.policy_id} onChange={(e) => setForm({ ...form, policy_id: e.target.value })} required>
                <option value="">Select policy…</option>
                {policies.map((p) => <option key={p.id} value={p.id}>{p.insurance_type.toUpperCase()} — {p.crop_name}</option>)}
              </select>
            </div>
            <div>
              <label className="field-label">Trigger</label>
              <select value={form.trigger} onChange={(e) => setForm({ ...form, trigger: e.target.value })}>
                <option value="weather_event">Weather event</option>
                <option value="pest_outbreak">Pest outbreak</option>
                <option value="farmer_reported">Farmer reported</option>
              </select>
            </div>
          </div>
          <div className="mt">
            <label className="field-label">Damage description</label>
            <textarea value={form.damage_description} onChange={(e) => setForm({ ...form, damage_description: e.target.value })} rows={3} />
          </div>
          <div className="mt">
            <label className="field-label">Affected area (acres)</label>
            <input type="number" value={form.affected_area_acres} onChange={(e) => setForm({ ...form, affected_area_acres: e.target.value })} />
          </div>
          <button type="submit" className="btn-primary mt">Create draft claim</button>
        </form>
      )}
      {claims.length === 0 && !showForm && <p className="muted">No claims filed yet.</p>}
      {claims.map((c) => (
        <div key={c.id} className="card mb">
          <div className="card-head">
            <h3>Claim #{c.id}</h3>
            <span className={"badge " + (c.within_72h_window ? "badge-ok" : "badge-warn")}>
              {c.within_72h_window ? "Within 72h" : "Past 72h"}
            </span>
          </div>
          <div className="grid-2">
            <div><p className="field-label">Trigger</p><p>{c.trigger.replace(/_/g, " ")}</p></div>
            <div><p className="field-label">Status</p><p>{c.status}</p></div>
            <div><p className="field-label">Incident at</p><p>{fmtDate(c.incident_at)}</p></div>
            <div><p className="field-label">Deadline</p><p>{fmtDate(c.deadline_at)}</p></div>
          </div>
          {c.damage_description && <p className="muted mt">{c.damage_description}</p>}
          {c.status === "draft" && (
            <button className="btn-primary mt" onClick={() => handleSubmit(c.id)}>Submit claim</button>
          )}
        </div>
      ))}
    </div>
  );
}
