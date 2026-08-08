import { useState } from "react";
import { Link, useNavigate, useLocation } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";

export default function RegisterFarmer() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const isCompany = location.pathname.includes("/company");
  const role = isCompany ? "company" : "farmer";

  const [form, setForm] = useState({ name: "", phone: "", password: "", preferred_language: "en" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const user = await register({ ...form, role });
      if (role === "farmer") {
        navigate("/onboarding/farmer");
      } else {
        // Company onboarding form lives in a later phase; route to home for now.
        navigate("/");
      }
    } catch (err) {
      setError(err.response?.data?.error || "Could not register. Try again.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="center-screen">
      <div className="card">
        <h1>{isCompany ? "Company account" : "Create your farm account"}</h1>
        <p className="sub">
          {isCompany ? "Register your agriculture company." : "Three quick steps and you're on your dashboard."}
        </p>
        <form onSubmit={submit}>
          <div className="field">
            <label>Full name</label>
            <input value={form.name} onChange={set("name")} placeholder="e.g. Rajesh Kumar" autoComplete="name" />
          </div>
          <div className="field">
            <label>Phone number</label>
            <input value={form.phone} onChange={set("phone")} placeholder="e.g. +91 90000 00000" autoComplete="tel" />
          </div>
          <div className="field">
            <label>Password</label>
            <input type="password" value={form.password} onChange={set("password")} placeholder="At least 6 characters" autoComplete="new-password" />
          </div>
          <div className="field">
            <label>Preferred language</label>
            <select value={form.preferred_language} onChange={set("preferred_language")}>
              <option value="en">English</option>
              <option value="hi">हिन्दी (Hindi)</option>
              <option value="mr">मराठी (Marathi)</option>
              <option value="ta">தமிழ் (Tamil)</option>
              <option value="te">తెలుగు (Telugu)</option>
              <option value="kn">ಕನ್ನಡ (Kannada)</option>
              <option value="bn">বাংলা (Bengali)</option>
              <option value="gu">ગુજરાતી (Gujarati)</option>
              <option value="pa">ਪੰਜਾਬੀ (Punjabi)</option>
            </select>
          </div>
          {error && <div className="error">{error}</div>}
          <button className="btn" disabled={busy} type="submit">
            {busy ? "Creating…" : "Create account"}
          </button>
        </form>
        <p className="sub" style={{ marginTop: 14, textAlign: "center" }}>
          Already registered? <Link to="/auth/login">Log in</Link>
        </p>
      </div>
    </div>
  );
}
