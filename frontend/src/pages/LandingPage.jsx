import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import Mascot from "../components/Mascot";
import ThemeToggle from "../components/ThemeToggle";
import LanguageSwitcher from "../components/LanguageSwitcher";
import { useLanguage } from "../context/LanguageContext";
import { useAuth } from "../context/AuthContext";
import { IconDroplet, IconGauge, IconShieldCheck, IconMap, IconAlert } from "../components/Icons";

const FEATURES = [
  {
    icon: IconGauge,
    title: "Trained on real hydraulics",
    body: "Not a mock-up - every reading comes from a live EPANET/WNTR simulation of the Net3 benchmark network, the same one researchers use to validate leak-detection work.",
  },
  {
    icon: IconAlert,
    title: "Catches what matters",
    body: "A random-forest and gradient-boosted ensemble flags leaks from pressure-residual evidence alone, honestly reported: strong on medium/large leaks, transparent about the hard, near-noise-floor cases.",
  },
  {
    icon: IconMap,
    title: "Zone-level localization",
    body: "The network is split into 10 isolation zones behind real candidate valve points - the model narrows a leak to a zone, not just 'somewhere'.",
  },
  {
    icon: IconShieldCheck,
    title: "Auto-isolation, instantly",
    body: "Once a zone is identified, JalRakshak proposes exactly which boundary pipes to close - and shows the litres of water that action would have saved.",
  },
];

const STATS = [
  { value: "92", label: "junctions monitored" },
  { value: "10", label: "isolation zones" },
  { value: "98%", label: "confirmed-alarm precision" },
  { value: "3", label: "languages supported" },
];

export default function LandingPage() {
  const { t } = useLanguage();
  const { demoLogin } = useAuth();
  const navigate = useNavigate();
  const [demoLoading, setDemoLoading] = useState(false);

  const handleTryDemo = async () => {
    setDemoLoading(true);
    try {
      await demoLogin();
      navigate("/app");
    } catch {
      navigate("/auth");
    } finally {
      setDemoLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[var(--bg-app)] text-[var(--text-primary)]">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-6 py-5">
        <div className="flex items-center gap-2 font-display text-lg font-semibold">
          <IconDroplet className="text-teal-500" />
          JalRakshak <span className="text-teal-500">AI</span>
        </div>
        <div className="flex items-center gap-3">
          <LanguageSwitcher />
          <ThemeToggle />
          <Link
            to="/auth"
            className="rounded-full bg-navy-900 px-4 py-2 text-sm font-medium text-white hover:bg-navy-800 dark:bg-teal-500 dark:hover:bg-teal-400 dark:text-navy-950"
          >
            {t("signIn")}
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-6">
        <section className="grid items-center gap-10 py-16 md:grid-cols-2 md:py-24">
          <motion.div
            initial={{ opacity: 0, y: 24 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, ease: "easeOut" }}
          >
            <span className="inline-block rounded-full bg-teal-100 px-3 py-1 text-xs font-semibold tracking-wide text-teal-700 dark:bg-teal-900/40 dark:text-teal-300">
              TiH Hackathon · AI in Water Management
            </span>
            <h1 className="mt-5 font-display text-4xl font-bold leading-[1.1] md:text-5xl">
              {t("heroLine1")} <br />
              {t("heroLine2")} <br />
              <span className="text-teal-600 dark:text-teal-400">{t("heroLine3")}</span>
            </h1>
            <p className="mt-5 max-w-md text-[var(--text-secondary)]">{t("heroBody")}</p>
            <div className="mt-8 flex flex-wrap gap-3">
              <motion.button
                whileHover={{ scale: 1.04 }}
                whileTap={{ scale: 0.97 }}
                onClick={handleTryDemo}
                disabled={demoLoading}
                className="rounded-full bg-teal-500 px-6 py-3 text-sm font-semibold text-navy-950 shadow-lg shadow-teal-500/20 hover:bg-teal-400 disabled:opacity-60"
              >
                {demoLoading ? "Loading..." : t("tryDemo")}
              </motion.button>
              <Link
                to="/auth"
                className="rounded-full border border-[var(--border-subtle)] px-6 py-3 text-sm font-semibold hover:bg-[var(--bg-surface)]"
              >
                {t("launchDashboard")}
              </Link>
            </div>
            <p className="mt-3 text-xs text-[var(--text-muted)]">{t("tryDemoHint")}</p>
          </motion.div>
          <motion.div
            className="flex justify-center"
            initial={{ opacity: 0, scale: 0.85 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.7, ease: "easeOut", delay: 0.15 }}
          >
            <div className="relative flex h-72 w-72 items-center justify-center">
              <span className="ripple-dot absolute h-40 w-40 rounded-full bg-teal-400/30" />
              <span className="ripple-dot absolute h-40 w-40 rounded-full bg-teal-400/30 [animation-delay:0.8s]" />
              <Mascot size={180} />
            </div>
          </motion.div>
        </section>

        <section className="grid grid-cols-2 gap-4 border-y border-[var(--border-subtle)] py-8 sm:grid-cols-4">
          {STATS.map((s, i) => (
            <motion.div
              key={s.label}
              className="text-center"
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.4, delay: 0.3 + i * 0.08 }}
            >
              <p className="font-display text-2xl font-bold text-teal-600 dark:text-teal-300">{s.value}</p>
              <p className="text-xs text-[var(--text-secondary)]">{s.label}</p>
            </motion.div>
          ))}
        </section>

        <section id="how-it-works" className="grid gap-5 py-10 sm:grid-cols-2">
          {FEATURES.map(({ icon: Icon, title, body }, i) => (
            <motion.div
              key={title}
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.45, delay: 0.45 + i * 0.06 }}
              whileHover={{ y: -3 }}
              className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-6 transition-shadow hover:shadow-lg hover:shadow-teal-500/5"
            >
              <Icon className="text-teal-500" />
              <h3 className="mt-3 font-display text-base font-semibold">{title}</h3>
              <p className="mt-2 text-sm text-[var(--text-secondary)]">{body}</p>
            </motion.div>
          ))}
        </section>

        <footer className="py-10 text-center text-xs text-[var(--text-muted)]">
          Built for TiH Hackathon - E-Summit'26, IIT Bombay · Simulation data is synthetic; built on the
          EPANET Net3 benchmark network.
        </footer>
      </main>
    </div>
  );
}
