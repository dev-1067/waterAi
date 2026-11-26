import { useTheme } from "../hooks/useTheme";
import { IconSun, IconMoon, IconMonitor } from "./Icons";

const OPTIONS = [
  { key: "light", icon: IconSun, label: "Light" },
  { key: "dark", icon: IconMoon, label: "Dark" },
  { key: "system", icon: IconMonitor, label: "System" },
];

export default function ThemeToggle() {
  const { mode, setMode } = useTheme();
  return (
    <div className="inline-flex items-center gap-0.5 rounded-full border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-1">
      {OPTIONS.map(({ key, icon: Icon, label }) => (
        <button
          key={key}
          onClick={() => setMode(key)}
          title={label}
          aria-label={label}
          className={`flex h-7 w-7 items-center justify-center rounded-full transition-colors ${
            mode === key
              ? "bg-teal-500 text-white"
              : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
          }`}
        >
          <Icon />
        </button>
      ))}
    </div>
  );
}
