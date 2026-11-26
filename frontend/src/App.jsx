import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { LanguageProvider } from "./context/LanguageContext";
import LandingPage from "./pages/LandingPage";
import AuthPage from "./pages/AuthPage";
import DashboardLayout from "./pages/DashboardLayout";
import OverviewPage from "./pages/OverviewPage";
import NetworkMapPage from "./pages/NetworkMapPage";
import SimulatePage from "./pages/SimulatePage";
import ModelsPage from "./pages/ModelsPage";
import Mascot from "./components/Mascot";

function RequireAuth({ children }) {
  const { user, checking } = useAuth();
  if (checking) {
    return (
      <div className="flex h-screen items-center justify-center bg-[var(--bg-app)]">
        <Mascot size={80} />
      </div>
    );
  }
  if (!user) return <Navigate to="/auth" replace />;
  return children;
}

export default function App() {
  return (
    <LanguageProvider>
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/auth" element={<AuthPage />} />
          <Route
            path="/app"
            element={
              <RequireAuth>
                <DashboardLayout />
              </RequireAuth>
            }
          >
            <Route index element={<OverviewPage />} />
            <Route path="network" element={<NetworkMapPage />} />
            <Route path="simulate" element={<SimulatePage />} />
            <Route path="models" element={<ModelsPage />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
    </LanguageProvider>
  );
}
