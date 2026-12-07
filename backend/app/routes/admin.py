"""Settings, team, system health and database backup."""
import os
import sqlite3
import tempfile
import time
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask

from .. import db
from ..deps import need, state, svc, user

router = APIRouter(prefix="/api", tags=["administration"])
TABLES = ("users", "sessions", "incidents", "events", "crews", "reports", "readings")


@router.get("/settings")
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
    litres_per_person: float | None = Field(None, ge=20, le=1000)


@router.put("/settings")
def put_settings(s: Settings, u: dict = Depends(need("admin"))):
    values = s.model_dump(exclude_none=True)
    if "layout" in values and values["layout"] not in svc().metrics:
        raise HTTPException(400, "Unknown sensor layout")
    db.save_settings(values)
    db.log(u["name"], "changed settings", None, ", ".join(values))
    return db.settings()


@router.get("/users")
def users(u: dict = Depends(need("admin"))):
    return [db.public(r) for r in db.query("SELECT * FROM users ORDER BY id")]


class Role(BaseModel):
    role: str = Field(pattern="^(admin|operator|viewer)$")


def editable(uid: int, me: dict) -> dict:
    row = db.one("SELECT * FROM users WHERE id=?", (uid,))
    if not row:
        raise HTTPException(404, "User not found")
    if uid == me["id"] or row["email"] in db.DEMO_EMAILS:
        raise HTTPException(400, "Your own and demo accounts cannot be changed here")
    return row


@router.patch("/users/{uid}")
def set_role(uid: int, r: Role, u: dict = Depends(need("admin"))):
    target = editable(uid, u)
    db.execute("UPDATE users SET role=? WHERE id=?", (r.role, uid))
    db.log(u["name"], "changed role", None, f"{target['email']} to {r.role}")
    return {"ok": True}


@router.delete("/users/{uid}")
def delete_user(uid: int, u: dict = Depends(need("admin"))):
    target = editable(uid, u)
    db.execute("DELETE FROM users WHERE id=?", (uid,))
    db.log(u["name"], "removed user", None, target["email"])
    return {"ok": True}


@router.get("/system")
def system(u: dict = Depends(need("admin"))):
    s = svc()
    return {"uptime_s": time.time() - state["started"],
            "database": {"engine": f"SQLite {sqlite3.sqlite_version}", "journal": db.one("PRAGMA journal_mode")["journal_mode"],
                         "schema_version": db.one("PRAGMA user_version")["user_version"],
                         "size_kb": round(db.DB_PATH.stat().st_size / 1024),
                         "integrity": db.one("PRAGMA quick_check")["quick_check"],
                         "rows": {t: db.one(f"SELECT COUNT(*) n FROM {t}")["n"] for t in TABLES}},
            "models": [{"layout": k, "file_kb": round((s.model_path(k)).stat().st_size / 1024),
                        "detect": v["test"]["single_check"]["accuracy"], "zone_top1": v["test"]["zone_top1"]}
                       for k, v in s.metrics.items()]}


@router.get("/system/backup")
def backup(u: dict = Depends(need("admin"))):
    """A consistent copy of the live database, using SQLite's own backup API."""
    handle, name = tempfile.mkstemp(suffix=".db")
    os.close(handle)          # Windows cannot delete a file that is still open
    path = Path(name)
    source, target = db.connect(), sqlite3.connect(path)
    try:
        source.backup(target)
    finally:
        source.close()
        target.close()
    db.log(u["name"], "downloaded a database backup")
    return FileResponse(path, filename=time.strftime("jalrakshak-%Y%m%d-%H%M.db"), media_type="application/octet-stream",
                        background=BackgroundTask(path.unlink, missing_ok=True))
