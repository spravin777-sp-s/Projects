import { useEffect, useState, useCallback } from "react";
import {
  getAIBrief, listRecommendations, generateRecommendations,
  acceptRecommendation, ignoreRecommendation, askAI, listAIMemory,
} from "../../api/endpoints";

const PRIORITY_COLORS = { low: "var(--neutral-500)", medium: "var(--sky)", high: "var(--amber)", critical: "var(--red)" };
const EPISTEMIC_BADGE = {
  fact: { bg: "var(--neutral-100)", color: "var(--neutral-700)" },
  estimate: { bg: "#fff8e1", color: "var(--amber)" },
  prediction: { bg: "#e3f2fd", color: "var(--sky)" },
  recommendation: { bg: "var(--green-100)", color: "var(--green-700)" },
  warning: { bg: "#ffebee", color: "var(--red)" },
};

export default function AIAdvisor() {
  const [brief, setBrief] = useState(null);
  const [recs, setRecs] = useState([]);
  const [memory, setMemory] = useState([]);
  const [tab, setTab] = useState("brief");
  const [loading, setLoading] = useState(true);
  const [expandedLines, setExpandedLines] = useState({});
  const [expandedRecs, setExpandedRecs] = useState({});

  // Q&A state
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState(null);
  const [asking, setAsking] = useState(false);

  const load = useCallback(() => {
    setLoading(true);
    Promise.all([getAIBrief(), listRecommendations(), listAIMemory()])
      .then(([b, r, m]) => { setBrief(b); setRecs(r); setMemory(m); })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => { load(); }, [load]);

  const handleGenerate = async () => {
    const newRecs = await generateRecommendations();
    if (newRecs.length > 0) setRecs([...newRecs, ...recs]);
  };

  const handleAccept = async (id) => {
    await acceptRecommendation(id);
    load();
  };

  const handleIgnore = async (id) => {
    await ignoreRecommendation(id);
    load();
  };

  const handleAsk = async (e) => {
    e.preventDefault();
    if (!question.trim()) return;
    setAsking(true);
    try {
      const result = await askAI(question);
      setAnswer(result);
    } finally {
      setAsking(false);
    }
  };

  const toggleLine = (i) => setExpandedLines({ ...expandedLines, [i]: !expandedLines[i] });
  const toggleRec = (id) => setExpandedRecs({ ...expandedRecs, [id]: !expandedRecs[id] });

  if (loading) return <p className="muted">Loading AI Advisor…</p>;

  return (
    <div>
      <h1 className="page-title">AI Advisor</h1>
      <p className="page-sub">Intelligence, recommendations, and answers for your farm.</p>

      <div className="ai-banner">
        {brief?.is_ai ? "🤖 AI-generated" : "📋 Rule-based engine"} · {brief?.is_ai
          ? "Powered by LLM — tap any line for Why?"
          : "Connects to LLM when API key is configured. Rule-based outputs are clearly labeled."}
      </div>

      <div className="filter-row" style={{ marginTop: 16 }}>
        {["brief", "recommendations", "ask", "memory"].map((t) => (
          <button key={t} className={"chip " + (tab === t ? "active" : "")} onClick={() => setTab(t)} style={{ textTransform: "capitalize" }}>{t}</button>
        ))}
      </div>

      {/* DAILY BRIEF with explainability */}
      {tab === "brief" && brief && (
        <div className="panel" style={{ marginTop: 16 }}>
          <h3>Daily Farm Brief</h3>
          <ul className="brief-lines explainable">
            {brief.lines.map((line, i) => {
              const reason = brief.reasoning?.[i];
              const isExpanded = expandedLines[i];
              return (
                <li key={i}>
                  <div className="brief-line-row">
                    <span>{line}</span>
                    {reason && (
                      <button className="why-btn" onClick={() => toggleLine(i)}>Why?</button>
                    )}
                  </div>
                  {isExpanded && reason && (
                    <div className="why-panel">
                      <span className="ep-badge" style={EPISTEMIC_BADGE[reason.epistemic_type] || {}}>
                        {reason.epistemic_type}
                      </span>
                      {reason.confidence != null && (
                        <span className="muted" style={{ fontSize: 12, marginLeft: 6 }}>confidence {Math.round(reason.confidence * 100)}%</span>
                      )}
                      <p style={{ marginTop: 6 }}>{reason.reasoning}</p>
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
          {brief.lines.length === 0 && <p className="empty">No brief data. Set up your farm to get a brief.</p>}
        </div>
      )}

      {/* RECOMMENDATIONS with lifecycle */}
      {tab === "recommendations" && (
        <div style={{ marginTop: 16 }}>
          <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 12 }}>
            <h3 style={{ margin: 0 }}>Recommendations ({recs.length})</h3>
            <button className="btn" style={{ width: "auto" }} onClick={handleGenerate}>+ Generate</button>
          </div>
          {recs.length === 0 ? (
            <div className="panel"><p className="empty">No recommendations. Click Generate to get AI recommendations based on your farm data.</p></div>
          ) : (
            recs.map((rec) => (
              <div key={rec.id} className="panel" style={{ marginBottom: 12 }}>
                <div className="rec-header">
                  <span className="priority-dot" style={{ background: PRIORITY_COLORS[rec.priority] }} />
                  <strong>{rec.title}</strong>
                  <span className="rec-status" data-status={rec.status}>{rec.status}</span>
                </div>
                <p style={{ margin: "8px 0" }}>{rec.body}</p>
                <button className="why-btn" onClick={() => toggleRec(rec.id)}>Why?</button>
                {expandedRecs[rec.id] && (
                  <div className="why-panel" style={{ marginTop: 8 }}>
                    <span className="ep-badge" style={EPISTEMIC_BADGE[rec.epistemic_type] || {}}>
                      {rec.epistemic_type}
                    </span>
                    {rec.confidence != null && (
                      <span className="muted" style={{ fontSize: 12, marginLeft: 6 }}>confidence {Math.round(rec.confidence * 100)}%</span>
                    )}
                    <p style={{ marginTop: 6 }}>{rec.reasoning}</p>
                  </div>
                )}
                {rec.status === "issued" && (
                  <div className="rec-actions">
                    <button className="btn" style={{ width: "auto" }} onClick={() => handleAccept(rec.id)}>✓ Accept → Task</button>
                    <button className="btn secondary" style={{ width: "auto" }} onClick={() => handleIgnore(rec.id)}>✕ Ignore</button>
                  </div>
                )}
                {rec.status === "accepted" && rec.task_id && (
                  <div className="rec-note">→ Task created (#{rec.task_id}). Complete the task, then log the outcome.</div>
                )}
                {rec.status === "accepted" && (
                  <OutcomeLogger recId={rec.id} onLogged={load} />
                )}
                {rec.farmer_note && (
                  <div className="rec-note">Your note: {rec.farmer_note}</div>
                )}
              </div>
            ))
          )}
        </div>
      )}

      {/* Q&A */}
      {tab === "ask" && (
        <div style={{ marginTop: 16 }}>
          <form className="panel" onSubmit={handleAsk}>
            <h3>Ask CropTech</h3>
            <p className="muted" style={{ fontSize: 13, marginBottom: 12 }}>
              Ask about today's tasks, crop health, weather, or farm planning. Your question uses scoped memory — only relevant context is retrieved.
            </p>
            <div className="field">
              <input value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="e.g. What should I do today? How is my crop?" maxLength={500} />
            </div>
            <button className="btn" type="submit" disabled={asking} style={{ width: "auto" }}>{asking ? "Thinking…" : "Ask"}</button>
          </form>

          {answer && (
            <div className="panel" style={{ marginTop: 12 }}>
              <h3>Answer</h3>
              <p style={{ lineHeight: 1.6 }}>{answer.answer}</p>
              <div className="why-panel">
                <span className="ep-badge" style={EPISTEMIC_BADGE[answer.epistemic_type] || {}}>
                  {answer.epistemic_type}
                </span>
                {answer.confidence != null && (
                  <span className="muted" style={{ fontSize: 12, marginLeft: 6 }}>confidence {Math.round(answer.confidence * 100)}%</span>
                )}
                <p style={{ marginTop: 6 }}>{answer.reasoning}</p>
              </div>
              <div className="muted" style={{ fontSize: 12, marginTop: 8 }}>
                {answer.is_ai ? "AI-generated" : "Rule-based"} · stored in conversation memory for context continuity.
              </div>
            </div>
          )}

          <div className="panel" style={{ marginTop: 12 }}>
            <h3>Try asking</h3>
            <div className="suggestion-chips">
              {["What should I do today?", "How is my crop?", "What's the weather doing?"].map((s) => (
                <button key={s} className="chip" onClick={() => setQuestion(s)}>{s}</button>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* MEMORY */}
      {tab === "memory" && (
        <div className="panel" style={{ marginTop: 16 }}>
          <h3>AI Memory ({memory.length})</h3>
          <p className="muted" style={{ fontSize: 13, marginBottom: 12 }}>
            Farmer-specific memory structured by scope. The AI retrieves only relevant slices, not the entire database.
          </p>
          {memory.length === 0 ? (
            <p className="empty">No memory entries yet. Memory builds up as you interact with the AI, complete tasks, and log outcomes.</p>
          ) : (
            <ul className="list">
              {memory.map((m) => (
                <li key={m.id}>
                  <div>
                    <span className="mem-scope" data-scope={m.scope}>{m.scope}</span>
                    <strong style={{ marginLeft: 8 }}>{m.key || m.category || "—"}</strong>
                    <div className="muted" style={{ fontSize: 13 }}>{m.value}</div>
                    <div className="muted" style={{ fontSize: 11 }}>source: {m.source} · {new Date(m.created_at).toLocaleDateString("en-IN")}</div>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}

function OutcomeLogger({ recId, onLogged }) {
  const [show, setShow] = useState(false);
  const [outcome, setOutcome] = useState("positive");
  const [desc, setDesc] = useState("");

  const handleLog = async (e) => {
    e.preventDefault();
    await logRecommendationOutcome(recId, { outcome_type: outcome, description: desc });
    setShow(false);
    onLogged();
  };

  if (!show) {
    return <button className="btn secondary" style={{ width: "auto", marginTop: 8, fontSize: 13 }} onClick={() => setShow(true)}>Log outcome</button>;
  }

  return (
    <form className="outcome-form" onSubmit={handleLog}>
      <div className="muted" style={{ fontSize: 12, marginBottom: 6 }}>What happened? (closing the loop)</div>
      <select value={outcome} onChange={(e) => setOutcome(e.target.value)} style={{ marginBottom: 8 }}>
        <option value="positive">Positive — recommendation helped</option>
        <option value="negative">Negative — didn't help</option>
        <option value="neutral">Neutral</option>
        <option value="inconclusive">Inconclusive</option>
      </select>
      <input value={desc} onChange={(e) => setDesc(e.target.value)} placeholder="Describe what you observed" style={{ marginBottom: 8 }} />
      <button className="btn" type="submit" style={{ width: "auto" }}>Log outcome</button>
    </form>
  );
}
