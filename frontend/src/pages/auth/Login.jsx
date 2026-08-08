import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";

export default function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ phone: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const user = await login(form);
      navigate(user.role === "admin" ? "/admin"
        : user.role === "farmer" ? "/farmer"
        : "/company");
    } catch (err) {
      setError(err.response?.data?.error || "Could not log in. Check your details.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="center-screen">
      <div className="card">
        <h1>Welcome back</h1>
        <p className="sub">Log in to your CropTech dashboard.</p>
        <form onSubmit={submit}>
          <div className="field">
            <label>Phone number</label>
            <input value={form.phone} onChange={set("phone")} placeholder="+91 90000 00000" autoComplete="tel" />
          </div>
          <div className="field">
            <label>Password</label>
            <input type="password" value={form.password} onChange={set("password")} placeholder="Your password" autoComplete="current-password" />
          </div>
          {error && <div className="error">{error}</div>}
          <button className="btn" disabled={busy} type="submit">{busy ? "Logging in…" : "Log in"}</button>
        </form>
        <p className="sub" style={{ marginTop: 14, textAlign: "center" }}>
          New to CropTech? <Link to="/auth/register">Start your farm</Link>
        </p>
      </div>
    </div>
  );
}
