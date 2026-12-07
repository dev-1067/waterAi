"""No sign-in needed: landing figures, supply status for residents and leak reports."""
import json
import secrets
import time

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .. import db
from ..deps import need, rate_limit, svc, user

router = APIRouter(prefix="/api", tags=["residents"])
STATE = {"detected": "checking", "approved": "shutoff planned", "isolated": "supply off"}
RANK = {"normal": 0, "checking": 1, "shutoff planned": 2, "supply off": 3}


@router.get("/public")
def public_stats():
    s = svc()
    active = db.settings()["layout"]
    m = s.metrics.get(active) or next(iter(s.metrics.values()))
    t = m["test"]
    names = s.net.wn.node_name_list
    zone = s.net.zones["junction_to_zone"]
    return {"layout": m["layout"], "detect_accuracy": t["single_check"]["accuracy"], "zone_top1": t["zone_top1"],
            "zone_top2": t["zone_top2"], "events_caught": t["events_caught"], "days": m["days"],
            "loggers": m["pressure_loggers"], "meters": m["flow_meters"], "junctions": len(s.net.junctions),
            "topology": {"nodes": [[n.coordinates[0], n.coordinates[1], zone.get(k, -1), k] for k, n in s.net.wn.nodes()],
                         "links": [[names.index(link.start_node_name), names.index(link.end_node_name)]
                                   for _, link in s.net.wn.links()]}}


@router.get("/public/status")
def supply_status():
    """What a resident may know: which zones are being worked on and which junctions lose water."""
    zones = {z: "normal" for z in range(10)}
    dry: dict[str, str] = {}
    for r in db.query("SELECT status,zone,data FROM incidents WHERE status IN ('detected','approved','isolated')"):
        word = STATE[r["status"]]
        if RANK[word] > RANK[zones[r["zone"]]]:
            zones[r["zone"]] = word
        if r["status"] != "detected":
            data = json.loads(r["data"])
            plan = next(p for p in data["alarm"]["plans"] if p["kind"] == data.get("chosen_plan", "zone"))
            for j in plan["cut_off"]:
                if RANK[word] > RANK.get(dry.get(j, "normal"), 0):
                    dry[j] = word
    return {"zones": [{"zone": z, "state": s} for z, s in zones.items()], "junctions": dry, "updated": time.time()}


class Report(BaseModel):
    kind: str = Field(pattern="^(leak|no_water|low_pressure|dirty_water)$")
    junction: str = Field(max_length=10)
    note: str = Field("", max_length=200)


@router.post("/public/report")
def file_report(r: Report, request: Request):
    """A resident marks their street. A matching open alarm is linked straight away."""
    rate_limit(f"report:{request.client.host if request.client else '?'}", 6, 600)
    zone = svc().net.zones["junction_to_zone"].get(r.junction)
    if zone is None:
        raise HTTPException(400, "Pick your place on the map")
    ref = "JR-" + "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(6))
    with db.tx() as con:
        match = None
        if r.kind != "dirty_water":
            match = con.execute("SELECT id FROM incidents WHERE zone=? AND status IN ('detected','approved','isolated')"
                                " ORDER BY created DESC LIMIT 1", (zone,)).fetchone()
        con.execute("INSERT INTO reports(ref,created,kind,junction,zone,note,status,incident_id) VALUES(?,?,?,?,?,?,?,?)",
                    (ref, time.time(), r.kind, r.junction, zone, r.note.strip(), "linked" if match else "new",
                     match["id"] if match else None))
        db.log("Resident", "filed a report", match["id"] if match else None,
               f"{r.kind.replace('_', ' ')} at junction {r.junction}", con=con)
    return {"ref": ref, "zone": zone, "matched": bool(match)}


@router.get("/public/report/{ref}")
def track_report(ref: str, request: Request):
    rate_limit(f"track:{request.client.host if request.client else '?'}", 60, 600)
    row = db.one("SELECT r.ref,r.created,r.kind,r.junction,r.zone,r.status,i.status incident_status "
                 "FROM reports r LEFT JOIN incidents i ON i.id=r.incident_id WHERE r.ref=?", (ref.strip().upper(),))
    if not row:
        raise HTTPException(404, "No report with that reference")
    return row


@router.get("/reports")
def list_reports(u: dict = Depends(user)):
    return db.query("SELECT * FROM reports ORDER BY id DESC LIMIT 300")


@router.post("/reports/{rid}/close")
def close_report(rid: int, u: dict = Depends(need("admin", "operator"))):
    row = db.one("SELECT * FROM reports WHERE id=?", (rid,))
    if not row:
        raise HTTPException(404, "Report not found")
    db.execute("UPDATE reports SET status='closed' WHERE id=?", (rid,))
    db.log(u["name"], "closed report", row["incident_id"], row["ref"])
    return {"ok": True}
