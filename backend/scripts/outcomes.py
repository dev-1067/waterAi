"""End-to-end outcomes of the whole loop on fresh simulated leak days: detect, locate, isolate, save water.

    python scripts/outcomes.py        -> models/outcomes.json
"""
import json
import multiprocessing as mp
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.service import Service  # noqa: E402

LEAKS, QUIET = 600, 200
DELAYS = (0, 2, 4)  # hours between the alarm and the valves actually being closed
_s = None


def _init():
    global _s
    _s = Service()


def _one(i):
    leak = "random" if i < LEAKS else None
    seed = 500_000 + i
    try:
        r = _s.run("P20+DMA", leak, None, None, seed)
    except Exception:
        return None
    alarm = r["alarm"]
    row = {"leak": leak is not None, "alarm": alarm is not None, "false": bool(alarm and alarm["false_alarm"])}
    if leak is None or alarm is None or alarm["false_alarm"]:
        return row
    truth = r["truth"]
    zone_plan = alarm["plans"][0]
    row.update(hours=alarm["hour"] - truth["start_hour"], zone_ok=alarm["zone"] == truth["zone"],
               cut=zone_plan["demand_cut_share"], saved={}, total=r["no_action_litres"])
    # the same zone plan, with the valves closed later, as a real crew would
    flows = _s.net.run(truth["leak"], truth["area_m2"], truth["start_hour"], demand_seed=seed).node["leak_demand"][truth["leak"]]
    total_m3 = r["no_action_litres"] / 1000
    for delay in DELAYS:
        close = min(24, alarm["hour"] + delay)
        plan = _s.plan("zone", _s.zone_valves(alarm["zone"]), truth["leak"], truth["area_m2"], truth["start_hour"], seed, close, total_m3)
        remaining = float(sum(flows.get(h * 3600, 0.0) for h in range(close, 24)) * 3600 * 1000)
        row["saved"][str(delay)] = (plan["saved_litres"], remaining)
    return row


if __name__ == "__main__":
    with mp.Pool(8, initializer=_init) as pool:
        rows = [r for r in pool.map(_one, range(LEAKS + QUIET), chunksize=4) if r]
    leaks = [r for r in rows if r["leak"]]
    quiet = [r for r in rows if not r["leak"]]
    caught = [r for r in leaks if r["alarm"] and not r["false"]]
    out = {
        "leak_days": len(leaks), "quiet_days": len(quiet),
        "detected": len(caught) / len(leaks),
        "detected_and_right_zone": sum(r["zone_ok"] for r in caught) / len(leaks),
        "median_hours_to_alarm": float(np.median([r["hours"] for r in caught])),
        "within_4_hours": float(np.mean([r["hours"] <= 4 for r in caught])),
        "quiet_days_with_alarm": sum(r["alarm"] for r in quiet) / len(quiet),
        "median_demand_cut": float(np.median([r["cut"] for r in caught])),
        "water_saved_litres_median": {},
        # of everything the leak would pour out that day, including what escapes before the alarm
        "share_of_days_leak_water_saved": {},
    }
    for d in DELAYS:
        pairs = [r["saved"][str(d)] for r in caught]
        out["water_saved_litres_median"][str(d)] = float(np.median([s for s, _ in pairs]))
        out["share_of_days_leak_water_saved"][str(d)] = sum(s for s, _ in pairs) / sum(r["total"] for r in caught)
    (ROOT / "models" / "outcomes.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
