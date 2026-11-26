import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { api } from "../api/client";
import { useLanguage } from "../context/LanguageContext";
import { IconGauge, IconMap, IconShieldCheck, IconAlert, IconPlay } from "../components/Icons";

function Stat({ label, value, icon: Icon, accent = "teal", delay = 0 }) {
  const accents = {
    teal: "text-teal-600 dark:text-teal-300 bg-teal-500/10",
    amber: "text-amber-600 dark:text-amber-400 bg-amber-500/10",
    coral: "text-coral-600 dark:text-coral-400 bg-coral-500/10",
  };
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, delay }}
      whileHover={{ y: -3 }}
      className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5 transition-shadow hover:shadow-lg hover:shadow-teal-500/10"
    >
      <div className={`mb-3 inline-flex h-9 w-9 items-center justify-center rounded-xl ${accents[accent]}`}>
        <Icon />
      </div>
      <p className="font-display text-2xl font-semibold">{value}</p>
      <p className="text-xs text-[var(--text-secondary)]">{label}</p>
    </motion.div>
  );
}

export default function OverviewPage() {
  const { t } = useLanguage();
  const [topology, setTopology] = useState(null);
  const [metrics, setMetrics] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    (async () => {
      try {
        const [topo, m] = await Promise.all([api.getTopology(), api.getMetrics()]);
        setTopology(topo);
        setMetrics(m);
      } catch (err) {
        setError(err.message);
      }
    })();
  }, []);

  if (error) {
    return (
      <div className="rounded-xl border border-coral-500/30 bg-coral-500/10 p-4 text-sm text-coral-600 dark:text-coral-400">
        {error}
      </div>
    );
  }

  const det = metrics?.models?.leak_detector?.test?.confirmed_two_check_rule;
  const zone = metrics?.models?.zone_localizer?.test;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-semibold">{t("networkOverviewTitle")}</h1>
        <p className="text-sm text-[var(--text-secondary)]">{t("networkOverviewSubtitle")}</p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Junctions monitored" value={topology ? topology.nodes.length : "..."} icon={IconMap} delay={0} />
        <Stat label="Pressure sensors" value={topology ? topology.sensors.length : "..."} icon={IconGauge} delay={0.06} />
        <Stat label="Isolation zones" value={topology ? topology.num_zones : "..."} icon={IconShieldCheck} delay={0.12} />
        <Stat
          label="Confirmed-alarm precision"
          value={det ? `${(det.precision * 100).toFixed(0)}%` : "..."}
          icon={IconAlert}
          accent="amber"
          delay={0.18}
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-6">
          <h3 className="font-display text-base font-semibold">Detection model, honestly</h3>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Trained on 10,000 simulated days of the network, with and without leaks. We use a "confirmed alarm"
            rule - two consecutive abnormal readings before acting - to avoid false callouts.
          </p>
          {det && (
            <div className="mt-4 grid grid-cols-2 gap-3 text-sm">
              <div>
                <p className="text-[var(--text-muted)]">Precision</p>
                <p className="font-display text-lg font-semibold">{(det.precision * 100).toFixed(1)}%</p>
              </div>
              <div>
                <p className="text-[var(--text-muted)]">Recall</p>
                <p className="font-display text-lg font-semibold">{(det.recall * 100).toFixed(1)}%</p>
              </div>
              <div>
                <p className="text-[var(--text-muted)]">Zone localization</p>
                <p className="font-display text-lg font-semibold">{zone ? `${(zone.accuracy * 100).toFixed(1)}%` : "-"}</p>
              </div>
              <div>
                <p className="text-[var(--text-muted)]">Test set size</p>
                <p className="font-display text-lg font-semibold">16,500 rows</p>
              </div>
            </div>
          )}
          <Link to="/app/models" className="mt-4 inline-block text-sm font-medium text-teal-600 dark:text-teal-300 hover:underline">
            See full metrics, including the honest hard cases →
          </Link>
        </div>

        <div className="rounded-2xl border border-[var(--border-subtle)] bg-gradient-to-br from-teal-500/10 to-navy-900/5 p-6">
          <h3 className="font-display text-base font-semibold">Try it live</h3>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Simulate a random day on the network - with or without a leak - and watch JalRakshak detect, localize,
            and propose valve isolation in real time.
          </p>
          <Link
            to="/app/simulate"
            className="mt-4 inline-flex items-center gap-2 rounded-full bg-teal-500 px-5 py-2.5 text-sm font-semibold text-navy-950 hover:bg-teal-400"
          >
            <IconPlay /> Run a simulation
          </Link>
        </div>
      </div>
    </div>
  );
}
