"""Incident rules: creating, moving through the workflow, crews and linked resident reports."""
from __future__ import annotations

import json
import time

from . import db

OPEN = ("detected", "approved", "isolated")
FLOW = {"approve": (("detected",), "approved"), "isolate": (("approved",), "isolated"),
        "repair": (("isolated",), "repaired"), "dismiss": (("detected", "approved"), "dismissed"),
        "reopen": (("dismissed", "repaired"), "detected")}
WORDS = {"approve": "approved isolation", "isolate": "confirmed valves closed", "repair": "marked repaired",
         "dismiss": "dismissed alarm", "reopen": "reopened", "note": "added note", "assign": "assigned crew"}
LINKABLE = "('leak','no_water','low_pressure')"


class Refused(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def save(result: dict, created: float | None = None, sample: bool = False) -> int:
    """Store an alarm and attach any resident report already waiting in that zone."""
    a = result["alarm"]
    best = a["plans"][0]
    created = created or time.time()
    with db.tx() as con:
        iid = con.execute(
            "INSERT INTO incidents(created,status,zone,confidence,detected_hour,saved_litres,affected,data,flow_lps,priority,sample)"
            " VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (created, "detected", a["zone"], a["confidence"], a["hour"], best["saved_litres"], best["cut_off_count"],
             json.dumps(result), a["flow_lps"] or 0, a["priority"], int(sample))).lastrowid
        db.log("JalRakshak AI", "raised alarm", iid, f"{a['priority']} in zone {a['zone'] + 1}", con=con, ts=created)
        con.execute(f"UPDATE reports SET status='linked', incident_id=? WHERE status='new' AND zone=? AND kind IN {LINKABLE}",
                    (iid, a["zone"]))
    return iid


def get(iid: int) -> dict:
    r = db.one("SELECT * FROM incidents WHERE id=?", (iid,))
    if not r:
        raise Refused(404, "Incident not found")
    r["data"] = json.loads(r["data"])
    r["events"] = db.query("SELECT * FROM events WHERE incident_id=? ORDER BY id", (iid,))
    r["reports"] = db.query("SELECT ref,created,kind,junction,note,status,sample FROM reports WHERE incident_id=? ORDER BY id", (iid,))
    return r


def act(iid: int, action: str, plan: str | None, text: str, who: str) -> None:
    """One workflow step. The status check and the update happen in the same transaction,
    so two operators clicking at once cannot both succeed."""
    detail = text.strip()
    with db.tx() as con:
        row = con.execute("SELECT status,data FROM incidents WHERE id=?", (iid,)).fetchone()
        if not row:
            raise Refused(404, "Incident not found")
        if action in FLOW:
            allowed, new = FLOW[action]
            if row["status"] not in allowed:
                raise Refused(409, f"Cannot {action} an incident that is {row['status']}")
            con.execute("UPDATE incidents SET status=? WHERE id=?", (new, iid))
            if action == "approve":
                data = json.loads(row["data"])
                kind = plan or "zone"
                chosen = next(p for p in data["alarm"]["plans"] if p["kind"] == kind)
                data["chosen_plan"] = kind
                con.execute("UPDATE incidents SET saved_litres=?, affected=?, data=? WHERE id=?",
                            (chosen["saved_litres"], chosen["cut_off_count"], json.dumps(data), iid))
                detail = f"{kind} plan, {len(chosen['valves'])} valves"
            if action == "repair":
                con.execute("UPDATE reports SET status='closed' WHERE incident_id=?", (iid,))
            if action == "dismiss":
                con.execute("UPDATE reports SET status='new', incident_id=NULL WHERE incident_id=? AND status='linked'", (iid,))
        elif not detail:
            raise Refused(400, "Write something first")
        elif action == "assign":
            if not con.execute("SELECT 1 FROM crews WHERE name=? AND on_duty=1", (detail,)).fetchone():
                raise Refused(400, "That crew is not on duty")
            con.execute("UPDATE incidents SET assignee=? WHERE id=?", (detail, iid))
        db.log(who, WORDS[action], iid, detail, con=con)


def crews(zone_centres: dict[int, tuple[float, float]], for_zone: int | None = None) -> list[dict]:
    """Crews with their open workload; with a zone, ordered by who should go (free first, then nearest)."""
    out = db.query(
        "SELECT c.id,c.name,c.base_zone,c.on_duty, COUNT(i.id) open_jobs FROM crews c "
        "LEFT JOIN incidents i ON i.assignee=c.name AND i.status IN ('detected','approved','isolated') "
        "GROUP BY c.id ORDER BY c.name")
    if for_zone is not None:
        tx_, ty = zone_centres[for_zone]

        def key(c):
            x, y = zone_centres[c["base_zone"]]
            return (not c["on_duty"], c["open_jobs"], (x - tx_) ** 2 + (y - ty) ** 2)

        out.sort(key=key)
    return out
