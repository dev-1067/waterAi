"""Network, simulation, dashboard and analytics."""
import secrets
import statistics
import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .. import db, incidents
from ..deps import svc, user

router = APIRouter(prefix="/api", tags=["network and insights"])


@router.get("/topology")
def topology(u: dict = Depends(user)):
    return svc().topology(db.settings()["layout"])


@router.get("/criticality")
def criticality(u: dict = Depends(user)):
    return svc().criticality()


@router.get("/metrics")
def metrics(u: dict = Depends(user)):
    return {"active": db.settings()["layout"], "layouts": svc().metrics, "baselines": svc().baselines}


class Sim(BaseModel):
    mode: str = Field("random", pattern="^(random|none|junction)$")
    junction: str | None = None
    area_m2: float | None = Field(None, ge=0.0002, le=0.012)
    start_hour: float | None = Field(None, ge=0, le=18)
    seed: int | None = Field(None, ge=0, le=10**9)
    noise: float = Field(1.0, ge=0, le=4)
    dead_logger: str | None = None
    save: bool = True


@router.post("/simulate")
def simulate(s: Sim, u: dict = Depends(user)):
    cfg = db.settings()
    if s.mode == "junction" and not s.junction:
        raise HTTPException(400, "Pick a junction on the map")
    leak = {"random": "random", "none": None, "junction": s.junction}[s.mode]
    seed = s.seed if s.seed is not None else secrets.randbelow(10**8)
    try:
        result = svc().run(cfg["layout"], leak, s.area_m2, s.start_hour, seed, s.noise, s.dead_logger,
                           cfg["approval_delay_h"])
    except ValueError as e:
        raise HTTPException(400, str(e))
    result["incident_id"] = None
    if result["alarm"] and s.save and u["role"] != "viewer":
        result["incident_id"] = incidents.save(result)
    return result


def day_start(back: int) -> float:
    t = time.localtime()
    return time.mktime((t.tm_year, t.tm_mon, t.tm_mday, 0, 0, 0, 0, 0, -1)) - back * 86400


@router.get("/dashboard")
def dashboard(u: dict = Depends(user)):
    cfg = db.settings()
    rows = db.query("SELECT id,created,status,zone,confidence,saved_litres,affected,assignee,flow_lps,priority,sample FROM incidents")
    real = [r for r in rows if r["status"] != "dismissed"]
    days = []
    for back in range(13, -1, -1):
        lo = day_start(back)
        day = [r for r in real if lo <= r["created"] < lo + 86400]
        days.append({"date": time.strftime("%d %b", time.localtime(lo)), "incidents": len(day),
                     "saved_kl": sum(r["saved_litres"] for r in day) / 1000,
                     "reports": db.one("SELECT COUNT(*) n FROM reports WHERE created>=? AND created<?", (lo, lo + 86400))["n"]})
    saved_kl = sum(r["saved_litres"] for r in real) / 1000
    open_rows = sorted((r for r in rows if r["status"] in incidents.OPEN),
                       key=lambda r: (r["status"] != "detected", r["priority"], -r["created"]))
    return {"open": len(open_rows), "waiting": sum(r["status"] == "detected" for r in rows),
            "total": len(rows), "repaired": sum(r["status"] == "repaired" for r in rows),
            "saved_kl": saved_kl, "saved_rupees": saved_kl * cfg["water_cost_per_kl"],
            "person_days": saved_kl * 1000 / max(cfg["litres_per_person"], 1),
            "leaking_lps": sum(r["flow_lps"] for r in open_rows if r["status"] != "isolated"),
            "sample_count": sum(r["sample"] for r in rows),
            "by_zone": [{"zone": z, "total": sum(r["zone"] == z for r in real),
                         "open": sum(r["zone"] == z for r in open_rows),
                         "reports": db.one("SELECT COUNT(*) n FROM reports WHERE zone=? AND status<>'closed'", (z,))["n"]}
                        for z in range(10)],
            "days": days, "queue": open_rows,
            "reports": db.query("SELECT * FROM reports WHERE status<>'closed' ORDER BY id DESC LIMIT 6"),
            "crews": incidents.crews(svc().zone_centres),
            "events": db.query("SELECT * FROM events ORDER BY id DESC LIMIT 14")}


@router.get("/analytics")
def analytics(u: dict = Depends(user)):
    cfg = db.settings()
    rows = db.query("SELECT id,created,status,zone,saved_litres,priority,flow_lps FROM incidents")
    real = [r for r in rows if r["status"] != "dismissed"]
    first: dict[tuple[int, str], float] = {}
    for e in db.query("SELECT incident_id,action,ts FROM events WHERE incident_id IS NOT NULL ORDER BY id"):
        first.setdefault((e["incident_id"], e["action"]), e["ts"])
    steps = []
    for label, before, after in (("Alarm to approval", "raised alarm", "approved isolation"),
                                 ("Approval to valves closed", "approved isolation", "confirmed valves closed"),
                                 ("Valves closed to repair", "confirmed valves closed", "marked repaired")):
        gaps = [(first[i, after] - first[i, before]) / 60 for (i, a) in first
                if a == before and (i, after) in first and first[i, after] >= first[i, before]]
        steps.append({"step": label, "median_minutes": statistics.median(gaps) if gaps else None, "count": len(gaps)})
    weeks = []
    for back in range(7, -1, -1):
        lo, hi = day_start(back * 7 + 6), day_start(back * 7) + 86400
        week = [r for r in real if lo <= r["created"] < hi]
        weeks.append({"label": time.strftime("%d %b", time.localtime(lo)), "incidents": len(week),
                      "saved_kl": sum(r["saved_litres"] for r in week) / 1000})
    saved_l = sum(r["saved_litres"] for r in real)
    kinds = db.query("SELECT kind, COUNT(*) n, SUM(incident_id IS NOT NULL) matched FROM reports GROUP BY kind")
    return {"incidents": len(rows), "false_alarms": len(rows) - len(real), "saved_litres": saved_l,
            "saved_rupees": saved_l / 1000 * cfg["water_cost_per_kl"],
            "person_days": saved_l / max(cfg["litres_per_person"], 1), "litres_per_person": cfg["litres_per_person"],
            "water_cost_per_kl": cfg["water_cost_per_kl"], "response": steps, "weeks": weeks,
            "by_priority": [{"priority": p, "n": sum(r["priority"] == p for r in real)} for p in ("P1", "P2", "P3")],
            "by_zone": [{"zone": z, "n": sum(r["zone"] == z for r in real),
                         "saved_kl": sum(r["saved_litres"] for r in real if r["zone"] == z) / 1000} for z in range(10)],
            "report_kinds": kinds}


@router.get("/events")
def events(u: dict = Depends(user)):
    return db.query("SELECT * FROM events ORDER BY id DESC LIMIT 300")
