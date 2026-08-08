import { Outlet, Link, useNavigate, NavLink } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

const NAV = [
  { to: "/admin", label: "Overview", end: true },
  { to: "/admin/farmers", label: "Farmers" },
  { to: "/admin/companies", label: "Companies" },
  { to: "/admin/ai", label: "AI Control" },
  { to: "/admin/alerts", label: "Alert Rules" },
  { to: "/admin/audit-logs", label: "Audit Logs" },
  { to: "/admin/moderation", label: "Moderation" },
  { to: "/admin/system", label: "System Health" },
];

export default function AdminLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const doLogout = () => {
    logout();
    navigate("/");
  };

  return (
    <div className="app-shell admin-shell">
      <header className="topbar admin-topbar">
        <div className="container topbar-inner">
          <Link to="/admin" className="brand">
            <span className="brand-mark admin-mark" /> CropTech Admin
          </Link>
          <div className="topbar-right">
            <span className="muted">{user?.name}</span>
            <button onClick={doLogout}>Log out</button>
          </div>
        </div>
      </header>
      <nav className="subnav">
        <div className="container subnav-inner">
          {NAV.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) => "nav-link" + (isActive ? " active" : "")}
            >
              {item.label}
            </NavLink>
          ))}
        </div>
      </nav>
      <main className="container page">
        <Outlet />
      </main>
    </div>
  );
}
