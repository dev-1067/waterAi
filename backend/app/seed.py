"""First-run sample history so the dashboard is not empty.

The incidents are real model outputs on simulated days, but their dates, crew actions and
resident reports are invented. Every one is flagged sample=1 and labelled in the app.
"""
from __future__ import annotations

import secrets
import time

import numpy as np

from . import db, incidents

STAGES = ["repaired"] * 12 + ["dismissed", "repaired", "repaired", "isolated", "approved", "detected", "detected"]
STEPS = {"repaired": ["approve", "isolate", "repair"], "isolated": ["approve", "isolate"], "approved": ["approve"],
         "dismissed": ["dismiss"], "detected": []}


def seed_demo(svc) -> None:
    if db.one("SELECT 1 FROM incidents LIMIT 1") or db.one("SELECT 1 FROM settings WHERE key='seeded'"):
        return
    rng = np.random.default_rng(42)
    crews = [c["name"] for c in db.query("SELECT name FROM crews ORDER BY id")]
    now, made, seed = time.time(), 0, 100
    while made < len(STAGES) and seed < 220:
        seed += 1
        result = svc.run(db.settings()["layout"], "random", None, None, seed)
        if not result["alarm"]:
            continue
        status = STAGES[made]
        age_days = (len(STAGES) - made - 1) * 2.4
        created = now - age_days * 86400 - float(rng.uniform(1, 4)) * 3600
        iid = incidents.save(result, created, sample=True)
        if status != "detected":
            incidents.act(iid, "assign", None, crews[made % len(crews)], "Sample operator")
        for action in STEPS[status]:
            incidents.act(iid, action, "zone" if action == "approve" else None, "", "Sample operator")
        stamp = created
        for e in db.query("SELECT id,action FROM events WHERE incident_id=? ORDER BY id", (iid,)):
            gap = {"approved isolation": (6, 45), "confirmed valves closed": (20, 90), "marked repaired": (180, 900)}
            stamp += float(rng.uniform(*gap.get(e["action"], (0, 3)))) * 60
            db.execute("UPDATE events SET ts=? WHERE id=?", (min(stamp, now), e["id"]))
        made += 1
    # A few resident reports: some match open alarms, some have no sensor alarm to explain them.
    zones = svc.net.zones["zone_junctions"]
    open_zones = [r["zone"] for r in db.query("SELECT zone FROM incidents WHERE status IN ('detected','approved','isolated')")]
    quiet = [z for z in range(10) if z not in open_zones]
    picks = [(z, "leak") for z in open_zones[:2]] + [(quiet[0], "low_pressure"), (quiet[-1], "dirty_water")]
    notes = {"leak": "Water coming up near the road", "low_pressure": "Very low pressure since morning",
             "dirty_water": "Brown water from the tap"}
    for k, (z, kind) in enumerate(picks):
        junction = str(rng.choice(zones[z]))
        match = db.one("SELECT id FROM incidents WHERE zone=? AND status IN ('detected','approved','isolated')", (z,))
        match = None if kind == "dirty_water" else match
        db.execute("INSERT INTO reports(ref,created,kind,junction,zone,note,status,incident_id,sample) VALUES(?,?,?,?,?,?,?,?,1)",
                   ("JR-" + secrets.token_hex(3).upper(), now - (k + 1) * 2700, kind, junction, z, notes[kind],
                    "linked" if match else "new", match["id"] if match else None))
    db.save_settings({"seeded": True})
