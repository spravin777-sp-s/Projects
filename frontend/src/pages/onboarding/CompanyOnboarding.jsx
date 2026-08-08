import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { completeCompanyProfile } from "../../api/endpoints";

export default function CompanyOnboarding() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ company_name: "", business_type: "fertilizers" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await completeCompanyProfile(form.company_name, form.business_type);
      navigate("/company");
    } catch (err) {
      setError(err.response?.data?.error || "Could not save profile.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="center-screen">
      <div className="card">
        <h1>Welcome, {user?.name?.split(" ")[0]}</h1>
        <p className="sub">Tell us about your company to get started.</p>
        <form onSubmit={submit}>
          <div className="field">
            <label>Company name</label>
            <input value={form.company_name} onChange={set("company_name")} placeholder="e.g. GreenGrow Agro" />
          </div>
          <div className="field">
            <label>Business type</label>
            <select value={form.business_type} onChange={set("business_type")}>
              <option value="fertilizers">Fertilizers</option>
              <option value="seeds">Seeds</option>
              <option value="crop_protection">Crop Protection</option>
              <option value="machinery">Machinery</option>
              <option value="irrigation">Irrigation</option>
              <option value="tools">Tools</option>
              <option value="soil_products">Soil Products</option>
              <option value="services">Services</option>
            </select>
          </div>
          {error && <p className="error">{error}</p>}
          <button className="btn" type="submit" disabled={busy} style={{ width: "100%" }}>
            {busy ? "Saving…" : "Continue to Dashboard"}
          </button>
        </form>
      </div>
    </div>
  );
}
