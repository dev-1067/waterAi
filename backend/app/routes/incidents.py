"""Incidents, crews and the CSV export."""
import csv
import io
import sqlite3
import time

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .. import db, incidents
from ..deps import need, svc, user

router = APIRouter(prefix="/api", tags=["incidents"])


def refuse(e: incidents.Refused) -> HTTPException:
    return HTTPException(e.status, str(e))


@router.get("/incidents")
def list_incidents(status: str = "", zone: int | None = None, u: dict = Depends(user)):
    sql, args = ("SELECT i.*, (SELECT COUNT(*) FROM reports r WHERE r.incident_id=i.id) report_count "
                 "FROM incidents i WHERE 1=1"), []
    if status:
        sql += " AND status=?"
        args.append(status)
    if zone is not None:
        sql += " AND zone=?"
        args.append(zone)
    rows = db.query(sql + " ORDER BY created DESC LIMIT 500", args)
    for r in rows:
        r.pop("data")
    return rows


@router.get("/incidents.csv")
def incidents_csv(u: dict = Depends(user)):
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["id", "created", "status", "priority", "zone", "confidence", "detected_hour", "estimated_leak_lps",
                "saved_litres", "junctions_cut_off", "crew", "sample_data"])
    for r in db.query("SELECT * FROM incidents ORDER BY id"):
        crew = r["assignee"]
        if crew and crew[:1] in "=+-@":       # no spreadsheet formulas
            crew = "'" + crew
        w.writerow([r["id"], time.strftime("%Y-%m-%d %H:%M", time.localtime(r["created"])), r["status"], r["priority"],
                    r["zone"] + 1, round(r["confidence"], 3), r["detected_hour"], round(r["flow_lps"], 1),
                    round(r["saved_litres"]), r["affected"], crew, "yes" if r["sample"] else "no"])
    return Response(out.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=jalrakshak-incidents.csv"})


@router.get("/incidents/{iid}")
def get_incident(iid: int, u: dict = Depends(user)):
    try:
        r = incidents.get(iid)
    except incidents.Refused as e:
        raise refuse(e)
    r["crew_order"] = incidents.crews(svc().zone_centres, r["zone"])
    return r


class Action(BaseModel):
    action: str = Field(pattern="^(approve|isolate|repair|dismiss|reopen|note|assign)$")
    plan: str | None = Field(None, pattern="^(zone|pinpoint)$")
    text: str = Field("", max_length=300)


@router.post("/incidents/{iid}/action")
def act(iid: int, a: Action, u: dict = Depends(need("admin", "operator"))):
    try:
        incidents.act(iid, a.action, a.plan, a.text, u["name"])
    except incidents.Refused as e:
        raise refuse(e)
    return get_incident(iid, u)


@router.delete("/incidents/{iid}")
def delete_incident(iid: int, u: dict = Depends(need("admin"))):
    with db.tx() as con:
        if not con.execute("SELECT 1 FROM incidents WHERE id=?", (iid,)).fetchone():
            raise HTTPException(404, "Incident not found")
        con.execute("UPDATE reports SET status='new' WHERE incident_id=? AND status='linked'", (iid,))
        con.execute("DELETE FROM incidents WHERE id=?", (iid,))
        db.log(u["name"], "deleted incident", None, f"#{iid}", con=con)
    return {"ok": True}


# ------------------------------------------------------------------ crews
@router.get("/crews")
def list_crews(u: dict = Depends(user)):
    return incidents.crews(svc().zone_centres)


class Crew(BaseModel):
    name: str = Field(min_length=2, max_length=30, pattern=r"^[A-Za-z0-9][A-Za-z0-9 .\-]*$")
    base_zone: int = Field(ge=0, le=9)


@router.post("/crews")
def add_crew(c: Crew, u: dict = Depends(need("admin"))):
    try:
        db.execute("INSERT INTO crews(name,base_zone) VALUES(?,?)", (c.name.strip(), c.base_zone))
    except sqlite3.IntegrityError:
        raise HTTPException(400, "A crew with that name already exists")
    db.log(u["name"], "added crew", None, c.name)
    return incidents.crews(svc().zone_centres)


class Duty(BaseModel):
    on_duty: bool


@router.patch("/crews/{cid}")
def set_duty(cid: int, d: Duty, u: dict = Depends(need("admin", "operator"))):
    crew = db.one("SELECT * FROM crews WHERE id=?", (cid,))
    if not crew:
        raise HTTPException(404, "Crew not found")
    db.execute("UPDATE crews SET on_duty=? WHERE id=?", (int(d.on_duty), cid))
    db.log(u["name"], "crew on duty" if d.on_duty else "crew off duty", None, crew["name"])
    return incidents.crews(svc().zone_centres)
