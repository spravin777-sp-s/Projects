import { Outlet, Link, useNavigate, NavLink } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

const NAV = [
  { to: "/farmer", label: "Home", end: true },
  { to: "/farmer/farm", label: "Farm" },
  { to: "/farmer/crops", label: "Crops" },
  { to: "/farmer/scan", label: "Scan" },
  { to: "/farmer/weather", label: "Weather" },
  { to: "/farmer/ai", label: "AI" },
  { to: "/farmer/tasks", label: "Tasks" },
  { to: "/farmer/finance", label: "Finance" },
  { to: "/farmer/marketplace", label: "Market" },
  { to: "/farmer/equipment", label: "Equipment" },
  { to: "/farmer/schemes", label: "Schemes" },
  { to: "/farmer/regional-alerts", label: "Alerts" },
  { to: "/farmer/experts", label: "Experts" },
  { to: "/farmer/community", label: "Community" },
];

export default function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const doLogout = () => {
    logout();
    navigate("/");
  };

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="container topbar-inner">
          <Link to="/farmer" className="brand">
            <span className="brand-mark" /> CropTech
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
