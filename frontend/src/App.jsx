import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./context/AuthContext";
import PublicHome from "./pages/PublicHome";
import WeatherPreview from "./pages/WeatherPreview";
import RoleSelect from "./pages/auth/RoleSelect";
import RegisterFarmer from "./pages/auth/RegisterFarmer";
import Login from "./pages/auth/Login";
import FarmerOnboarding from "./pages/onboarding/FarmerOnboarding";
import CompanyOnboarding from "./pages/onboarding/CompanyOnboarding";
import FarmerDashboard from "./pages/farmer/FarmerDashboard";
import FarmsPage from "./pages/farmer/FarmsPage";
import FieldDetail from "./pages/farmer/FieldDetail";
import WeatherCenter from "./pages/farmer/WeatherCenter";
import TasksPage from "./pages/farmer/TasksPage";
import FinancePage from "./pages/farmer/FinancePage";
import CropsPage from "./pages/farmer/CropsPage";
import AIAdvisor from "./pages/farmer/AIAdvisor";
import CropScanner from "./pages/farmer/CropScanner";
import Marketplace from "./pages/farmer/Marketplace";
import EquipmentLabor from "./pages/farmer/EquipmentLabor";
import Schemes from "./pages/farmer/Schemes";
import RegionalAlerts from "./pages/farmer/RegionalAlerts";
import Experts from "./pages/farmer/Experts";
import Community from "./pages/farmer/Community";
import CompanyPortal from "./pages/company/CompanyPortal";
import Layout from "./components/Layout";
import CompanyLayout from "./components/CompanyLayout";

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

function RequireCompany({ children }) {
  const { user } = useAuth();
  if (user?.role !== "company") return <Navigate to="/" replace />;
  return children;
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<PublicHome />} />
      <Route path="/weather" element={<WeatherPreview />} />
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
        path="/onboarding/company"
        element={
          <RequireAuth>
            <RequireCompany>
              <CompanyOnboarding />
            </RequireCompany>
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
        <Route path="/farmer/marketplace" element={<Marketplace />} />
        <Route path="/farmer/equipment" element={<EquipmentLabor />} />
        <Route path="/farmer/schemes" element={<Schemes />} />
        <Route path="/farmer/regional-alerts" element={<RegionalAlerts />} />
        <Route path="/farmer/experts" element={<Experts />} />
        <Route path="/farmer/community" element={<Community />} />
      </Route>

      <Route
        element={
          <RequireAuth>
            <RequireCompany>
              <CompanyLayout />
            </RequireCompany>
          </RequireAuth>
        }
      >
        <Route path="/company" element={<CompanyPortal />} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
