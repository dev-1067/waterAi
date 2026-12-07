"""Simulate labelled days on Net3. Stores every junction pressure and pipe flow so
different sensor layouts can be compared later without re-simulating.

    python scripts/generate.py --days 30000 --workers 10
"""
import argparse
import multiprocessing as mp
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.hydraulics import CHECK_HOURS, LEAK_AREA_RANGE, Net  # noqa: E402

_net = None


def _init():
    global _net
    _net = Net()


def _one(i):
    rng = np.random.default_rng(1000 + i)
    leak = int(rng.integers(len(_net.junctions))) if rng.random() < 0.55 else -1
    area = float(rng.uniform(*LEAK_AREA_RANGE)) if leak >= 0 else 0.0
    start = float(rng.uniform(0, 18)) if leak >= 0 else -1.0
    try:
        res = _net.run(_net.junctions[leak] if leak >= 0 else None, area, max(start, 0), demand_seed=50_000 + i)
        p, q = _net.readings(res)
    except Exception:  # solver did not converge: drop the day
        return None
    return i, leak, area, start, p[CHECK_HOURS], q[CHECK_HOURS]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=30000)
    ap.add_argument("--workers", type=int, default=10)
    a = ap.parse_args()
    out = ROOT / "data"
    out.mkdir(exist_ok=True)
    base_p, base_q = Net().readings(Net().run())
    t0, rows = time.time(), []
    with mp.Pool(a.workers, initializer=_init) as pool:
        for n, r in enumerate(pool.imap_unordered(_one, range(a.days), chunksize=20), 1):
            if r is not None:
                rows.append(r)
            if n % 2000 == 0:
                print(f"{n}/{a.days} days, {time.time() - t0:.0f}s", flush=True)
    rows.sort(key=lambda r: r[0])
    np.savez_compressed(
        out / "days.npz",
        day=np.array([r[0] for r in rows]), leak=np.array([r[1] for r in rows]),
        area=np.array([r[2] for r in rows], np.float32), start=np.array([r[3] for r in rows], np.float32),
        P=np.stack([r[4] for r in rows]), Q=np.stack([r[5] for r in rows]),
        base_p=base_p[CHECK_HOURS], base_q=base_q[CHECK_HOURS],
    )
    print(f"saved {len(rows)} days ({a.days - len(rows)} failed) in {time.time() - t0:.0f}s")
