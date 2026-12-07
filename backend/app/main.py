"""JalRakshak AI API. Also serves the built dashboard from ../frontend/dist."""
from __future__ import annotations

import csv
import io
import json
import secrets
import time
from contextlib import asynccontextmanager
from pathlib import Path

import numpy as np
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from . import db
from .hydraulics import CHECK_HOURS
from .seed import seed_demo
from .service import Service

DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
state: dict = {"live": {}}


def svc() -> Service:
    return state["svc"]


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init()
    state["svc"] = Service()
    if not db.query("SELECT 1 FROM settings WHERE key='device_key'"):
        db.save_settings({"device_key": "node-" + secrets.token_hex(8)})
    seed_demo(state["svc"])
    yield


app = FastAPI(title="JalRakshak AI", version="2.0", lifespan=lifespan)


# ------------------------------------------------------------------ auth
def token_of(authorization: str = Header("")) -> str:
    return authorization.removeprefix("Bearer ").strip()


def user(token: str = Depends(token_of)) -> dict:
    u = db.user_for(token)
    if not u:
        raise HTTPException(401, "Please sign in again")
    return u


def need(*roles):
    def check(u: dict = Depends(user)) -> dict:
        if u["role"] not in roles:
            raise HTTPException(403, f"Your role ({u['role']}) cannot do this")
        return u
    return check


class Credentials(BaseModel):
    email: str = Field(max_length=120)
    password: str = Field(max_length=200)
    name: str = Field("", max_length=60)


@app.get("/api/health")
def health():
    return {"status": "ok", "version": app.version}


@app.get("/api/public")
def public_stats():
    active = db.settings()["layout"]
    m = svc().metrics.get(active) or next(iter(svc().metrics.values()))
    t = m["test"]
    return {"layout": m["layout"], "detect_accuracy": t["single_check"]["accuracy"], "zone_top1": t["zone_top1"],
            "zone_top2": t["zone_top2"], "events_caught": t["events_caught"], "days": m["days"],
            "loggers": m["pressure_loggers"], "meters": m["flow_meters"], "junctions": len(svc().net.junctions),
            "topology": {"nodes": [[n.coordinates[0], n.coordinates[1], svc().net.zones["junction_to_zone"].get(k, -1)] for k, n in svc().net.wn.nodes()],
                         "links": [[svc().net.wn.node_name_list.index(l.start_node_name), svc().net.wn.node_name_list.index(l.end_node_name)] for _, l in svc().net.wn.links()]}}


@app.post("/api/auth/register")
def register(c: Credentials):
    try:
        u = db.create_user(c.email, c.password, c.name)
    except ValueError as e:
        raise HTTPException(400, str(e))
    db.log(u["name"], "created account")
    return {"user": u, "token": db.new_session(u["id"])}


@app.post("/api/auth/login")
def login(c: Credentials):
    try:
        u, token = db.login(c.email, c.password)
    except ValueError as e:
        raise HTTPException(401, str(e))
    db.log(u["name"], "signed in")
    return {"user": u, "token": token}


@app.post("/api/auth/logout")
def logout(token: str = Depends(token_of)):
    db.execute("DELETE FROM sessions WHERE token=?", (token,))
    return {"ok": True}


@app.get("/api/auth/me")
def me(u: dict = Depends(user)):
    return u


class Profile(BaseModel):
    name: str | None = Field(None, max_length=60)
    old_password: str | None = None
    new_password: str | None = None


@app.patch("/api/auth/me")
def update_me(p: Profile, u: dict = Depends(user), token: str = Depends(token_of)):
    if p.name is not None:
        if not p.name.strip():
            raise HTTPException(400, "Name cannot be empty")
        db.execute("UPDATE users SET name=? WHERE id=?", (p.name.strip(), u["id"]))
    if p.new_password:
        if u["email"] in [d[0] for d in db.DEMO_USERS]:
            raise HTTPException(400, "Demo account passwords are fixed")
        if not db.check_password(u["id"], p.old_password or ""):
            raise HTTPException(400, "Current password is wrong")
        if len(p.new_password) < 8 or len(p.new_password.encode()) > 72 or p.new_password.isalpha() or p.new_password.isdigit():
            raise HTTPException(400, "Password needs 8+ characters with letters and numbers")
        import bcrypt
        digest = bcrypt.hashpw(p.new_password.encode(), bcrypt.gensalt()).decode()
        db.execute("UPDATE users SET password=? WHERE id=?", (digest, u["id"]))
        db.execute("DELETE FROM sessions WHERE user_id=? AND token<>?", (u["id"], token))
    return db.user_for(token)


# ------------------------------------------------------------- network
@app.get("/api/topology")
def topology(u: dict = Depends(user)):
    return svc().topology(db.settings()["layout"])


@app.get("/api/metrics")
def metrics(u: dict = Depends(user)):
    return {"active": db.settings()["layout"], "layouts": svc().metrics}


class Sim(BaseModel):
    mode: str = Field("random", pattern="^(random|none|junction)$")
    junction: str | None = None
    area_m2: float | None = Field(None, ge=0.0002, le=0.012)
    start_hour: float | None = Field(None, ge=0, le=18)
    seed: int | None = Field(None, ge=0, le=10**9)
    noise: float = Field(1.0, ge=0, le=4)
    dead_logger: str | None = None
    save: bool = True


def save_incident(result: dict, who: str, created: float | None = None) -> int:
    a = result["alarm"]
    best = a["plans"][0]
    iid = db.execute(
        "INSERT INTO incidents(created,status,zone,confidence,detected_hour,saved_litres,affected,data) VALUES(?,?,?,?,?,?,?,?)",
        (created or time.time(), "detected", a["zone"], a["confidence"], a["hour"], best["saved_litres"],
         best["cut_off_count"], json.dumps(result)))
    db.log("JalRakshak AI", "raised alarm", iid, f"Zone {a['zone'] + 1} at {a['hour']:02d}:00")
    return iid


@app.post("/api/simulate")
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
        result["incident_id"] = save_incident(result, u["name"])
    return result


# ------------------------------------------------------------ incidents
def row(r: dict) -> dict:
    r = dict(r)
    r.pop("data", None)
    return r


@app.get("/api/incidents")
def incidents(status: str = "", zone: int | None = None, u: dict = Depends(user)):
    sql, args = "SELECT * FROM incidents WHERE 1=1", []
    if status:
        sql += " AND status=?"
        args.append(status)
    if zone is not None:
        sql += " AND zone=?"
        args.append(zone)
    return [row(r) for r in db.query(sql + " ORDER BY created DESC LIMIT 500", args)]


@app.get("/api/incidents.csv")
def incidents_csv(u: dict = Depends(user)):
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["id", "created", "status", "zone", "confidence", "detected_hour", "saved_litres", "junctions_cut_off", "assignee"])
    for r in db.query("SELECT * FROM incidents ORDER BY id"):
        assignee = r["assignee"]
        if assignee[:1] in "=+-@" and assignee:       # no spreadsheet formulas
            assignee = "'" + assignee
        w.writerow([r["id"], time.strftime("%Y-%m-%d %H:%M", time.localtime(r["created"])), r["status"], r["zone"] + 1,
                    round(r["confidence"], 3), r["detected_hour"], round(r["saved_litres"]), r["affected"], assignee])
    return Response(out.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=jalrakshak-incidents.csv"})


def get_incident(iid: int) -> dict:
    rows = db.query("SELECT * FROM incidents WHERE id=?", (iid,))
    if not rows:
        raise HTTPException(404, "Incident not found")
    r = rows[0]
    r["data"] = json.loads(r["data"])
    r["events"] = db.query("SELECT * FROM events WHERE incident_id=? ORDER BY id", (iid,))
    return r


@app.get("/api/incidents/{iid}")
def incident(iid: int, u: dict = Depends(user)):
    return get_incident(iid)


class Action(BaseModel):
    action: str = Field(pattern="^(approve|isolate|repair|dismiss|reopen|note|assign)$")
    plan: str | None = Field(None, pattern="^(zone|pinpoint)$")
    text: str = Field("", max_length=300)


FLOW = {"approve": (("detected",), "approved"), "isolate": (("approved",), "isolated"),
        "repair": (("isolated",), "repaired"), "dismiss": (("detected", "approved"), "dismissed"),
        "reopen": (("dismissed", "repaired"), "detected")}


@app.post("/api/incidents/{iid}/action")
def act(iid: int, a: Action, u: dict = Depends(need("admin", "operator"))):
    inc = get_incident(iid)
    detail = a.text.strip()
    if a.action in FLOW:
        allowed, new = FLOW[a.action]
        if inc["status"] not in allowed:
            raise HTTPException(409, f"Cannot {a.action} an incident that is {inc['status']}")
        db.execute("UPDATE incidents SET status=? WHERE id=?", (new, iid))
        if a.action == "approve" and a.plan:
            chosen = next(p for p in inc["data"]["alarm"]["plans"] if p["kind"] == a.plan)
            inc["data"]["chosen_plan"] = a.plan
            db.execute("UPDATE incidents SET saved_litres=?, affected=?, data=? WHERE id=?",
                       (chosen["saved_litres"], chosen["cut_off_count"], json.dumps(inc["data"]), iid))
            detail = f"{a.plan} plan, {len(chosen['valves'])} valves"
    elif not detail:
        raise HTTPException(400, "Write something first")
    elif a.action == "assign":
        db.execute("UPDATE incidents SET assignee=? WHERE id=?", (detail[:60], iid))
    words = {"approve": "approved isolation", "isolate": "confirmed valves closed", "repair": "marked repaired",
             "dismiss": "dismissed alarm", "reopen": "reopened", "note": "added note", "assign": "assigned crew"}
    db.log(u["name"], words[a.action], iid, detail)
    return get_incident(iid)


@app.delete("/api/incidents/{iid}")
def delete_incident(iid: int, u: dict = Depends(need("admin"))):
    get_incident(iid)
    db.execute("DELETE FROM incidents WHERE id=?", (iid,))
    db.log(u["name"], "deleted incident", None, f"#{iid}")
    return {"ok": True}


# ------------------------------------------------------------ overview
@app.get("/api/dashboard")
def dashboard(u: dict = Depends(user)):
    rows = db.query("SELECT * FROM incidents")
    real = [r for r in rows if r["status"] != "dismissed"]
    days = []
    today = time.localtime()
    midnight = time.mktime((today.tm_year, today.tm_mon, today.tm_mday, 0, 0, 0, 0, 0, -1))
    for back in range(13, -1, -1):
        lo = midnight - back * 86400
        day = [r for r in real if lo <= r["created"] < lo + 86400]
        days.append({"date": time.strftime("%d %b", time.localtime(lo)), "incidents": len(day),
                     "saved_kl": sum(r["saved_litres"] for r in day) / 1000})
    saved_kl = sum(r["saved_litres"] for r in real) / 1000
    return {"open": sum(r["status"] in ("detected", "approved", "isolated") for r in rows),
            "total": len(rows), "repaired": sum(r["status"] == "repaired" for r in rows),
            "saved_kl": saved_kl, "saved_rupees": saved_kl * db.settings()["water_cost_per_kl"],
            "by_zone": [{"zone": z, "total": sum(r["zone"] == z for r in real),
                         "open": sum(r["zone"] == z and r["status"] in ("detected", "approved", "isolated") for r in real)}
                        for z in range(10)],
            "days": days, "recent": [row(r) for r in sorted(rows, key=lambda r: -r["created"])[:6]],
            "events": db.query("SELECT * FROM events ORDER BY id DESC LIMIT 12")}


@app.get("/api/events")
def events(u: dict = Depends(user)):
    return db.query("SELECT * FROM events ORDER BY id DESC LIMIT 300")


# ------------------------------------------------------- settings, team
@app.get("/api/settings")
def get_settings(u: dict = Depends(user)):
    s = db.settings()
    if u["role"] != "admin":
        s.pop("device_key", None)
    return s


class Settings(BaseModel):
    layout: str | None = None
    water_cost_per_kl: float | None = Field(None, ge=0, le=10000)
    approval_delay_h: float | None = Field(None, ge=0, le=12)
    pressure_logger_cost: float | None = Field(None, ge=0, le=10**7)
    flow_meter_cost: float | None = Field(None, ge=0, le=10**8)


@app.put("/api/settings")
def put_settings(s: Settings, u: dict = Depends(need("admin"))):
    values = s.model_dump(exclude_none=True)
    if "layout" in values and values["layout"] not in svc().metrics:
        raise HTTPException(400, "Unknown sensor layout")
    db.save_settings(values)
    db.log(u["name"], "changed settings", None, ", ".join(values))
    return db.settings()


@app.get("/api/users")
def users(u: dict = Depends(need("admin"))):
    return [db.public(r) for r in db.query("SELECT * FROM users ORDER BY id")]


class Role(BaseModel):
    role: str = Field(pattern="^(admin|operator|viewer)$")


def editable(uid: int, me_: dict) -> dict:
    rows = db.query("SELECT * FROM users WHERE id=?", (uid,))
    if not rows:
        raise HTTPException(404, "User not found")
    if uid == me_["id"] or rows[0]["email"] in [d[0] for d in db.DEMO_USERS]:
        raise HTTPException(400, "Your own and demo accounts cannot be changed here")
    return rows[0]


@app.patch("/api/users/{uid}")
def set_role(uid: int, r: Role, u: dict = Depends(need("admin"))):
    target = editable(uid, u)
    db.execute("UPDATE users SET role=? WHERE id=?", (r.role, uid))
    db.log(u["name"], "changed role", None, f"{target['email']} to {r.role}")
    return {"ok": True}


@app.delete("/api/users/{uid}")
def delete_user(uid: int, u: dict = Depends(need("admin"))):
    target = editable(uid, u)
    db.execute("DELETE FROM users WHERE id=?", (uid,))
    db.log(u["name"], "removed user", None, target["email"])
    return {"ok": True}


# ------------------------------------------------- sensor node (virtual)
class Reading(BaseModel):
    node: str = Field("virtual-node-1", max_length=40)
    check: int = Field(ge=0, le=len(CHECK_HOURS) - 1)
    pressures: list[float]
    flows: list[float]


@app.post("/api/ingest")
def ingest(r: Reading, x_device_key: str = Header("")):
    """What a field gateway would call. Values follow the order of /api/node-config."""
    if not secrets.compare_digest(x_device_key.encode(), db.settings()["device_key"].encode()):
        raise HTTPException(401, "Bad device key")
    lay, model = svc().layout(db.settings()["layout"])
    if len(r.pressures) != len(lay.sensors) or len(r.flows) != len(lay.meters):
        raise HTTPException(400, f"Expected {len(lay.sensors)} pressures and {len(lay.meters)} flows")
    buf = state["live"].get(r.node)
    if buf is None or r.check == 0 or buf["layout"] != lay.name:
        buf = state["live"][r.node] = {"layout": lay.name, "p": {}, "q": {}, "log": {}}
        if len(state["live"]) > 20:
            state["live"].pop(next(iter(state["live"])))
    buf["p"][r.check], buf["q"][r.check] = r.pressures, r.flows
    P = svc().base_p[:, lay.p_idx][None].copy()
    Q = svc().base_q[:, lay.q_idx][None].astype(np.float32)
    for i in buf["p"]:
        P[0, i], Q[0, i] = buf["p"][i], buf["q"][i]
    prob, zone, _ = model(lay.features(P, Q, svc().base_p, svc().base_q)[0])
    thr = svc().metrics[lay.name]["threshold"]
    prev = buf["log"].get(r.check - 1)
    entry = {"check": r.check, "hour": CHECK_HOURS[r.check], "probability": float(prob[r.check]),
             "flagged": bool(prob[r.check] >= thr), "zone": int(zone[r.check].argmax()),
             "zone_confidence": float(zone[r.check].max()), "at": time.time()}
    entry["confirmed"] = bool(entry["flagged"] and prev and prev["flagged"])
    buf["log"][r.check] = entry
    return entry


@app.get("/api/node-config")
def node_config(u: dict = Depends(need("admin", "operator"))):
    lay, _ = svc().layout(db.settings()["layout"])
    return {"loggers": lay.sensors, "meters": lay.meters, "checks": CHECK_HOURS}


@app.get("/api/live")
def live(u: dict = Depends(user)):
    return [{"node": n, "log": [b["log"][k] for k in sorted(b["log"])]} for n, b in state["live"].items()]


@app.post("/api/live/demo")
def live_demo(s: Sim, check: int = 0, u: dict = Depends(need("admin", "operator"))):
    """Built-in virtual sensor node: produces one reading and feeds it through /api/ingest."""
    if not 0 <= check < len(CHECK_HOURS) or s.seed is None:
        raise HTTPException(400, "Need a seed and a valid check number")
    key = ("virtual", s.seed, s.mode, s.junction, db.settings()["layout"])
    if state.get("virtual_key") != key:
        rng = np.random.default_rng(s.seed)
        leak = None if s.mode == "none" else (s.junction or str(rng.choice(svc().net.junctions)))
        if leak is not None and leak not in svc().net.junctions:
            raise HTTPException(400, "Unknown junction")
        area = s.area_m2 or float(rng.uniform(0.003, 0.01))
        res = svc().net.run(leak, area, s.start_hour if s.start_hour is not None else 6.0, demand_seed=s.seed)
        P, Q = (a[CHECK_HOURS] for a in svc().net.readings(res))
        lay, _ = svc().layout(db.settings()["layout"])
        state["virtual_key"], state["virtual"] = key, lay.observe(P, Q, rng)
        state["virtual_leak"] = leak
    p, q = state["virtual"]
    entry = ingest(Reading(node="virtual-node-1", check=check, pressures=p[check].tolist(), flows=q[check].tolist()),
                   x_device_key=db.settings()["device_key"])
    return {**entry, "true_leak": state["virtual_leak"],
            "packet": {"pressures": [round(float(v), 2) for v in p[check][:6]], "flows_lps": [round(float(v) * 1000, 1) for v in q[check][:6]]}}


# ------------------------------------------------------------ dashboard
@app.get("/{path:path}")
def spa(path: str):
    if path.startswith("api/"):
        raise HTTPException(404, "Not found")
    file = (DIST / path).resolve()
    if path and file.is_file() and DIST.resolve() in file.parents:
        return FileResponse(file)
    if not (DIST / "index.html").exists():
        raise HTTPException(503, "Dashboard not built: run npm run build in frontend/")
    return FileResponse(DIST / "index.html")
