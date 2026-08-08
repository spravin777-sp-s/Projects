import { useEffect, useState, useCallback } from "react";
import { listExperts, requestConsultation, listMyConsultations, rateConsultation } from "../../api/endpoints";

const fmtINR = (n) => (n === 0 || n == null ? "Free" : "₹" + Number(n).toLocaleString("en-IN"));
const fmtDate = (d) => (d ? new Date(d).toLocaleDateString("en-IN", { day: "numeric", month: "short" }) : "—");

export default function Experts() {
  const [tab, setTab] = useState("directory");
  return (
    <div>
      <div className="dash-head">
        <div>
          <h1 className="page-title">Expert &amp; Agronomist Consultation</h1>
          <p className="page-sub">Verified agronomists and KVK extension officers. KVK is India's free government service.</p>
        </div>
      </div>
      <div className="tab-bar">
        {["directory", "my-consults"].map((t) => (
          <button key={t} className={"tab" + (tab === t ? " active" : "")} onClick={() => setTab(t)}>
            {t === "my-consults" ? "My consultations" : "Directory"}
          </button>
        ))}
      </div>
      {tab === "directory" && <DirectoryTab />}
      {tab === "my-consults" && <MyConsultsTab />}
    </div>
  );
}

function DirectoryTab() {
  const [experts, setExperts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState({ crop: "", kvk_only: false });
  const [selected, setSelected] = useState(null);

  const load = useCallback(() => {
    setLoading(true);
    const params = {};
    if (filter.crop) params.crop = filter.crop;
    if (filter.kvk_only) params.kvk_only = "1";
    listExperts(params)
      .then((d) => setExperts(d.experts))
      .finally(() => setLoading(false));
  }, [filter]);

  useEffect(() => { load(); }, [load]);

  if (selected) return <ConsultForm expert={selected} onBack={() => setSelected(null)} />;

  return (
    <div>
      <div className="filter-row mb">
        <input
          placeholder="Filter by crop…"
          value={filter.crop}
          onChange={(e) => setFilter({ ...filter, crop: e.target.value })}
        />
        <label className="checkbox-label">
          <input type="checkbox" checked={filter.kvk_only} onChange={(e) => setFilter({ ...filter, kvk_only: e.target.checked })} />
          KVK (free) only
        </label>
      </div>
      {loading && <p className="muted">Loading experts…</p>}
      {!loading && experts.length === 0 && <p className="muted">No experts found matching your filters.</p>}
      {experts.map((e) => (
        <div key={e.id} className="card mb">
          <div className="card-head">
            <h3>{e.name}</h3>
            <div className="row-gap">
              {e.is_kvk && <span className="badge badge-ok">KVK · Free</span>}
              {e.verified && <span className="badge badge-info">Verified</span>}
            </div>
          </div>
          <p className="muted">{e.expert_type.replace(/_/g, " ")}{e.specialization ? ` · ${e.specialization}` : ""}</p>
          {e.organization && <p className="muted">{e.organization}</p>}
          <div className="grid-3">
            <div>
              <p className="field-label">Voice call</p>
              <p>{fmtINR(e.voice_call_fee)}</p>
            </div>
            <div>
              <p className="field-label">Async question</p>
              <p>{fmtINR(e.async_question_fee)}</p>
            </div>
            <div>
              <p className="field-label">Rating</p>
              <p>★ {e.rating_avg.toFixed(1)} ({e.rating_count})</p>
            </div>
          </div>
          {e.crops_expertise && e.crops_expertise.length > 0 && (
            <p className="muted mt">Crops: {e.crops_expertise.join(", ")}</p>
          )}
          {e.region_served && <p className="muted">Region: {e.region_served}</p>}
          <button className="btn-primary mt" onClick={() => setSelected(e)}>Consult</button>
        </div>
      ))}
    </div>
  );
}

function ConsultForm({ expert, onBack }) {
  const [form, setForm] = useState({ consultation_type: "async_question", subject: "", question: "", attachment_note: "" });
  const [done, setDone] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    const res = await requestConsultation({
      expert_id: expert.id,
      consultation_type: form.consultation_type,
      subject: form.subject,
      question: form.question,
      attachment_note: form.attachment_note,
    });
    setDone(res);
  };

  if (done) {
    return (
      <div className="card">
        <h3>Consultation requested</h3>
        <p className="muted">Type: {done.consultation_type.replace(/_/g, " ")}</p>
        <p className="muted">Fee: {fmtINR(done.fee)}</p>
        <p className="muted">Status: {done.status}</p>
        <button className="btn-primary mt" onClick={onBack}>Back to directory</button>
      </div>
    );
  }

  return (
    <div>
      <button className="btn-ghost mb" onClick={onBack}>← Back</button>
      <div className="card">
        <h3>Consult {expert.name}</h3>
        <p className="muted">{expert.is_kvk ? "KVK — Free government extension service" : `Fee: ${fmtINR(form.consultation_type === "voice_call" ? expert.voice_call_fee : expert.async_question_fee)}`}</p>
        <form onSubmit={handleSubmit}>
          <div className="mt">
            <label className="field-label">Consultation type</label>
            <select value={form.consultation_type} onChange={(e) => setForm({ ...form, consultation_type: e.target.value })}>
              <option value="async_question">Async question (send a photo + question)</option>
              <option value="voice_call">Voice call</option>
            </select>
          </div>
          <div className="mt">
            <label className="field-label">Subject</label>
            <input value={form.subject} onChange={(e) => setForm({ ...form, subject: e.target.value })} placeholder="Brief subject" />
          </div>
          <div className="mt">
            <label className="field-label">Question</label>
            <textarea value={form.question} onChange={(e) => setForm({ ...form, question: e.target.value })} rows={4} placeholder="Describe your problem in detail…" required />
          </div>
          <div className="mt">
            <label className="field-label">Attachment note (optional)</label>
            <input value={form.attachment_note} onChange={(e) => setForm({ ...form, attachment_note: e.target.value })} placeholder="e.g. Scan from Field A" />
          </div>
          <button type="submit" className="btn-primary mt">Request consultation</button>
        </form>
      </div>
    </div>
  );
}

function MyConsultsTab() {
  const [consults, setConsults] = useState([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(() => {
    setLoading(true);
    listMyConsultations().then(setConsults).finally(() => setLoading(false));
  }, []);

  useEffect(() => { load(); }, [load]);

  const handleRate = (id, rating) => {
    rateConsultation(id, rating).then(() => load());
  };

  if (loading) return <p className="muted">Loading…</p>;

  return (
    <div>
      {consults.length === 0 && <p className="muted">No consultations yet. Browse the directory to get started.</p>}
      {consults.map((c) => (
        <div key={c.id} className="card mb">
          <div className="card-head">
            <h3>{c.expert ? c.expert.name : "Expert"}</h3>
            <span className="badge badge-info">{c.status}</span>
          </div>
          <p className="muted">{c.consultation_type.replace(/_/g, " ")} · {fmtINR(c.fee)} · {fmtDate(c.created_at)}</p>
          {c.subject && <p><strong>{c.subject}</strong></p>}
          {c.question && <p className="muted">{c.question}</p>}
          {c.expert_reply && (
            <div className="reply-box mt">
              <p className="field-label">Expert reply:</p>
              <p>{c.expert_reply}</p>
              <p className="muted">— {fmtDate(c.replied_at)}</p>
            </div>
          )}
          {c.status === "completed" && c.farmer_rating == null && (
            <div className="row-gap mt">
              <span className="muted">Rate:</span>
              {[1, 2, 3, 4, 5].map((r) => (
                <button key={r} className="btn-ghost" onClick={() => handleRate(c.id, r)}>★</button>
              ))}
            </div>
          )}
          {c.farmer_rating && <p className="mt">Your rating: {"★".repeat(c.farmer_rating)}</p>}
        </div>
      ))}
    </div>
  );
}
