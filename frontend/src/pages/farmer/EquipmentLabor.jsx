import { useEffect, useState, useCallback } from "react";
import {
  listEquipment, createEquipmentListing, requestEquipmentBooking,
  listEquipmentBookings, confirmEquipmentBooking, completeEquipmentBooking, cancelEquipmentBooking,
  listLaborPosts, createLaborPost, getLaborPost, applyToLaborPost, reviewLaborApplication,
} from "../../api/endpoints";

const MACHINE_TYPES = ["tractor", "harvester", "rotavator", "seeder", "sprayer", "irrigation_equipment", "drone", "other"];
const LABOR_TYPES = ["harvest", "planting", "spraying", "weeding", "other"];
const fmtINR = (n) => "₹" + Number(n || 0).toLocaleString("en-IN");

export default function EquipmentLabor() {
  const [tab, setTab] = useState("equipment");
  return (
    <div>
      <div className="dash-head">
        <div>
          <h1 className="page-title">Equipment & Labor</h1>
          <p className="page-sub">Farmer-to-farmer equipment rental and labor sharing.</p>
        </div>
      </div>
      <div className="tab-bar">
        {["equipment", "bookings", "labor"].map((t) => (
          <button key={t} className={"tab" + (tab === t ? " active" : "")} onClick={() => setTab(t)}>{t}</button>
        ))}
      </div>
      {tab === "equipment" && <EquipmentTab />}
      {tab === "bookings" && <BookingsTab />}
      {tab === "labor" && <LaborTab />}
    </div>
  );
}

// ---- Equipment ----

function EquipmentTab() {
  const [view, setView] = useState("browse");
  const [listings, setListings] = useState([]);
  const [mine, setMine] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({ machine_type: "tractor", name: "", hourly_rate: "", daily_rate: "", deposit: "", location_label: "" });

  const load = useCallback(() => {
    setLoading(true);
    Promise.all([listEquipment(), listEquipment({ mine: true })])
      .then(([all, own]) => { setListings(all); setMine(own); })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => { load(); }, [load]);

  const handleCreate = async (e) => {
    e.preventDefault();
    await createEquipmentListing({
      machine_type: form.machine_type,
      name: form.name,
      hourly_rate: form.hourly_rate ? parseFloat(form.hourly_rate) : null,
      daily_rate: form.daily_rate ? parseFloat(form.daily_rate) : null,
      deposit: form.deposit ? parseFloat(form.deposit) : null,
      location_label: form.location_label,
    });
    setForm({ machine_type: "tractor", name: "", hourly_rate: "", daily_rate: "", deposit: "", location_label: "" });
    setShowForm(false);
    load();
  };

  return (
    <div>
      <div className="sub-tab-bar">
        <button className={"sub-tab" + (view === "browse" ? " active" : "")} onClick={() => setView("browse")}>Browse nearby</button>
        <button className={"sub-tab" + (view === "mine" ? " active" : "")} onClick={() => setView("mine")}>My listings ({mine.length})</button>
      </div>
      <div style={{ marginBottom: 16 }}>
        <button className="btn" style={{ width: "auto" }} onClick={() => setShowForm(!showForm)}>+ List my equipment</button>
      </div>
      {showForm && (
        <form className="panel" onSubmit={handleCreate} style={{ marginBottom: 16 }}>
          <h3>List Equipment for Rent</h3>
          <div className="form-grid">
            <div className="field"><label>Machine type</label>
              <select value={form.machine_type} onChange={(e) => setForm({ ...form, machine_type: e.target.value })}>
                {MACHINE_TYPES.map((m) => <option key={m} value={m}>{m}</option>)}
              </select>
            </div>
            <div className="field"><label>Name</label><input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="John Deere 5050" required /></div>
            <div className="field"><label>Hourly rate (₹)</label><input type="number" value={form.hourly_rate} onChange={(e) => setForm({ ...form, hourly_rate: e.target.value })} /></div>
            <div className="field"><label>Daily rate (₹)</label><input type="number" value={form.daily_rate} onChange={(e) => setForm({ ...form, daily_rate: e.target.value })} /></div>
            <div className="field"><label>Deposit (₹)</label><input type="number" value={form.deposit} onChange={(e) => setForm({ ...form, deposit: e.target.value })} /></div>
            <div className="field"><label>Location (district)</label><input value={form.location_label} onChange={(e) => setForm({ ...form, location_label: e.target.value })} placeholder="Pune, MH" /></div>
          </div>
          <button className="btn" type="submit" style={{ width: "auto", marginTop: 12 }}>List equipment</button>
        </form>
      )}
      {loading ? <p className="muted">Loading…</p> : view === "browse" ? (
        listings.length === 0 ? <p className="empty">No equipment available for rent nearby.</p> : (
          <div className="product-list">
            {listings.map((l) => <EquipmentCard key={l.id} listing={l} />)}
          </div>
        )
      ) : (
        mine.length === 0 ? <p className="empty">You haven't listed any equipment.</p> : (
          <div className="product-list">
            {mine.map((l) => <EquipmentCard key={l.id} listing={l} isOwner />)}
          </div>
        )
      )}
    </div>
  );
}

function EquipmentCard({ listing, isOwner }) {
  const [showBook, setShowBook] = useState(false);
  const [dates, setDates] = useState({ start: "", end: "" });
  const [msg, setMsg] = useState("");

  const handleBook = async (e) => {
    e.preventDefault();
    setMsg("");
    try {
      await requestEquipmentBooking(listing.id, {
        start_date: new Date(dates.start).toISOString(),
        end_date: new Date(dates.end).toISOString(),
      });
      setMsg("Booking requested! The owner will confirm.");
      setShowBook(false);
    } catch (err) {
      setMsg(err.response?.data?.error || "Could not request booking");
    }
  };

  return (
    <div className="product-row">
      <div className="product-info">
        <strong>{listing.name}</strong>
        <span className="muted"> · {listing.machine_type}</span>
        <div className="muted" style={{ fontSize: 12 }}>
          {listing.location_label || "Location not specified"}
          {listing.daily_rate && ` · ${fmtINR(listing.daily_rate)}/day`}
          {listing.hourly_rate && ` · ${fmtINR(listing.hourly_rate)}/hr`}
          {listing.deposit && ` · deposit ${fmtINR(listing.deposit)}`}
        </div>
      </div>
      {!isOwner && listing.available_for_rent && (
        <div className="product-actions">
          <button onClick={() => setShowBook(!showBook)}>Request booking</button>
        </div>
      )}
      {showBook && (
        <form className="inline-form" style={{ marginTop: 8, width: "100%" }} onSubmit={handleBook}>
          <label>From:</label>
          <input type="date" value={dates.start} onChange={(e) => setDates({ ...dates, start: e.target.value })} required />
          <label>To:</label>
          <input type="date" value={dates.end} onChange={(e) => setDates({ ...dates, end: e.target.value })} required />
          <button className="btn" type="submit" style={{ width: "auto" }}>Request</button>
        </form>
      )}
      {msg && <p className="muted" style={{ fontSize: 12, marginTop: 4 }}>{msg}</p>}
    </div>
  );
}

// ---- Bookings ----

function BookingsTab() {
  const [bookings, setBookings] = useState([]);
  const [loading, setLoading] = useState(true);

  const load = () => {
    setLoading(true);
    listEquipmentBookings().then(setBookings).finally(() => setLoading(false));
  };
  useEffect(() => { load(); }, []);

  const action = async (id, fn, label) => {
    try { await fn(id); load(); }
    catch (err) { alert(err.response?.data?.error || `Could not ${label}`); }
  };

  if (loading) return <p className="muted">Loading bookings…</p>;
  if (bookings.length === 0) return <p className="empty">No equipment bookings yet.</p>;

  return (
    <div>
      {bookings.map((b) => {
        const isOwner = b.listing?.owner_id !== b.renter_id;
        return (
          <div key={b.id} className="order-card">
            <div className="order-head">
              <strong>{b.listing?.name || "Equipment"}</strong>
              <span className="rec-status" data-status={b.status}>{b.status}</span>
              <span className="muted">· {fmtINR(b.total_cost)}</span>
            </div>
            <div className="muted" style={{ fontSize: 12 }}>
              {new Date(b.start_date).toLocaleDateString("en-IN")} → {new Date(b.end_date).toLocaleDateString("en-IN")}
              {b.listing?.latitude && ` · pickup: ${b.listing.latitude.toFixed(4)}, ${b.listing.longitude.toFixed(4)}`}
            </div>
            {b.status === "requested" && isOwner && (
              <button className="btn" style={{ width: "auto", marginTop: 8 }} onClick={() => action(b.id, confirmEquipmentBooking, "confirm")}>Confirm booking →</button>
            )}
            {b.status === "confirmed" && (
              <button className="btn" style={{ width: "auto", marginTop: 8 }} onClick={() => action(b.id, completeEquipmentBooking, "complete")}>Mark complete</button>
            )}
            {["requested", "confirmed"].includes(b.status) && (
              <button className="btn secondary" style={{ width: "auto", marginTop: 8, marginLeft: 8 }} onClick={() => action(b.id, cancelEquipmentBooking, "cancel")}>Cancel</button>
            )}
          </div>
        );
      })}
    </div>
  );
}

// ---- Labor ----

function LaborTab() {
  const [view, setView] = useState("browse");
  const [posts, setPosts] = useState([]);
  const [mine, setMine] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({ title: "", labor_type: "harvest", headcount: 1, pay_rate: "", pay_unit: "per_day", start_date: "", end_date: "", location_label: "" });

  const load = useCallback(() => {
    setLoading(true);
    Promise.all([listLaborPosts(), listLaborPosts({ mine: true })])
      .then(([all, own]) => { setPosts(all); setMine(own); })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => { load(); }, [load]);

  const handleCreate = async (e) => {
    e.preventDefault();
    await createLaborPost({
      title: form.title,
      labor_type: form.labor_type,
      headcount: parseInt(form.headcount),
      pay_rate: form.pay_rate ? parseFloat(form.pay_rate) : null,
      pay_unit: form.pay_unit,
      start_date: form.start_date ? new Date(form.start_date).toISOString() : null,
      end_date: form.end_date ? new Date(form.end_date).toISOString() : null,
      location_label: form.location_label,
    });
    setForm({ title: "", labor_type: "harvest", headcount: 1, pay_rate: "", pay_unit: "per_day", start_date: "", end_date: "", location_label: "" });
    setShowForm(false);
    load();
  };

  return (
    <div>
      <div className="sub-tab-bar">
        <button className={"sub-tab" + (view === "browse" ? " active" : "")} onClick={() => setView("browse")}>Open posts</button>
        <button className={"sub-tab" + (view === "mine" ? " active" : "")} onClick={() => setView("mine")}>My posts ({mine.length})</button>
      </div>
      <div style={{ marginBottom: 16 }}>
        <button className="btn" style={{ width: "auto" }} onClick={() => setShowForm(!showForm)}>+ Post labor need</button>
      </div>
      {showForm && (
        <form className="panel" onSubmit={handleCreate} style={{ marginBottom: 16 }}>
          <h3>Post a Labor Need</h3>
          <div className="form-grid">
            <div className="field"><label>Title</label><input value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder="Harvest crew needed" required /></div>
            <div className="field"><label>Labor type</label>
              <select value={form.labor_type} onChange={(e) => setForm({ ...form, labor_type: e.target.value })}>
                {LABOR_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
              </select>
            </div>
            <div className="field"><label>Headcount</label><input type="number" min="1" value={form.headcount} onChange={(e) => setForm({ ...form, headcount: e.target.value })} /></div>
            <div className="field"><label>Pay rate (₹)</label><input type="number" value={form.pay_rate} onChange={(e) => setForm({ ...form, pay_rate: e.target.value })} /></div>
            <div className="field"><label>Pay unit</label>
              <select value={form.pay_unit} onChange={(e) => setForm({ ...form, pay_unit: e.target.value })}>
                <option value="per_day">per day</option>
                <option value="per_hour">per hour</option>
                <option value="per_task">per task</option>
              </select>
            </div>
            <div className="field"><label>Start date</label><input type="date" value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} /></div>
            <div className="field"><label>End date</label><input type="date" value={form.end_date} onChange={(e) => setForm({ ...form, end_date: e.target.value })} /></div>
            <div className="field"><label>Location (district)</label><input value={form.location_label} onChange={(e) => setForm({ ...form, location_label: e.target.value })} placeholder="Nashik, MH" /></div>
          </div>
          <button className="btn" type="submit" style={{ width: "auto", marginTop: 12 }}>Post</button>
        </form>
      )}
      {loading ? <p className="muted">Loading…</p> : view === "browse" ? (
        posts.length === 0 ? <p className="empty">No open labor posts.</p> : (
          <div className="product-list">
            {posts.map((p) => <LaborCard key={p.id} post={p} onChanged={load} />)}
          </div>
        )
      ) : (
        mine.length === 0 ? <p className="empty">You haven't posted any labor needs.</p> : (
          <div className="product-list">
            {mine.map((p) => <LaborCard key={p.id} post={p} isOwner onChanged={load} />)}
          </div>
        )
      )}
    </div>
  );
}

function LaborCard({ post, isOwner, onChanged }) {
  const [showApply, setShowApply] = useState(false);
  const [appForm, setAppForm] = useState({ name: "", phone: "", experience: "" });
  const [detail, setDetail] = useState(null);

  useEffect(() => {
    if (isOwner && !detail) getLaborPost(post.id).then(setDetail);
  }, [isOwner, post.id, detail]);

  const handleApply = async (e) => {
    e.preventDefault();
    try {
      await applyToLaborPost(post.id, {
        applicant_name: appForm.name,
        applicant_phone: appForm.phone,
        experience: appForm.experience,
      });
      setShowApply(false);
      alert("Application submitted!");
    } catch (err) {
      alert(err.response?.data?.error || "Could not apply");
    }
  };

  const handleReviewApp = async (aid, decision) => {
    await reviewLaborApplication(aid, decision);
    setDetail(null);
    onChanged();
  };

  return (
    <div className="product-row">
      <div className="product-info">
        <strong>{post.title}</strong>
        <span className="rec-status" data-status={post.status === "open" ? "issued" : "accepted"}>{post.status}</span>
        <div className="muted" style={{ fontSize: 12 }}>
          {post.labor_type} · {post.headcount} people
          {post.pay_rate && ` · ${fmtINR(post.pay_rate)}/${post.pay_unit?.replace("per_", "")}`}
          {` · ${post.location_label || "location not specified"}`}
        </div>
        {post.description && <p className="muted" style={{ fontSize: 13, margin: "4px 0 0" }}>{post.description}</p>}
      </div>
      {!isOwner && post.status === "open" && (
        <div className="product-actions">
          <button onClick={() => setShowApply(!showApply)}>Apply</button>
        </div>
      )}
      {showApply && (
        <form className="inline-form" style={{ marginTop: 8, width: "100%", flexWrap: "wrap" }} onSubmit={handleApply}>
          <input value={appForm.name} onChange={(e) => setAppForm({ ...appForm, name: e.target.value })} placeholder="Your name" required />
          <input value={appForm.phone} onChange={(e) => setAppForm({ ...appForm, phone: e.target.value })} placeholder="Phone" required />
          <input value={appForm.experience} onChange={(e) => setAppForm({ ...appForm, experience: e.target.value })} placeholder="Experience" />
          <button className="btn" type="submit" style={{ width: "auto" }}>Submit</button>
        </form>
      )}
      {isOwner && detail?.applications?.length > 0 && (
        <div style={{ marginTop: 8, width: "100%" }}>
          <strong style={{ fontSize: 13 }}>{detail.applications.length} application(s):</strong>
          {detail.applications.map((a) => (
            <div key={a.id} className="muted" style={{ fontSize: 12, marginTop: 4 }}>
              {a.applicant_name} ({a.applicant_phone}) — {a.experience || "no experience noted"}
              <span className="rec-status" data-status={a.status === "accepted" ? "accepted" : "issued"} style={{ marginLeft: 6 }}>{a.status}</span>
              {a.status === "pending" && (
                <>
                  <button style={{ marginLeft: 8, fontSize: 12 }} onClick={() => handleReviewApp(a.id, "accepted")}>Accept</button>
                  <button style={{ marginLeft: 4, fontSize: 12 }} onClick={() => handleReviewApp(a.id, "rejected")}>Reject</button>
                </>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
