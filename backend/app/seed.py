"""First-run sample incidents (simulated, run through the real model) so the dashboard has history."""
from __future__ import annotations

import time

from . import db


def seed_demo(svc) -> None:
    if db.query("SELECT 1 FROM incidents LIMIT 1") or db.query("SELECT 1 FROM settings WHERE key='seeded'"):
        return
    from .main import save_incident

    stages = ["repaired", "repaired", "repaired", "isolated", "repaired", "dismissed", "repaired", "approved", "detected", "detected"]
    made, seed = 0, 100
    while made < len(stages) and seed < 160:
        seed += 1
        result = svc.run(db.settings()["layout"], "random", None, None, seed)
        if not result["alarm"]:
            continue
        created = time.time() - (len(stages) - made - 1) * 86400 * 1.35 - 3600
        iid = save_incident(result, "seed", created)
        status = stages[made]
        db.execute("UPDATE incidents SET status=?, assignee=? WHERE id=?",
                   (status, "" if status == "detected" else ["Crew A", "Crew B", "Crew C"][made % 3], iid))
        db.execute("UPDATE events SET ts=? WHERE incident_id=?", (created, iid))
        made += 1
    db.save_settings({"seeded": True})
