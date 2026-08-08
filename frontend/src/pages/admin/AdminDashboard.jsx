import { useEffect, useState } from "react";
import { getAdminOverview } from "../../api/endpoints";

function StatCard({ label, value, sub }) {
  return (
    <div className="panel stat-card">
      <div className="stat-value">{value}</div>
      <div className="stat-label">{label}</div>
      {sub && <div className="stat-sub muted">{sub}</div>}
    </div>
  );
}

export default function AdminDashboard() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getAdminOverview()
      .then(setData)
      .catch((e) => setError(e.response?.data?.error || "Failed to load overview"));
  }, []);

  if (error) return <div className="panel"><div className="error">{error}</div></div>;
  if (!data) return <div className="panel"><p className="muted">Loading platform overview…</p></div>;

  return (
    <div>
      <h1>Admin Overview</h1>
      <p className="sub muted">Platform-wide realtime stats (Part L.2)</p>

      <h2 className="section-title">Users</h2>
      <div className="stat-grid">
        <StatCard label="Total Farmers" value={data.users.total_farmers} />
        <StatCard label="Active (7d)" value={data.users.active_farmers_7d} />
        <StatCard label="Companies" value={data.users.companies} />
      </div>

      <h2 className="section-title">Platform Activity</h2>
      <div className="stat-grid">
        <StatCard label="Farms" value={data.farms} />
        <StatCard label="Crop Scans" value={data.scans} />
        <StatCard label="Tasks" value={data.tasks} />
        <StatCard label="Community Posts" value={data.community.posts} />
        <StatCard label="Equipment Listings" value={data.equipment_labor.equipment_listings} />
        <StatCard label="Labor Posts" value={data.equipment_labor.labor_posts} />
      </div>

      <h2 className="section-title">AI Intelligence</h2>
      <div className="stat-grid">
        <StatCard label="Recommendations" value={data.ai.recommendations} />
        <StatCard label="Outcomes Logged" value={data.ai.outcomes_logged}
                  sub="Closing the loop" />
      </div>

      <h2 className="section-title">Marketplace</h2>
      <div className="stat-grid">
        <StatCard label="Products" value={data.marketplace.products} />
        <StatCard label="Orders" value={data.marketplace.orders} />
      </div>

      <h2 className="section-title">India-Specific</h2>
      <div className="stat-grid">
        <StatCard label="Schemes" value={data.schemes.catalog} />
        <StatCard label="Insurance Policies" value={data.schemes.insurance_policies} />
        <StatCard label="Insurance Claims" value={data.schemes.insurance_claims} />
        <StatCard label="Regional Alerts" value={data.schemes.regional_alerts} />
        <StatCard label="Expert Profiles" value={data.experts.profiles} />
        <StatCard label="Consultations" value={data.experts.consultations} />
      </div>

      <h2 className="section-title">Verification & Notifications</h2>
      <div className="stat-grid">
        <StatCard label="Pending Verifications" value={data.verification.pending}
                  sub={data.verification.pending > 0 ? "Needs review" : "All clear"} />
        <StatCard label="Approved Verifications" value={data.verification.approved} />
        <StatCard label="Notifications Sent" value={data.notifications.total} />
        <StatCard label="SMS Mirrored" value={data.notifications.sms_mirrored}
                  sub="CRITICAL + HIGH only" />
        <StatCard label="Badges Awarded" value={data.gamification.badges_awarded} />
      </div>
    </div>
  );
}
