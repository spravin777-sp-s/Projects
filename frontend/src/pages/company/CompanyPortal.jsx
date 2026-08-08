import { useEffect, useState, useCallback } from "react";
import {
  getCompanyDashboard, listCompanyProducts, createCompanyProduct, updateProductInventory,
  deactivateProduct, listCompanyOrders, advanceOrderStatus, submitVerification,
} from "../../api/endpoints";

const CATEGORIES = ["seeds", "fertilizers", "crop_protection", "machinery", "irrigation", "tools", "soil_products", "services"];

const fmtINR = (n) => "₹" + Number(n || 0).toLocaleString("en-IN");

export default function CompanyPortal() {
  const [tab, setTab] = useState("overview");
  const [dash, setDash] = useState(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(() => {
    setLoading(true);
    getCompanyDashboard().then(setDash).finally(() => setLoading(false));
  }, []);

  useEffect(() => { load(); }, [load]);

  if (loading) return <p className="muted">Loading company dashboard…</p>;
  const company = dash?.company;
  const ver = dash?.verification;
  const stats = dash?.stats;

  return (
    <div>
      <div className="dash-head">
        <div>
          <h1 className="page-title">{company?.company_name || "Company Portal"}</h1>
          <p className="page-sub">
            {company?.verified
              ? <span className="verified-badge">✓ Verified Seller</span>
              : <span className="muted">Not verified — submit verification to list products</span>}
          </p>
        </div>
      </div>

      <div className="tab-bar">
        {["overview", "products", "orders", "verification"].map((t) => (
          <button key={t} className={"tab" + (tab === t ? " active" : "")} onClick={() => setTab(t)}>{t}</button>
        ))}
      </div>

      {tab === "overview" && (
        <div>
          <div className="stat-grid">
            <StatCard label="Total Products" value={stats?.total_products ?? 0} />
            <StatCard label="Active Products" value={stats?.active_products ?? 0} />
            <StatCard label="Total Orders" value={stats?.total_orders ?? 0} />
            <StatCard label="Farmers Reached" value={stats?.farmers_reached ?? 0} />
            <StatCard label="Revenue" value={fmtINR(stats?.revenue)} />
            <StatCard label="Pending Revenue" value={fmtINR(stats?.pending_revenue)} />
          </div>
          {!company?.verified && (
            <div className="panel" style={{ marginTop: 16 }}>
              <h3>Get Verified to Access the Marketplace</h3>
              <p className="muted" style={{ fontSize: 14 }}>
                Only verified companies can list products. Submit your business details for admin review.
              </p>
              <button className="btn" style={{ width: "auto" }} onClick={() => setTab("verification")}>Submit Verification →</button>
            </div>
          )}
        </div>
      )}

      {tab === "products" && <ProductsTab verified={company?.verified} />}
      {tab === "orders" && <OrdersTab />}
      {tab === "verification" && <VerificationTab verified={company?.verified} ver={ver} onSubmitted={load} />}
    </div>
  );
}

function StatCard({ label, value }) {
  return (
    <div className="stat-card">
      <div className="stat-label">{label}</div>
      <div className="stat-value">{value}</div>
    </div>
  );
}

function ProductsTab({ verified }) {
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({ name: "", category: "seeds", price: "", pack_sizes: "", crops_supported: "", quantity: "", unit: "" });

  const load = () => {
    setLoading(true);
    listCompanyProducts().then(setProducts).finally(() => setLoading(false));
  };

  useEffect(() => { load(); }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    const payload = {
      name: form.name,
      category: form.category,
      price: parseFloat(form.price),
      pack_sizes: form.pack_sizes ? form.pack_sizes.split(",").map((s) => s.trim()) : [],
      crops_supported: form.crops_supported ? form.crops_supported.split(",").map((s) => s.trim()) : [],
      inventory: { quantity: parseFloat(form.quantity) || 0, unit: form.unit || null },
    };
    await createCompanyProduct(payload);
    setForm({ name: "", category: "seeds", price: "", pack_sizes: "", crops_supported: "", quantity: "", unit: "" });
    setShowForm(false);
    load();
  };

  const handleRestock = async (id) => {
    const qty = prompt("New total quantity:");
    if (qty === null) return;
    await updateProductInventory(id, { quantity: parseFloat(qty) });
    load();
  };

  const handleDeactivate = async (id) => {
    if (!confirm("Deactivate this product? It will no longer appear in the marketplace.")) return;
    await deactivateProduct(id);
    load();
  };

  if (!verified) {
    return <div className="panel"><p className="muted">Get verified to list products in the marketplace.</p></div>;
  }
  if (loading) return <p className="muted">Loading products…</p>;

  return (
    <div>
      <div style={{ marginBottom: 16 }}>
        <button className="btn" style={{ width: "auto" }} onClick={() => setShowForm(!showForm)}>+ Add product</button>
      </div>
      {showForm && (
        <form className="panel" onSubmit={handleCreate} style={{ marginBottom: 16 }}>
          <h3>New Product</h3>
          <div className="form-grid">
            <div className="field"><label>Name</label><input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required /></div>
            <div className="field"><label>Category</label>
              <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
            </div>
            <div className="field"><label>Price (₹)</label><input type="number" step="0.01" value={form.price} onChange={(e) => setForm({ ...form, price: e.target.value })} required /></div>
            <div className="field"><label>Stock quantity</label><input type="number" step="0.01" value={form.quantity} onChange={(e) => setForm({ ...form, quantity: e.target.value })} /></div>
            <div className="field"><label>Unit</label><input value={form.unit} onChange={(e) => setForm({ ...form, unit: e.target.value })} placeholder="kg, bag, packet" /></div>
            <div className="field"><label>Pack sizes (comma-sep)</label><input value={form.pack_sizes} onChange={(e) => setForm({ ...form, pack_sizes: e.target.value })} placeholder="1kg, 5kg, 25kg" /></div>
            <div className="field"><label>Crops (comma-sep)</label><input value={form.crops_supported} onChange={(e) => setForm({ ...form, crops_supported: e.target.value })} placeholder="tomato, wheat" /></div>
          </div>
          <button className="btn" type="submit" style={{ width: "auto", marginTop: 12 }}>Create product</button>
        </form>
      )}
      {products.length === 0 ? (
        <p className="empty">No products yet. Add your first product to start selling.</p>
      ) : (
        <div className="product-list">
          {products.map((p) => (
            <div key={p.id} className="product-row">
              <div className="product-info">
                <strong>{p.name}</strong>
                <span className="muted"> · {p.category} · {fmtINR(p.price)}</span>
                {!p.active && <span className="rec-status" data-status="ignored">inactive</span>}
                <div className="muted" style={{ fontSize: 12 }}>
                  Stock: {p.inventory?.quantity ?? 0} {p.inventory?.unit || ""} ·
                  {(p.crops_supported || []).join(", ") || "all crops"}
                </div>
              </div>
              <div className="product-actions">
                {p.avg_rating && <span className="muted">★ {p.avg_rating} ({p.review_count})</span>}
                <button onClick={() => handleRestock(p.id)}>Restock</button>
                {p.active && <button onClick={() => handleDeactivate(p.id)}>Deactivate</button>}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function OrdersTab() {
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);

  const load = () => {
    setLoading(true);
    listCompanyOrders().then(setOrders).finally(() => setLoading(false));
  };
  useEffect(() => { load(); }, []);

  const handleAdvance = async (id, status) => {
    try {
      await advanceOrderStatus(id, status);
      load();
    } catch (err) {
      alert(err.response?.data?.error || "Could not update order");
    }
  };

  if (loading) return <p className="muted">Loading orders…</p>;
  if (orders.length === 0) return <p className="empty">No orders yet.</p>;

  const NEXT_STATUS = { placed: "confirmed", confirmed: "shipped", shipped: "delivered" };

  return (
    <div>
      {orders.map((o) => (
        <div key={o.id} className="order-card">
          <div className="order-head">
            <strong>Order #{o.id}</strong>
            <span className="rec-status" data-status={o.status}>{o.status}</span>
            <span className="muted">· {fmtINR(o.total_amount)} · UPI</span>
          </div>
          <div className="muted" style={{ fontSize: 12 }}>
            {new Date(o.created_at).toLocaleString("en-IN")} · {o.items?.length || 0} item(s)
          </div>
          {o.items?.map((it) => (
            <div key={it.id} className="muted" style={{ fontSize: 13 }}>
              {it.quantity} {it.unit || ""} × {it.product_name} @ {fmtINR(it.unit_price)}
            </div>
          ))}
          {NEXT_STATUS[o.status] && (
            <button className="btn" style={{ width: "auto", marginTop: 8 }} onClick={() => handleAdvance(o.id, NEXT_STATUS[o.status])}>
              Mark as {NEXT_STATUS[o.status]} →
            </button>
          )}
        </div>
      ))}
    </div>
  );
}

function VerificationTab({ verified, ver, onSubmitted }) {
  const [form, setForm] = useState({ gst: "", address: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await submitVerification(
        { gst: form.gst, address: form.address },
        [{ name: "GST Certificate", url: "uploaded://placeholder" }],
      );
      onSubmitted();
    } catch (err) {
      setError(err.response?.data?.error || "Could not submit verification.");
    } finally {
      setBusy(false);
    }
  };

  if (verified) {
    return (
      <div className="panel">
        <h3>✓ Verified Seller</h3>
        <p className="muted">Your company is verified. You have full marketplace access.</p>
        {ver && <p className="muted" style={{ fontSize: 12 }}>Approved on {ver.reviewed_at ? new Date(ver.reviewed_at).toLocaleDateString("en-IN") : "—"}</p>}
      </div>
    );
  }

  if (ver && ver.status !== "rejected") {
    return (
      <div className="panel">
        <h3>Verification {ver.status}</h3>
        <p className="muted">
          {ver.status === "pending" && "Your application is awaiting admin review."}
          {ver.status === "under_review" && "Admin is reviewing your application."}
          {ver.status === "approved" && "Your company is verified."}
        </p>
        <p className="muted" style={{ fontSize: 12 }}>Submitted {ver.submitted_at ? new Date(ver.submitted_at).toLocaleDateString("en-IN") : ""}</p>
      </div>
    );
  }

  return (
    <form className="panel" onSubmit={submit}>
      <h3>Submit Verification</h3>
      <p className="muted" style={{ fontSize: 14 }}>Provide your business details for admin review. Only verified companies can list products.</p>
      <div className="field"><label>GST number</label><input value={form.gst} onChange={(e) => setForm({ ...form, gst: e.target.value })} placeholder="29ABCDE1234F1Z5" /></div>
      <div className="field"><label>Business address</label><input value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} placeholder="Pune, MH" /></div>
      {error && <p className="error">{error}</p>}
      <button className="btn" type="submit" disabled={busy} style={{ width: "auto" }}>{busy ? "Submitting…" : "Submit for review"}</button>
    </form>
  );
}
