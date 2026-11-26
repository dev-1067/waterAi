import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { useLanguage } from "../context/LanguageContext";
import ThemeToggle from "../components/ThemeToggle";
import LanguageSwitcher from "../components/LanguageSwitcher";
import { IconDroplet, IconGauge, IconMap, IconPlay, IconChart, IconLogout } from "../components/Icons";

export default function DashboardLayout() {
  const { user, logout } = useAuth();
  const { t } = useLanguage();
  const navigate = useNavigate();

  const NAV = [
    { to: "/app", label: t("navOverview"), icon: IconGauge, end: true },
    { to: "/app/network", label: t("navNetworkMap"), icon: IconMap },
    { to: "/app/simulate", label: t("navRunSimulation"), icon: IconPlay },
    { to: "/app/models", label: t("navModelMetrics"), icon: IconChart },
  ];

  const handleLogout = async () => {
    await logout();
    navigate("/");
  };

  return (
    <div className="flex h-screen bg-[var(--bg-app)] text-[var(--text-primary)]">
      <aside className="flex w-60 flex-col border-r border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4">
        <div className="mb-8 flex items-center gap-2 px-2 font-display text-base font-semibold">
          <IconDroplet className="text-teal-500" />
          JalRakshak
        </div>
        <nav className="flex-1 space-y-1">
          {NAV.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                  isActive
                    ? "bg-teal-500/15 text-teal-600 dark:text-teal-300"
                    : "text-[var(--text-secondary)] hover:bg-[var(--bg-app)]"
                }`
              }
            >
              <Icon />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="mt-6 border-t border-[var(--border-subtle)] pt-4">
          <p className="truncate px-2 text-sm font-medium">{user?.name}</p>
          <p className="truncate px-2 text-xs text-[var(--text-muted)]">{user?.email}</p>
          <button
            onClick={handleLogout}
            className="mt-3 flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm text-[var(--text-secondary)] hover:bg-[var(--bg-app)]"
          >
            <IconLogout /> {t("signOut")}
          </button>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-end gap-3 border-b border-[var(--border-subtle)] px-6 py-3">
          <LanguageSwitcher />
          <ThemeToggle />
        </header>
        <main className="flex-1 overflow-y-auto p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
