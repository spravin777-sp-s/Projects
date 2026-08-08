import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";

export default function RoleSelect() {
  const [role, setRole] = useState(null);
  const navigate = useNavigate();

  const proceed = () => {
    if (role === "farmer") navigate("/auth/register/farmer");
    else if (role === "company") navigate("/auth/register/company");
  };

  return (
    <div className="center-screen">
      <div className="card">
        <h1>Who are you?</h1>
        <p className="sub">Choose how you'll use CropTech. You can manage multiple farms later.</p>
        <div className="role-grid">
          <button className={`role-card ${role === "farmer" ? "selected" : ""}`} onClick={() => setRole("farmer")}>
            <div className="t">I am a Farmer</div>
            <div className="d">Manage my land, crops, weather and money.</div>
          </button>
          <button className={`role-card ${role === "company" ? "selected" : ""}`} onClick={() => setRole("company")}>
            <div className="t">I represent an Agriculture Company</div>
            <div className="d">Sell products and reach farmers.</div>
          </button>
        </div>
        <button className="btn" disabled={!role} onClick={proceed}>Continue</button>
        <p className="sub" style={{ marginTop: 14, textAlign: "center" }}>
          Already have an account? <Link to="/auth/login">Log in</Link>
        </p>
      </div>
    </div>
  );
}
