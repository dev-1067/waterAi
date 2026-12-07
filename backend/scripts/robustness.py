"""Harsher test: neighbourhood demand swings 2x and 3x larger than in training."""
import json
import multiprocessing as mp
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from app.features import Layout  # noqa: E402
from app.hydraulics import CHECK_HOURS, LEAK_AREA_RANGE, Net  # noqa: E402
from app.nn import Net as Model  # noqa: E402

_net = None


def _init():
    global _net
    _net = Net()


def _one(job):
    i, wild = job
    rng = np.random.default_rng(900_000 + i)
    leak = int(rng.integers(len(_net.junctions))) if rng.random() < 0.55 else -1
    area = float(rng.uniform(*LEAK_AREA_RANGE)) if leak >= 0 else 0.0
    start = float(rng.uniform(0, 18)) if leak >= 0 else -1.0
    try:
        p, q = _net.readings(_net.run(_net.junctions[leak] if leak >= 0 else None, area, max(start, 0),
                                      demand_seed=700_000 + i, wildness=wild))
    except Exception:
        return None
    return leak, start, p[CHECK_HOURS], q[CHECK_HOURS]


if __name__ == "__main__":
    net = Net()
    base_p, base_q = (a[CHECK_HOURS] for a in net.readings(net.run()))
    path = ROOT / "models" / "metrics.json"
    report = json.loads(path.read_text())
    with mp.Pool(10, initializer=_init) as pool:
        for wild in (2.0, 3.0):
            days = [r for r in pool.map(_one, [(i, wild) for i in range(1500)], chunksize=10) if r]
            leak = np.array([d[0] for d in days])
            start = np.array([d[1] for d in days])
            P, Q = np.stack([d[2] for d in days]), np.stack([d[3] for d in days])
            active = (leak[:, None] >= 0) & (start[:, None] <= np.array(CHECK_HOURS)[None])
            zone = net.zone_of[np.maximum(leak, 0)][:, None] * np.ones((1, len(CHECK_HOURS)), int)
            for name, m in report.items():
                lay = Layout(net, name)
                p, q = lay.observe(P, Q, np.random.default_rng(3))
                x = lay.features(p, q, base_p, base_q)
                prob, zp, _ = Model(ROOT / "models" / f"{name.replace('+', '_')}.npz")(x)
                prob, zp = prob.reshape(-1), zp.reshape(-1, zp.shape[-1])
                a = active.reshape(-1)
                res = {"detect": float(((prob >= m["threshold"]) == a).mean()),
                       "zone_top1": float((zp.argmax(1)[a] == zone.reshape(-1)[a]).mean())}
                m["stress"][f"demand_x{int(wild)}"] = res
                print(wild, name, {k: round(v, 3) for k, v in res.items()})
    path.write_text(json.dumps(report, indent=1))
