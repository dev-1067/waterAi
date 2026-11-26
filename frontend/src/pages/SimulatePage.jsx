import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ReferenceDot,
} from "recharts";
import { api } from "../api/client";
import NetworkMap from "../components/NetworkMap";
import { IconPlay, IconCheckCircle, IconXCircle, IconAlert, IconValve } from "../components/Icons";

export default function SimulatePage() {
  const [topology, setTopology] = useState(null);
  const [mode, setMode] = useState("random_leak");
  const [seed, setSeed] = useState("");
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.getTopology().then(setTopology).catch(() => {});
  }, []);

  const runSim = async () => {
    setRunning(true);
    setError(null);
    try {
      const params = { mode };
      if (seed.trim() !== "") params.seed = parseInt(seed, 10);
      const r = await api.runSimulation(params);
      setResult(r);
    } catch (err) {
      setError(err.message);
    } finally {
      setRunning(false);
    }
  };

  const chartData = result?.detection_timeline.map((t) => ({
    hour: t.check_hour,
    probability: Math.round(t.leak_probability * 100),
  }));

  const detectedPoint = result?.detected_at_hour != null && chartData
    ? chartData.find((d) => d.hour === result.detected_at_hour)
    : null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-semibold">Run Simulation</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Simulates one full day on the real network, then scores it with the trained models - nothing here
            is pre-recorded.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <select
            value={mode}
            onChange={(e) => setMode(e.target.value)}
            className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-2 text-sm"
          >
            <option value="random_leak">Random leak somewhere</option>
            <option value="no_leak">No leak (healthy day)</option>
          </select>
          <input
            value={seed}
            onChange={(e) => setSeed(e.target.value)}
            placeholder="Seed (optional)"
            className="w-32 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-2 text-sm"
          />
          <button
            onClick={runSim}
            disabled={running}
            className="flex items-center gap-2 rounded-full bg-teal-500 px-5 py-2.5 text-sm font-semibold text-navy-950 hover:bg-teal-400 disabled:opacity-60"
          >
            <IconPlay /> {running ? "Simulating..." : "Run"}
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-coral-500/30 bg-coral-500/10 p-4 text-sm text-coral-600 dark:text-coral-400">
          {error}
        </div>
      )}

      {result && (
        <motion.div
          key={result.detected_at_hour + "-" + result.ground_truth.leak_junction}
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }}
          className="grid gap-4 lg:grid-cols-2">
          <div className="h-[420px] rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4">
            <NetworkMap
              topology={topology}
              highlightZone={result.zone_prediction?.zone ?? null}
              highlightPipes={result.isolation_pipes}
              leakJunction={result.ground_truth.leak_junction}
            />
          </div>

          <div className="space-y-4">
            <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
              <h3 className="font-display text-sm font-semibold">Leak probability through the day</h3>
              <div className="mt-2 h-40">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" />
                    <XAxis dataKey="hour" tick={{ fontSize: 11 }} unit="h" />
                    <YAxis tick={{ fontSize: 11 }} unit="%" domain={[0, 100]} />
                    <Tooltip />
                    <Line type="monotone" dataKey="probability" stroke="#14b39c" strokeWidth={2} dot={{ r: 3 }} />
                    {detectedPoint && (
                      <ReferenceDot x={detectedPoint.hour} y={detectedPoint.probability} r={6} fill="#ff5c45" stroke="none" />
                    )}
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
              <div className="flex items-center gap-2">
                {result.detected_at_hour != null ? (
                  <IconAlert className="text-amber-500" />
                ) : (
                  <IconCheckCircle className="text-teal-500" />
                )}
                <h3 className="font-display text-sm font-semibold">
                  {result.detected_at_hour != null
                    ? `Confirmed leak alarm at hour ${result.detected_at_hour}`
                    : "No confirmed leak"}
                </h3>
              </div>

              <div className="mt-3 grid grid-cols-2 gap-3 text-sm">
                <div>
                  <p className="text-[var(--text-muted)]">Ground truth</p>
                  <p className="font-medium">
                    {result.ground_truth.has_leak
                      ? `Leak at junction ${result.ground_truth.leak_junction} (zone ${result.ground_truth.leak_zone})`
                      : "No leak this run"}
                  </p>
                </div>
                {result.zone_prediction && (
                  <div>
                    <p className="text-[var(--text-muted)]">Predicted zone</p>
                    <p className="font-medium">
                      Zone {result.zone_prediction.zone} ({(result.zone_prediction.confidence * 100).toFixed(0)}% confident)
                    </p>
                  </div>
                )}
              </div>

              {result.junction_predictions && (
                <div className="mt-3">
                  <p className="text-xs text-[var(--text-muted)]">Top junction guesses (honestly low-confidence)</p>
                  <div className="mt-1 flex flex-wrap gap-2">
                    {result.junction_predictions.map((j) => (
                      <span
                        key={j.junction}
                        className={`rounded-full px-2.5 py-1 text-xs ${
                          j.junction === result.ground_truth.leak_junction
                            ? "bg-teal-500/20 text-teal-700 dark:text-teal-300"
                            : "bg-[var(--bg-app)] text-[var(--text-secondary)]"
                        }`}
                      >
                        {j.junction} · {(j.confidence * 100).toFixed(0)}%
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {result.isolation_pipes?.length > 0 && (
                <div className="mt-4 flex items-start gap-2 rounded-xl bg-amber-500/10 p-3 text-sm">
                  <IconValve className="mt-0.5 shrink-0 text-amber-600 dark:text-amber-400" />
                  <div>
                    <p className="font-medium text-amber-700 dark:text-amber-300">Auto-isolation plan</p>
                    <p className="text-[var(--text-secondary)]">
                      Close pipes: {result.isolation_pipes.join(", ")}
                    </p>
                  </div>
                </div>
              )}

              <div className="mt-4 grid grid-cols-2 gap-3 rounded-xl bg-[var(--bg-app)] p-3 text-sm">
                <div>
                  <p className="text-[var(--text-muted)]">Water lost, no action</p>
                  <p className="font-display text-lg font-semibold">
                    {Math.round(result.impact.volume_lost_no_action_litres).toLocaleString()} L
                  </p>
                </div>
                <div>
                  <p className="text-[var(--text-muted)]">Saved by auto-isolation</p>
                  <p className="font-display text-lg font-semibold text-teal-600 dark:text-teal-300">
                    {Math.round(result.impact.litres_saved).toLocaleString()} L
                  </p>
                </div>
              </div>
            </div>
          </div>
        </motion.div>
      )}
    </div>
  );
}
