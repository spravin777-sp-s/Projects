import { Outlet, Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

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
            <Link to="/farmer/farm" style={{ fontSize: 14 }}>My Farm</Link>
            <button onClick={doLogout}>Log out</button>
          </div>
        </div>
      </header>
      <main className="container page">
        <Outlet />
      </main>
    </div>
  );
}
