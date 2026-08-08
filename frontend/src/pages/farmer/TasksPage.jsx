import { useEffect, useState, useCallback } from "react";
import { listTasks, createTask, completeTask, deleteTask } from "../../api/endpoints";

const TASK_TYPES = ["irrigation", "inspection", "fertilizer", "pest_control", "harvest", "machinery", "photo", "general"];
const PRIORITIES = ["low", "medium", "high", "critical"];
const PRIORITY_DOT = { low: "var(--neutral-500)", medium: "var(--sky)", high: "var(--amber)", critical: "var(--red)" };

function fmtDue(iso) {
  if (!iso) return "No due date";
  const d = new Date(iso);
  const now = new Date();
  const isToday = d.toDateString() === now.toDateString();
  if (isToday) return "Today " + d.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });
  return d.toLocaleDateString("en-IN", { day: "numeric", month: "short" });
}

export default function TasksPage() {
  const [tasks, setTasks] = useState([]);
  const [filter, setFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({ title: "", task_type: "irrigation", priority: "medium", due_at: "", notes: "" });

  const load = useCallback(() => {
    setLoading(true);
    listTasks(filter ? { status: filter } : {})
      .then(setTasks)
      .finally(() => setLoading(false));
  }, [filter]);

  useEffect(() => { load(); }, [load]);

  const handleCreate = async (e) => {
    e.preventDefault();
    if (!form.title.trim()) return;
    await createTask({
      title: form.title,
      task_type: form.task_type,
      priority: form.priority,
      due_at: form.due_at || null,
      notes: form.notes || null,
    });
    setForm({ title: "", task_type: "irrigation", priority: "medium", due_at: "", notes: "" });
    setShowForm(false);
    load();
  };

  const handleComplete = async (id) => { await completeTask(id); load(); };
  const handleDelete = async (id) => { await deleteTask(id); load(); };

  if (loading) return <p className="muted">Loading tasks…</p>;

  return (
    <div>
      <div className="dash-head">
        <div>
          <h1 className="page-title">Task Center</h1>
          <p className="page-sub">{tasks.length} task(s)</p>
        </div>
        <button className="btn" style={{ width: "auto" }} onClick={() => setShowForm(!showForm)}>+ Add task</button>
      </div>

      {showForm && (
        <form className="panel" onSubmit={handleCreate} style={{ marginBottom: 16 }}>
          <div className="form-row">
            <div className="field" style={{ flex: 2 }}>
              <label>Task title</label>
              <input value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder="e.g. Irrigate tomato field" />
            </div>
            <div className="field">
              <label>Type</label>
              <select value={form.task_type} onChange={(e) => setForm({ ...form, task_type: e.target.value })}>
                {TASK_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
              </select>
            </div>
            <div className="field">
              <label>Priority</label>
              <select value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value })}>
                {PRIORITIES.map((p) => <option key={p} value={p}>{p}</option>)}
              </select>
            </div>
          </div>
          <div className="form-row">
            <div className="field">
              <label>Due date (optional)</label>
              <input type="datetime-local" value={form.due_at} onChange={(e) => setForm({ ...form, due_at: e.target.value })} />
            </div>
            <div className="field" style={{ flex: 2 }}>
              <label>Notes (optional)</label>
              <input value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} placeholder="Notes" />
            </div>
          </div>
          <button className="btn" type="submit" style={{ width: "auto" }}>Create task</button>
        </form>
      )}

      <div className="filter-row">
        {["", "pending", "scheduled", "completed", "missed"].map((s) => (
          <button key={s || "all"} className={"chip " + (filter === s ? "active" : "")} onClick={() => setFilter(s)}>
            {s || "All"}
          </button>
        ))}
      </div>

      {tasks.length === 0 ? (
        <div className="panel"><p className="empty">No tasks. Create one to get started.</p></div>
      ) : (
        <div className="panel">
          <ul className="list">
            {tasks.map((t) => (
              <li key={t.id}>
                <div className="task-item">
                  <span className="priority-dot" style={{ background: PRIORITY_DOT[t.priority] }} />
                  <div>
                    <strong className={t.status === "completed" ? "muted" : ""}>{t.title}</strong>
                    <div className="muted" style={{ fontSize: 12 }}>
                      {t.task_type} · {fmtDue(t.due_at)} · {t.status}
                    </div>
                    {t.notes && <div className="muted" style={{ fontSize: 13 }}>{t.notes}</div>}
                  </div>
                </div>
                <div className="row-actions">
                  {t.status !== "completed" && (
                    <button className="btn secondary" style={{ width: "auto", padding: "6px 10px", fontSize: 13 }} onClick={() => handleComplete(t.id)}>Done</button>
                  )}
                  <button className="btn secondary" style={{ width: "auto", padding: "6px 10px", fontSize: 13, color: "var(--red)" }} onClick={() => handleDelete(t.id)}>Delete</button>
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
