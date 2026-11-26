import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { useLanguage } from "../context/LanguageContext";
import Mascot from "../components/Mascot";
import LanguageSwitcher from "../components/LanguageSwitcher";
import { IconDroplet } from "../components/Icons";

export default function AuthPage() {
  const { t } = useLanguage();
  const [mode, setMode] = useState("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const { login, register, demoLogin } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      if (mode === "login") {
        await login(email, password);
      } else {
        await register(email, password, name);
      }
      navigate("/app");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleTryDemo = async () => {
    setError(null);
    setBusy(true);
    try {
      await demoLogin();
      navigate("/app");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="grid min-h-screen bg-[var(--bg-app)] text-[var(--text-primary)] md:grid-cols-2">
      <div className="relative hidden flex-col justify-between overflow-hidden bg-navy-950 p-10 text-teal-50 md:flex">
        <div className="absolute inset-0 opacity-40">
          <svg width="100%" height="100%" viewBox="0 0 400 600" preserveAspectRatio="xMidYMid slice">
            {Array.from({ length: 6 }).map((_, i) => (
              <circle key={i} cx={80 + i * 50} cy={100 + i * 80} r="90" fill="none" stroke="#2fd0b8" strokeWidth="1" />
            ))}
          </svg>
        </div>
        <div className="relative flex items-center gap-2 font-display text-lg font-semibold">
          <IconDroplet /> JalRakshak AI
        </div>
        <div className="relative flex flex-col items-center gap-6 text-center">
          <Mascot size={160} />
          <blockquote className="max-w-sm text-sm text-teal-100/80">
            "Every litre lost to an undetected leak is a litre that never reaches the people who need it."
          </blockquote>
        </div>
        <p className="relative text-xs text-teal-200/60">
          TiH Hackathon · E-Summit'26, IIT Bombay — AI in Water Management
        </p>
      </div>

      <div className="flex items-center justify-center p-8">
        <div className="w-full max-w-sm">
          <div className="mb-8 flex items-center justify-between md:hidden">
            <Link to="/" className="flex items-center gap-2 font-display text-lg font-semibold">
              <IconDroplet className="text-teal-500" /> JalRakshak AI
            </Link>
            <LanguageSwitcher />
          </div>
          <div className="mb-4 hidden justify-end md:flex">
            <LanguageSwitcher />
          </div>

          <div className="mb-6 flex rounded-full border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-1">
            {["login", "register"].map((m) => (
              <button
                key={m}
                onClick={() => {
                  setMode(m);
                  setError(null);
                }}
                className={`flex-1 rounded-full py-2 text-sm font-medium transition-colors ${
                  mode === m ? "bg-teal-500 text-navy-950" : "text-[var(--text-secondary)]"
                }`}
              >
                {m === "login" ? t("signIn") : t("createAccount")}
              </button>
            ))}
          </div>

          <h2 className="font-display text-xl font-semibold">
            {mode === "login" ? t("welcomeBack") : t("createAccountTitle")}
          </h2>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            {mode === "login" ? t("signInSubtitle") : t("registerSubtitle")}
          </p>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            {mode === "register" && (
              <div>
                <label className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">{t("name")}</label>
                <input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-2 text-sm outline-none focus:border-teal-500"
                  placeholder="Operator name"
                />
              </div>
            )}
            <div>
              <label className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">{t("email")}</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-2 text-sm outline-none focus:border-teal-500"
                placeholder="you@utility.org"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">{t("password")}</label>
              <input
                type="password"
                required
                minLength={6}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-2 text-sm outline-none focus:border-teal-500"
                placeholder="At least 6 characters"
              />
            </div>

            {error && (
              <p className="rounded-lg bg-coral-500/10 px-3 py-2 text-sm text-coral-600 dark:text-coral-400">
                {error}
              </p>
            )}

            <button
              type="submit"
              disabled={busy}
              className="w-full rounded-lg bg-teal-500 py-2.5 text-sm font-semibold text-navy-950 hover:bg-teal-400 disabled:opacity-60"
            >
              {busy ? "Please wait..." : mode === "login" ? t("signIn") : t("createAccount")}
            </button>
          </form>

          <div className="my-5 flex items-center gap-3 text-xs text-[var(--text-muted)]">
            <span className="h-px flex-1 bg-[var(--border-subtle)]" />
            or
            <span className="h-px flex-1 bg-[var(--border-subtle)]" />
          </div>

          <button
            onClick={handleTryDemo}
            disabled={busy}
            className="w-full rounded-lg border border-teal-500/40 bg-teal-500/10 py-2.5 text-sm font-semibold text-teal-700 transition-colors hover:bg-teal-500/20 disabled:opacity-60 dark:text-teal-300"
          >
            {t("tryDemo")}
          </button>
          <p className="mt-2 text-center text-xs text-[var(--text-muted)]">{t("tryDemoHint")}</p>

          <Link to="/" className="mt-6 hidden text-center text-xs text-[var(--text-muted)] hover:underline md:block">
            ← Back to landing page
          </Link>
        </div>
      </div>
    </div>
  );
}
