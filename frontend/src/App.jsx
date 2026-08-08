import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./context/AuthContext";
import PublicHome from "./pages/PublicHome";
import RoleSelect from "./pages/auth/RoleSelect";
import RegisterFarmer from "./pages/auth/RegisterFarmer";
import Login from "./pages/auth/Login";
import FarmerOnboarding from "./pages/onboarding/FarmerOnboarding";
import FarmerDashboard from "./pages/farmer/FarmerDashboard";
import FarmsPage from "./pages/farmer/FarmsPage";
import FieldDetail from "./pages/farmer/FieldDetail";
import WeatherCenter from "./pages/farmer/WeatherCenter";
import TasksPage from "./pages/farmer/TasksPage";
import FinancePage from "./pages/farmer/FinancePage";
import CropsPage from "./pages/farmer/CropsPage";
import AIAdvisor from "./pages/farmer/AIAdvisor";
import CropScanner from "./pages/farmer/CropScanner";
import Layout from "./components/Layout";

function RequireAuth({ children }) {
  const { user, loading } = useAuth();
  if (loading) return <div className="center-screen"><div className="card"><p className="muted">Loading…</p></div></div>;
  if (!user) return <Navigate to="/auth/login" replace />;
  return children;
}

function RequireFarmer({ children }) {
  const { user } = useAuth();
  if (user?.role !== "farmer") return <Navigate to="/" replace />;
  return children;
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<PublicHome />} />
      <Route path="/auth/register" element={<RoleSelect />} />
      <Route path="/auth/register/farmer" element={<RegisterFarmer />} />
      <Route path="/auth/register/company" element={<RegisterFarmer />} />
      <Route path="/auth/login" element={<Login />} />

      <Route
        path="/onboarding/farmer"
        element={
          <RequireAuth>
            <FarmerOnboarding />
          </RequireAuth>
        }
      />

      <Route
        element={
          <RequireAuth>
            <RequireFarmer>
              <Layout />
            </RequireFarmer>
          </RequireAuth>
        }
      >
        <Route path="/farmer" element={<FarmerDashboard />} />
        <Route path="/farmer/farm" element={<FarmsPage />} />
        <Route path="/farmer/farm/:farmId/field/:fieldId" element={<FieldDetail />} />
        <Route path="/farmer/crops" element={<CropsPage />} />
        <Route path="/farmer/weather" element={<WeatherCenter />} />
        <Route path="/farmer/tasks" element={<TasksPage />} />
        <Route path="/farmer/finance" element={<FinancePage />} />
        <Route path="/farmer/ai" element={<AIAdvisor />} />
        <Route path="/farmer/scan" element={<CropScanner />} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
