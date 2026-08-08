import { useEffect, useState, useCallback } from "react";
import {
  getFinanceSummary, getBudget, setBudget, listExpenses, createExpense,
  listIncome, createIncome, deleteExpense, deleteIncome,
} from "../../api/endpoints";

const EXPENSE_CATEGORIES = ["seeds", "fertilizer", "crop_protection", "labor", "machinery", "irrigation", "transportation", "other"];

function fmtINR(n) {
  if (n == null) return "—";
  const sign = n < 0 ? "-" : "";
  return sign + "₹" + Math.abs(Math.round(n)).toLocaleString("en-IN");
}

function fmtDate(iso) {
  if (!iso) return "—";
  return new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short" });
}

export default function FinancePage() {
  const [summary, setSummary] = useState(null);
  const [budget, setBudget] = useState(null);
  const [expenses, setExpenses] = useState([]);
  const [income, setIncome] = useState([]);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState("overview");

  const [budgetForm, setBudgetForm] = useState({ total_budget: "", expected_income: "", expected_expenses: "" });
  const [expForm, setExpForm] = useState({ amount: "", category: "seeds", description: "" });
  const [incForm, setIncForm] = useState({ amount: "", source: "", description: "" });

  const load = useCallback(() => {
    setLoading(true);
    Promise.all([getFinanceSummary(), getBudget(), listExpenses(), listIncome()])
      .then(([s, b, e, i]) => {
        setSummary(s); setBudget(b); setExpenses(e); setIncome(i);
        if (b) setBudgetForm({
          total_budget: b.total_budget || "",
          expected_income: b.expected_income || "",
          expected_expenses: b.expected_expenses || "",
        });
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => { load(); }, [load]);

  const handleSaveBudget = async (e) => {
    e.preventDefault();
    await setBudget({
      total_budget: Number(budgetForm.total_budget) || 0,
      expected_income: budgetForm.expected_income ? Number(budgetForm.expected_income) : null,
      expected_expenses: budgetForm.expected_expenses ? Number(budgetForm.expected_expenses) : null,
    });
    load();
  };

  const handleAddExpense = async (e) => {
    e.preventDefault();
    if (!expForm.amount) return;
    await createExpense({ amount: Number(expForm.amount), category: expForm.category, description: expForm.description || null });
    setExpForm({ amount: "", category: "seeds", description: "" });
    load();
  };

  const handleAddIncome = async (e) => {
    e.preventDefault();
    if (!incForm.amount) return;
    await createIncome({ amount: Number(incForm.amount), source: incForm.source || null, description: incForm.description || null });
    setIncForm({ amount: "", source: "", description: "" });
    load();
  };

  if (loading) return <p className="muted">Loading finances…</p>;
  const s = summary || {};

  return (
    <div>
      <h1 className="page-title">Finance</h1>
      <p className="page-sub">Track budget, expenses, income and profit.</p>

      {/* Summary cards */}
      <div className="stat-grid">
        <div className="stat">
          <div className="k">Budget</div>
          <div className="v">{fmtINR(s.total_budget)}</div>
          <span className="muted" style={{ fontSize: 12 }}>Remaining: {fmtINR(s.remaining)}</span>
        </div>
        <div className="stat">
          <div className="k">Total Income</div>
          <div className="v green" style={{ color: "var(--green-700)" }}>{fmtINR(s.total_income)}</div>
        </div>
        <div className="stat">
          <div className="k">Total Expenses</div>
          <div className="v" style={{ color: "var(--red)" }}>{fmtINR(s.total_expenses)}</div>
        </div>
      </div>

      {/* Profit */}
      <div className="panel" style={{ marginTop: 16 }}>
        <div className="profit-row">
          <div>
            <h3 style={{ margin: 0 }}>Net Profit</h3>
            <div className="profit-big" style={{ color: (s.profit || 0) >= 0 ? "var(--green-700)" : "var(--red)" }}>
              {fmtINR(s.profit)}
            </div>
          </div>
          <div className="muted" style={{ textAlign: "right" }}>
            <div>ROI: <strong>{s.roi_pct || 0}%</strong></div>
            <div style={{ fontSize: 12 }}>Estimate — add income & expenses for accuracy</div>
          </div>
        </div>
      </div>

      {/* Tabs */}
      <div className="filter-row" style={{ marginTop: 16 }}>
        {["overview", "budget", "expenses", "income"].map((t) => (
          <button key={t} className={"chip " + (tab === t ? "active" : "")} onClick={() => setTab(t)} style={{ textTransform: "capitalize" }}>{t}</button>
        ))}
      </div>

      {tab === "overview" && s.expenses_by_category && (
        <div className="panel" style={{ marginTop: 16 }}>
          <h3>Expenses by Category</h3>
          {Object.keys(s.expenses_by_category).length === 0 ? (
            <p className="empty">No expenses recorded yet.</p>
          ) : (
            <ul className="list">
              {Object.entries(s.expenses_by_category).map(([cat, amt]) => (
                <li key={cat}>
                  <span style={{ textTransform: "capitalize" }}>{cat}</span>
                  <strong>{fmtINR(amt)}</strong>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      {tab === "budget" && (
        <form className="panel" onSubmit={handleSaveBudget} style={{ marginTop: 16 }}>
          <h3>{budget ? "Update Budget" : "Set Your Budget"}</h3>
          <p className="muted" style={{ fontSize: 13, marginBottom: 12 }}>Unlocks your profit-per-crop breakdown.</p>
          <div className="field">
            <label>Total annual budget (₹)</label>
            <input type="number" value={budgetForm.total_budget} onChange={(e) => setBudgetForm({ ...budgetForm, total_budget: e.target.value })} placeholder="100000" />
          </div>
          <div className="form-row">
            <div className="field">
              <label>Expected income (₹)</label>
              <input type="number" value={budgetForm.expected_income} onChange={(e) => setBudgetForm({ ...budgetForm, expected_income: e.target.value })} placeholder="150000" />
            </div>
            <div className="field">
              <label>Expected expenses (₹)</label>
              <input type="number" value={budgetForm.expected_expenses} onChange={(e) => setBudgetForm({ ...budgetForm, expected_expenses: e.target.value })} placeholder="80000" />
            </div>
          </div>
          <button className="btn" type="submit" style={{ width: "auto" }}>Save budget</button>
        </form>
      )}

      {tab === "expenses" && (
        <div style={{ marginTop: 16 }}>
          <form className="panel" onSubmit={handleAddExpense} style={{ marginBottom: 16 }}>
            <h3>Add Expense</h3>
            <div className="form-row">
              <div className="field" style={{ flex: 0.5 }}>
                <label>Amount (₹)</label>
                <input type="number" value={expForm.amount} onChange={(e) => setExpForm({ ...expForm, amount: e.target.value })} placeholder="5000" />
              </div>
              <div className="field">
                <label>Category</label>
                <select value={expForm.category} onChange={(e) => setExpForm({ ...expForm, category: e.target.value })}>
                  {EXPENSE_CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              </div>
              <div className="field" style={{ flex: 2 }}>
                <label>Description</label>
                <input value={expForm.description} onChange={(e) => setExpForm({ ...expForm, description: e.target.value })} placeholder="Urea, 50kg" />
              </div>
            </div>
            <button className="btn" type="submit" style={{ width: "auto" }}>Add expense</button>
          </form>
          <div className="panel">
            <h3>Expense History ({expenses.length})</h3>
            {expenses.length === 0 ? <p className="empty">No expenses yet.</p> : (
              <ul className="list">
                {expenses.map((e) => (
                  <li key={e.id}>
                    <div>
                      <strong>{fmtINR(e.amount)}</strong>
                      <span className="muted" style={{ marginLeft: 8, textTransform: "capitalize" }}>{e.category}</span>
                      {e.description && <span className="muted" style={{ marginLeft: 8 }}>· {e.description}</span>}
                      <div className="muted" style={{ fontSize: 12 }}>{fmtDate(e.spent_at)}</div>
                    </div>
                    <button className="btn secondary" style={{ width: "auto", padding: "6px 10px", fontSize: 13, color: "var(--red)" }} onClick={() => deleteExpense(e.id).then(load)}>Delete</button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}

      {tab === "income" && (
        <div style={{ marginTop: 16 }}>
          <form className="panel" onSubmit={handleAddIncome} style={{ marginBottom: 16 }}>
            <h3>Add Income</h3>
            <div className="form-row">
              <div className="field" style={{ flex: 0.5 }}>
                <label>Amount (₹)</label>
                <input type="number" value={incForm.amount} onChange={(e) => setIncForm({ ...incForm, amount: e.target.value })} placeholder="25000" />
              </div>
              <div className="field">
                <label>Source</label>
                <input value={incForm.source} onChange={(e) => setIncForm({ ...incForm, source: e.target.value })} placeholder="Tomato sale" />
              </div>
              <div className="field" style={{ flex: 2 }}>
                <label>Description</label>
                <input value={incForm.description} onChange={(e) => setIncForm({ ...incForm, description: e.target.value })} placeholder="Market sale" />
              </div>
            </div>
            <button className="btn" type="submit" style={{ width: "auto" }}>Add income</button>
          </form>
          <div className="panel">
            <h3>Income History ({income.length})</h3>
            {income.length === 0 ? <p className="empty">No income records yet.</p> : (
              <ul className="list">
                {income.map((i) => (
                  <li key={i.id}>
                    <div>
                      <strong style={{ color: "var(--green-700)" }}>{fmtINR(i.amount)}</strong>
                      {i.source && <span className="muted" style={{ marginLeft: 8 }}>{i.source}</span>}
                      <div className="muted" style={{ fontSize: 12 }}>{fmtDate(i.received_at)}</div>
                    </div>
                    <button className="btn secondary" style={{ width: "auto", padding: "6px 10px", fontSize: 13, color: "var(--red)" }} onClick={() => deleteIncome(i.id).then(load)}>Delete</button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
