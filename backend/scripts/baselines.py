"""Do we need a neural network? Score simpler methods on the same inputs, split and test days.

    python scripts/baselines.py        (writes models/baselines.json)
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import NearestCentroid
from sklearn.ensemble import RandomForestClassifier

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.features import Layout  # noqa: E402
from app.hydraulics import CHECK_HOURS, Net  # noqa: E402
from app.nn import Net as NumpyNet  # noqa: E402

d = dict(np.load(ROOT / "data" / "days.npz"))
net = Net()
lay = Layout(net, "P20+DMA")
p, q = lay.observe(d["P"], d["Q"], np.random.default_rng(7))
X = lay.features(p, q, d["base_p"], d["base_q"])
n, c, f = X.shape
X = X.reshape(n * c, f)
active = (d["leak"][:, None] >= 0) & (d["start"][:, None] <= np.array(CHECK_HOURS)[None])
y = active.reshape(-1)
zone = np.where(active, net.zone_of[np.maximum(d["leak"], 0)][:, None], -1).reshape(-1)

# identical day split to train.py
order = np.random.default_rng(0).permutation(n)
rows = {k: (np.sort(v)[:, None] * c + np.arange(c)).reshape(-1) for k, v in
        {"train": order[: int(.70 * n)], "val": order[int(.70 * n): int(.85 * n)], "test": order[int(.85 * n):]}.items()}
tr, va, te = rows["train"], rows["val"], rows["test"]
mean, std = X[tr].mean(0), X[tr].std(0) + 1e-6
Z = (X - mean) / std
sub = np.random.default_rng(1).choice(tr, 60000, replace=False)
zsub = sub[y[sub]]
out = {}


def report(name, detect, zones):
    out[name] = {"detect": float(detect), "zone_top1": None if zones is None else float(zones)}
    print(f"{name:34s} detect {detect:.4f}  zone {'-' if zones is None else format(zones, '.4f')}", flush=True)


# 1. Alarm when any single input strays too far (the classic threshold alarm). Limit tuned on validation.
peak = np.abs(Z).max(1)
limit = max(np.quantile(peak[va], np.linspace(.05, .95, 181)), key=lambda t: ((peak[va] > t) == y[va]).mean())
report("Threshold alarm", ((peak[te] > limit) == y[te]).mean(), None)

# 2. Logistic regression
det = LogisticRegression(max_iter=300).fit(Z[sub], y[sub])
zon = LogisticRegression(max_iter=300).fit(Z[zsub], zone[zsub])
report("Logistic regression", (det.predict(Z[te]) == y[te]).mean(), (zon.predict(Z[te][y[te]]) == zone[te][y[te]]).mean())

# 3. Random forest
det = RandomForestClassifier(120, min_samples_leaf=2, n_jobs=-1, random_state=0).fit(Z[sub], y[sub])
zon = RandomForestClassifier(120, min_samples_leaf=2, n_jobs=-1, random_state=0).fit(Z[zsub], zone[zsub])
report("Random forest", (det.predict(Z[te]) == y[te]).mean(), (zon.predict(Z[te][y[te]]) == zone[te][y[te]]).mean())

# 4. Our network, same test rows
model = NumpyNet(ROOT / "models" / "P20_DMA.npz")
prob, zp, _ = model(X[te])
thr = json.loads((ROOT / "models" / "metrics.json").read_text())["P20+DMA"]["threshold"]
report("JalRakshak multi-task network", ((prob >= thr) == y[te]).mean(), (zp[y[te]].argmax(1) == zone[te][y[te]]).mean())

one = X[te][:1]
t0 = time.perf_counter()
for _ in range(200):
    model(one)
out["inference_ms"] = (time.perf_counter() - t0) / 200 * 1000
out["note"] = "Baselines fitted on 60,000 training rows; all scored on the same held-out test days."
print(f"inference {out['inference_ms']:.2f} ms per check")
(ROOT / "models" / "baselines.json").write_text(json.dumps(out, indent=1))
