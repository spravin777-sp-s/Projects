import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function PublicHome() {
  const { user } = useAuth();
  const dest = user
    ? user.role === "farmer"
      ? "/farmer"
      : user.role === "company"
      ? "/company"
      : "/"
    : "/auth/register";

  return (
    <div className="center-screen" style={{ background: "linear-gradient(180deg, #0f3d24, #1f6f43 60%, #2e9b5e)" }}>
      <div style={{ textAlign: "center", color: "#fff", maxWidth: 640 }}>
        <div className="brand" style={{ justifyContent: "center", color: "#fff", fontSize: 20, marginBottom: 16 }}>
          <span className="brand-mark" /> CropTech Console
        </div>
        <h1 style={{ fontSize: 34, margin: "0 0 12px", lineHeight: 1.15 }}>
          The Intelligence Behind Better Farming.
        </h1>
        <p style={{ fontSize: 17, opacity: 0.9, lineHeight: 1.5, margin: "0 auto 28px", maxWidth: 520 }}>
          Real-time agricultural intelligence that helps farmers understand their land, protect their crops,
          manage their money and make better decisions.
        </p>
        <div style={{ display: "flex", gap: 12, justifyContent: "center" }}>
          <Link to={dest} className="btn" style={{ width: "auto", padding: "12px 22px", background: "#fff", color: "var(--green-900)" }}>
            {user ? "Go to Dashboard" : "Start Your Farm"}
          </Link>
          {!user && (
            <Link to="/auth/login" className="btn secondary" style={{ width: "auto", padding: "12px 22px", background: "transparent", color: "#fff", border: "1px solid rgba(255,255,255,0.5)" }}>
              Log In
            </Link>
          )}
        </div>
        <p style={{ marginTop: 32, fontSize: 12, opacity: 0.6 }}>
          Phase 4 · India-Specific — government schemes, crop insurance, regional pest network, expert consultation & community
        </p>
      </div>
    </div>
  );
}
