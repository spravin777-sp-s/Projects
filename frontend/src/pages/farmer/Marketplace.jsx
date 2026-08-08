import { useEffect, useState, useCallback } from "react";
import {
  browseProducts, placeOrder, listMyOrders, disputeOrder, addProductReview,
  listProductReviews,
} from "../../api/endpoints";

const CATEGORIES = ["seeds", "fertilizers", "crop_protection", "machinery", "irrigation", "tools", "soil_products", "services"];
const fmtINR = (n) => "₹" + Number(n || 0).toLocaleString("en-IN");

export default function Marketplace() {
  const [tab, setTab] = useState("browse");
  return (
    <div>
      <div className="dash-head">
        <div>
          <h1 className="page-title">Marketplace</h1>
          <p className="page-sub">Seeds, fertilizers, crop protection & more — filtered for your farm.</p>
        </div>
      </div>
      <div className="tab-bar">
        {["browse", "orders"].map((t) => (
          <button key={t} className={"tab" + (tab === t ? " active" : "")} onClick={() => setTab(t)}>{t}</button>
        ))}
      </div>
      {tab === "browse" && <BrowseTab />}
      {tab === "orders" && <OrdersTab />}
    </div>
  );
}

function BrowseTab() {
  const [filters, setFilters] = useState({ category: "", crop: "", q: "", verified: false });
  const [products, setProducts] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState(null);

  const load = useCallback(() => {
    setLoading(true);
    const params = {};
    if (filters.category) params.category = filters.category;
    if (filters.crop) params.crop = filters.crop;
    if (filters.q) params.q = filters.q;
    if (filters.verified) params.verified = "1";
    browseProducts(params).then((d) => {
      setProducts(d.products);
      setTotal(d.total);
    }).finally(() => setLoading(false));
  }, [filters]);

  useEffect(() => { load(); }, [load]);

  if (selected) return <ProductDetail product={selected} onBack={() => setSelected(null)} />;

  return (
    <div>
      <div className="filter-bar">
        <select value={filters.category} onChange={(e) => setFilters({ ...filters, category: e.target.value })}>
          <option value="">All categories</option>
          {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
        <input placeholder="Filter by crop" value={filters.crop} onChange={(e) => setFilters({ ...filters, crop: e.target.value })} />
        <input placeholder="Search products" value={filters.q} onChange={(e) => setFilters({ ...filters, q: e.target.value })} />
        <label className="checkbox-label">
          <input type="checkbox" checked={filters.verified} onChange={(e) => setFilters({ ...filters, verified: e.target.checked })} />
          Verified sellers only
        </label>
      </div>
      <p className="muted" style={{ fontSize: 13, marginBottom: 12 }}>{total} product(s) found</p>
      {loading ? <p className="muted">Loading…</p> : products.length === 0 ? (
        <p className="empty">No products match your filters.</p>
      ) : (
        <div className="product-grid">
          {products.map((p) => (
            <div key={p.id} className="product-card" onClick={() => setSelected(p)}>
              <div className="product-card-cat">{p.category}</div>
              <strong>{p.name}</strong>
              <div className="product-card-price">{fmtINR(p.price)}</div>
              <div className="muted" style={{ fontSize: 12 }}>
                {p.company?.company_name}
                {p.company?.verified && <span className="verified-badge-sm"> ✓</span>}
              </div>
              {p.avg_rating && <div className="muted" style={{ fontSize: 12 }}>★ {p.avg_rating} ({p.review_count})</div>}
              {(p.crops_supported || []).length > 0 && (
                <div className="muted" style={{ fontSize: 11, marginTop: 4 }}>{p.crops_supported.join(", ")}</div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function ProductDetail({ product, onBack }) {
  const [qty, setQty] = useState(1);
  const [orderPlaced, setOrderPlaced] = useState(null);
  const [error, setError] = useState("");
  const [reviews, setReviews] = useState([]);
  const [reviewForm, setReviewForm] = useState({ rating: 5, text: "" });

  useEffect(() => {
    listProductReviews(product.id).then(setReviews);
  }, [product.id]);

  const handleOrder = async (e) => {
    e.preventDefault();
    setError("");
    try {
      const order = await placeOrder({
        company_id: product.company_id,
        items: [{ product_id: product.id, quantity: parseFloat(qty) }],
        payment_method: "upi",
      });
      setOrderPlaced(order);
    } catch (err) {
      setError(err.response?.data?.error || "Could not place order");
    }
  };

  const handleReview = async (e) => {
    e.preventDefault();
    try {
      const rev = await addProductReview(product.id, parseInt(reviewForm.rating), reviewForm.text);
      setReviews([rev, ...reviews]);
      setReviewForm({ rating: 5, text: "" });
    } catch (err) {
      alert(err.response?.data?.error || "Could not add review");
    }
  };

  return (
    <div>
      <button className="btn secondary" style={{ width: "auto", marginBottom: 16 }} onClick={onBack}>← Back to browse</button>
      <div className="panel">
        <div className="product-card-cat">{product.category}</div>
        <h2>{product.name}</h2>
        <div className="product-card-price" style={{ fontSize: 22 }}>{fmtINR(product.price)}</div>
        <p className="muted" style={{ margin: "8px 0" }}>
          Sold by {product.company?.company_name}
          {product.company?.verified && <span className="verified-badge"> ✓ Verified Seller</span>}
        </p>
        {product.description && <p>{product.description}</p>}
        {product.safety_info && (
          <div className="safety-box">
            <strong>Safety information</strong>
            <p style={{ margin: "4px 0 0" }}>{product.safety_info}</p>
          </div>
        )}
        {(product.pack_sizes || []).length > 0 && <p className="muted">Pack sizes: {product.pack_sizes.join(", ")}</p>}
        {(product.crops_supported || []).length > 0 && <p className="muted">Crops: {product.crops_supported.join(", ")}</p>}
        {product.inventory && <p className="muted">In stock: {product.inventory.quantity} {product.inventory.unit || ""}</p>}

        {orderPlaced ? (
          <div className="success-box">
            <strong>Order #{orderPlaced.id} placed!</strong>
            <p className="muted" style={{ fontSize: 13 }}>
              Total {fmtINR(orderPlaced.total_amount)} · Status: {orderPlaced.status} · Payment: UPI (pending)
              <br />Track your order under the Orders tab.
            </p>
            <button className="btn secondary" style={{ width: "auto" }} onClick={onBack}>Continue browsing</button>
          </div>
        ) : (
          <form className="inline-form" style={{ marginTop: 16 }} onSubmit={handleOrder}>
            <label>Quantity:</label>
            <input type="number" min="0.5" step="0.5" value={qty} onChange={(e) => setQty(e.target.value)} style={{ width: 80 }} />
            <span className="muted">{product.inventory?.unit || ""}</span>
            <button className="btn" type="submit" style={{ width: "auto" }}>Place order (UPI)</button>
            {error && <span className="error">{error}</span>}
          </form>
        )}
      </div>

      <div className="panel" style={{ marginTop: 16 }}>
        <h3>Reviews ({reviews.length})</h3>
        {reviews.length === 0 ? <p className="empty">No reviews yet.</p> : (
          <ul className="list">
            {reviews.map((r) => (
              <li key={r.id}>
                <strong>{"★".repeat(r.rating)}</strong>
                <p className="muted" style={{ fontSize: 13 }}>{r.review_text}</p>
              </li>
            ))}
          </ul>
        )}
        <form className="inline-form" style={{ marginTop: 12 }} onSubmit={handleReview}>
          <select value={reviewForm.rating} onChange={(e) => setReviewForm({ ...reviewForm, rating: e.target.value })}>
            {[5, 4, 3, 2, 1].map((n) => <option key={n} value={n}>{n} ★</option>)}
          </select>
          <input value={reviewForm.text} onChange={(e) => setReviewForm({ ...reviewForm, text: e.target.value })} placeholder="Write a review…" />
          <button className="btn" type="submit" style={{ width: "auto" }}>Post</button>
        </form>
      </div>
    </div>
  );
}

function OrdersTab() {
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);

  const load = () => {
    setLoading(true);
    listMyOrders().then(setOrders).finally(() => setLoading(false));
  };
  useEffect(() => { load(); }, []);

  const handleDispute = async (id) => {
    const reason = prompt("Describe the issue with this order:");
    if (!reason) return;
    await disputeOrder(id, reason);
    load();
  };

  if (loading) return <p className="muted">Loading orders…</p>;
  if (orders.length === 0) return <p className="empty">No orders yet. Browse the marketplace to place your first order.</p>;

  return (
    <div>
      {orders.map((o) => (
        <div key={o.id} className="order-card">
          <div className="order-head">
            <strong>Order #{o.id}</strong>
            <span className="rec-status" data-status={o.status}>{o.status}</span>
            <span className="muted">· {fmtINR(o.total_amount)}</span>
          </div>
          <div className="muted" style={{ fontSize: 12 }}>{new Date(o.created_at).toLocaleString("en-IN")}</div>
          {o.items?.map((it) => (
            <div key={it.id} className="muted" style={{ fontSize: 13 }}>
              {it.quantity} {it.unit || ""} × {it.product_name} @ {fmtINR(it.unit_price)}
            </div>
          ))}
          <div className="muted" style={{ fontSize: 12, marginTop: 4 }}>Payment: {o.payment_method} · {o.payment_status}</div>
          {o.status === "delivered" && o.payment_status !== "disputed" && (
            <button className="btn secondary" style={{ width: "auto", marginTop: 8 }} onClick={() => handleDispute(o.id)}>Report issue / dispute</button>
          )}
        </div>
      ))}
    </div>
  );
}
