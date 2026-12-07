"""Field gateway API. Readings are stored, so a restart loses nothing."""
import json
import secrets
import time

import numpy as np
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

from .. import db
from ..deps import need, state, svc, user
from ..hydraulics import CHECK_HOURS
from .insights import Sim

router = APIRouter(prefix="/api", tags=["field nodes"])
KEEP = 2000          # readings kept per node


class Reading(BaseModel):
    node: str = Field("virtual-node-1", max_length=40)
    check: int = Field(ge=0, le=len(CHECK_HOURS) - 1)
    pressures: list[float] = Field(max_length=200)
    flows: list[float] = Field(max_length=400)


def day_rows(node: str, layout: str) -> dict[int, dict]:
    """Latest reading per check since the node last started a day."""
    start = db.one("SELECT MAX(id) id FROM readings WHERE node=? AND check_no=0 AND layout=?", (node, layout))["id"]
    rows = db.query("SELECT * FROM readings WHERE node=? AND layout=? AND id>=? ORDER BY id", (node, layout, start or 0))
    return {r["check_no"]: r for r in rows}


@router.post("/ingest")
def ingest(r: Reading, x_device_key: str = Header("")):
    """What a field gateway would call. Values follow the order of /api/node-config."""
    if not secrets.compare_digest(x_device_key.encode(), db.settings()["device_key"].encode()):
        raise HTTPException(401, "Bad device key")
    lay, model = svc().layout(db.settings()["layout"])
    if len(r.pressures) != len(lay.sensors) or len(r.flows) != len(lay.meters):
        raise HTTPException(400, f"Expected {len(lay.sensors)} pressures and {len(lay.meters)} flows")
    if not all(np.isfinite(r.pressures)) or not all(np.isfinite(r.flows)):
        raise HTTPException(400, "Readings must be finite numbers")
    seen = {} if r.check == 0 else day_rows(r.node, lay.name)
    P = svc().base_p[:, lay.p_idx][None].copy()
    Q = svc().base_q[:, lay.q_idx][None].astype(np.float32)
    for i, row in seen.items():
        P[0, i], Q[0, i] = json.loads(row["pressures"]), json.loads(row["flows"])
    P[0, r.check], Q[0, r.check] = r.pressures, r.flows
    prob, zone, _ = model(lay.features(P, Q, svc().base_p, svc().base_q)[0])
    thr = svc().metrics[lay.name]["threshold"]
    prev = seen.get(r.check - 1)
    entry = {"check": r.check, "hour": CHECK_HOURS[r.check], "probability": float(prob[r.check]),
             "flagged": bool(prob[r.check] >= thr), "zone": int(zone[r.check].argmax()),
             "zone_confidence": float(zone[r.check].max()), "at": time.time()}
    entry["confirmed"] = bool(entry["flagged"] and prev and prev["flagged"])
    with db.tx() as con:
        con.execute("INSERT INTO readings(ts,node,layout,check_no,probability,flagged,confirmed,zone,zone_confidence,pressures,flows)"
                    " VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (entry["at"], r.node, lay.name, r.check, entry["probability"], entry["flagged"], entry["confirmed"],
                     entry["zone"], entry["zone_confidence"], json.dumps(r.pressures), json.dumps(r.flows)))
        con.execute("DELETE FROM readings WHERE node=? AND id NOT IN (SELECT id FROM readings WHERE node=? ORDER BY id DESC LIMIT ?)",
                    (r.node, r.node, KEEP))
    return entry


@router.get("/node-config")
def node_config(u: dict = Depends(need("admin", "operator"))):
    lay, _ = svc().layout(db.settings()["layout"])
    return {"loggers": lay.sensors, "meters": lay.meters, "checks": CHECK_HOURS}


@router.get("/live")
def live(u: dict = Depends(user)):
    layout = db.settings()["layout"]
    out = []
    for n in db.query("SELECT node, COUNT(*) total, MAX(ts) last FROM readings GROUP BY node ORDER BY last DESC LIMIT 20"):
        log = day_rows(n["node"], layout)
        out.append({**n, "log": [{k: v for k, v in log[i].items() if k not in ("pressures", "flows")} for i in sorted(log)]})
    return out


@router.post("/live/demo")
def live_demo(s: Sim, check: int = 0, u: dict = Depends(need("admin", "operator"))):
    """Built-in virtual sensor node: produces one reading and feeds it through /api/ingest."""
    if not 0 <= check < len(CHECK_HOURS) or s.seed is None:
        raise HTTPException(400, "Need a seed and a valid check number")
    layout = db.settings()["layout"]
    key = (s.seed, s.mode, s.junction, layout)
    cache = state.get("virtual")
    if not cache or cache[0] != key:
        rng = np.random.default_rng(s.seed)
        leak = None if s.mode == "none" else (s.junction or str(rng.choice(svc().net.junctions)))
        if leak is not None and leak not in svc().net.junctions:
            raise HTTPException(400, "Unknown junction")
        area = s.area_m2 or float(rng.uniform(0.003, 0.01))
        res = svc().net.run(leak, area, s.start_hour if s.start_hour is not None else 6.0, demand_seed=s.seed)
        P, Q = (a[CHECK_HOURS] for a in svc().net.readings(res))
        lay, _ = svc().layout(layout)
        cache = state["virtual"] = (key, lay.observe(P, Q, rng), leak)
    _, (p, q), leak = cache
    entry = ingest(Reading(node="virtual-node-1", check=check, pressures=p[check].tolist(), flows=q[check].tolist()),
                   x_device_key=db.settings()["device_key"])
    return {**entry, "true_leak": leak,
            "packet": {"pressures": [round(float(v), 2) for v in p[check][:6]],
                       "flows_lps": [round(float(v) * 1000, 1) for v in q[check][:6]]}}
