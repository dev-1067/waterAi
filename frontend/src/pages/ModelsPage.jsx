import { useEffect, useState } from "react";
import { api } from "../api/client";

function Card({ title, children }) {
  return (
    <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
      <h3 className="font-display text-sm font-semibold">{title}</h3>
      {children}
    </div>
  );
}

function Metric({ label, value }) {
  return (
    <div>
      <p className="text-xs text-[var(--text-muted)]">{label}</p>
      <p className="font-display text-lg font-semibold">{value}</p>
    </div>
  );
}

const SEVERITY_LABELS = {
  "tiny (near noise floor)": "Tiny (near noise floor)",
  small: "Small",
  medium: "Medium",
  large: "Large (major burst)",
};

export default function ModelsPage() {
  const [metrics, setMetrics] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.getMetrics().then(setMetrics).catch((e) => setError(e.message));
  }, []);

  if (error) return <p className="text-sm text-coral-500">{error}</p>;
  if (!metrics) return <p className="text-sm">Loading metrics...</p>;

  const det = metrics.models?.leak_detector?.test;
  const zone = metrics.models?.zone_localizer?.test;
  const junc = metrics.models?.junction_localizer?.test;
  const severity = metrics.detectability_by_severity;
  const gen = metrics.models?.generalization;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-semibold">Model Metrics</h1>
        <p className="text-sm text-[var(--text-secondary)]">
          Real numbers from a held-out test set (16,500 rows, never seen during training) - not rounded up.
        </p>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Leak detector - single check">
          <div className="mt-3 grid grid-cols-2 gap-3">
            <Metric label="Accuracy" value={`${(det.single_check.accuracy * 100).toFixed(1)}%`} />
            <Metric label="Precision" value={`${(det.single_check.precision * 100).toFixed(1)}%`} />
            <Metric label="Recall" value={`${(det.single_check.recall * 100).toFixed(1)}%`} />
            <Metric label="F1" value={det.single_check.f1.toFixed(2)} />
          </div>
        </Card>

        <Card title="Leak detector - confirmed alarm rule (what the dashboard uses)">
          <p className="mt-1 text-xs text-[var(--text-secondary)]">
            Requires two consecutive abnormal readings before raising an alarm - trades a ~2hr detection delay
            for far fewer false callouts.
          </p>
          <div className="mt-3 grid grid-cols-2 gap-3">
            <Metric label="Accuracy" value={`${(det.confirmed_two_check_rule.accuracy * 100).toFixed(1)}%`} />
            <Metric label="Precision" value={`${(det.confirmed_two_check_rule.precision * 100).toFixed(1)}%`} />
            <Metric label="Recall" value={`${(det.confirmed_two_check_rule.recall * 100).toFixed(1)}%`} />
            <Metric label="F1" value={det.confirmed_two_check_rule.f1.toFixed(2)} />
          </div>
        </Card>
      </div>

      <Card title="Detection recall by leak severity (test set)">
        <p className="mt-1 text-xs text-[var(--text-secondary)]">
          Leaks near the sensor noise floor are genuinely hard to catch with pressure sensors alone - this is a
          physical limit, not a model bug. Medium/large leaks (the ones that matter operationally) are caught
          reliably.
        </p>
        <div className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-4">
          {severity &&
            Object.entries(severity).map(([key, v]) => (
              <div key={key}>
                <p className="text-xs text-[var(--text-muted)]">{SEVERITY_LABELS[key] || key}</p>
                <p className="font-display text-xl font-semibold">{(v.recall * 100).toFixed(0)}%</p>
                <p className="text-xs text-[var(--text-muted)]">{v.n_rows} rows</p>
              </div>
            ))}
        </div>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Zone localizer (10 zones)">
          <div className="mt-3 grid grid-cols-2 gap-3">
            <Metric label="Accuracy" value={zone ? `${(zone.accuracy * 100).toFixed(1)}%` : "-"} />
            <Metric label="Macro F1" value={zone ? zone.f1_macro.toFixed(2) : "-"} />
          </div>
        </Card>

        <Card title="Exact-junction localizer (92 classes) - the hard, honest number">
          <p className="mt-1 text-xs text-[var(--text-secondary)]">
            With only 10 pressure sensors covering a 92-junction network, pinpointing the exact junction is a
            much harder problem than zone-level localization. We report it plainly rather than hide it.
          </p>
          <div className="mt-3 grid grid-cols-2 gap-3">
            <Metric label="Top-1 accuracy" value={junc ? `${(junc.exact_junction_top1_accuracy * 100).toFixed(1)}%` : "-"} />
            <Metric label="Top-5 accuracy" value={junc ? `${(junc.exact_junction_top5_accuracy * 100).toFixed(1)}%` : "-"} />
          </div>
        </Card>
      </div>

      {gen && (
        <Card title="Held-out generalization tests">
          <div className="mt-3 grid gap-4 sm:grid-cols-3">
            {Object.entries(gen).map(([name, v]) => (
              <div key={name}>
                <p className="text-xs font-medium capitalize">{name.replaceAll("_", " ")}</p>
                <p className="mt-1 text-sm text-[var(--text-secondary)]">
                  Detection: <span className="font-semibold text-[var(--text-primary)]">{(v.detection_accuracy * 100).toFixed(1)}%</span>
                </p>
                {v.zone_accuracy != null && (
                  <p className="text-sm text-[var(--text-secondary)]">
                    Zone: <span className="font-semibold text-[var(--text-primary)]">{(v.zone_accuracy * 100).toFixed(1)}%</span>
                  </p>
                )}
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}
