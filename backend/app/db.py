"""SQLite storage: users, sessions, incidents, audit trail and settings."""
from __future__ import annotations

import json
import os
import re
import secrets
import sqlite3
import threading
import time
from pathlib import Path

import bcrypt

DB_PATH = Path(os.environ.get("JAL_DB", Path(__file__).resolve().parent.parent / "data" / "jalrakshak.db"))
SESSION_TTL = 24 * 3600
DEMO_PASSWORD = "Jal@2026Demo"   # public demo accounts, local app only
DEMO_USERS = [("admin@jalrakshak.app", "Asha Admin", "admin"),
              ("operator@jalrakshak.app", "Om Operator", "operator"),
              ("viewer@jalrakshak.app", "Vani Viewer", "viewer")]
DEFAULT_SETTINGS = {"layout": "P20+DMA", "water_cost_per_kl": 30.0, "approval_delay_h": 0.0,
                    "pressure_logger_cost": 25000, "flow_meter_cost": 150000}
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_lock = threading.RLock()
_failed: dict[str, list[float]] = {}

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
  password TEXT NOT NULL, role TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS incidents(id INTEGER PRIMARY KEY, created REAL NOT NULL, status TEXT NOT NULL, zone INTEGER NOT NULL,
  confidence REAL NOT NULL, detected_hour INTEGER NOT NULL, saved_litres REAL NOT NULL, affected INTEGER NOT NULL,
  assignee TEXT DEFAULT '', data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, ts REAL NOT NULL, who TEXT NOT NULL, action TEXT NOT NULL,
  incident_id INTEGER, detail TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=15)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con


def query(sql: str, args=()) -> list[dict]:
    with _lock:
        con = connect()
        try:
            return [dict(r) for r in con.execute(sql, args).fetchall()]
        finally:
            con.close()


def execute(sql: str, args=()) -> int:
    with _lock:
        con = connect()
        try:
            with con:
                return con.execute(sql, args).lastrowid
        finally:
            con.close()


def init() -> None:
    with _lock:
        con = connect()
        with con:
            con.executescript(SCHEMA)
        con.close()
    for email, name, role in DEMO_USERS:
        if not query("SELECT 1 FROM users WHERE email=?", (email,)):
            create_user(email, DEMO_PASSWORD, name, role)


def public(u: dict) -> dict:
    return {k: u[k] for k in ("id", "email", "name", "role", "created")}


def create_user(email: str, password: str, name: str, role: str = "operator") -> dict:
    email = email.strip().lower()
    if not EMAIL.match(email):
        raise ValueError("Enter a valid email address")
    if len(password) < 8 or not re.search(r"\d", password) or not re.search(r"[A-Za-z]", password):
        raise ValueError("Password needs 8+ characters with letters and numbers")
    if len(password.encode()) > 72:
        raise ValueError("Password is too long")
    if query("SELECT 1 FROM users WHERE email=?", (email,)):
        raise ValueError("That email already has an account")
    digest = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    uid = execute("INSERT INTO users(email,name,password,role,created) VALUES(?,?,?,?,?)",
                  (email, name.strip()[:60] or email.split("@")[0], digest, role, time.time()))
    return public(query("SELECT * FROM users WHERE id=?", (uid,))[0])


def check_password(user_id: int, password: str) -> bool:
    row = query("SELECT password FROM users WHERE id=?", (user_id,))
    return bool(row) and len(password.encode()) <= 72 and bcrypt.checkpw(password.encode(), row[0]["password"].encode())


def login(email: str, password: str) -> tuple[dict, str]:
    email = email.strip().lower()
    now = time.time()
    recent = [t for t in _failed.get(email, []) if now - t < 300]
    if len(recent) >= 5:
        raise ValueError("Too many attempts. Try again in a few minutes")
    rows = query("SELECT * FROM users WHERE email=?", (email,))
    if not rows or not check_password(rows[0]["id"], password):
        _failed[email] = recent + [now]
        raise ValueError("Wrong email or password")
    _failed.pop(email, None)
    return public(rows[0]), new_session(rows[0]["id"])


def new_session(user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    execute("INSERT INTO sessions VALUES(?,?,?)", (token, user_id, time.time()))
    return token


def user_for(token: str) -> dict | None:
    rows = query("SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token=? AND s.created>?",
                 (token, time.time() - SESSION_TTL))
    return public(rows[0]) if rows else None


def settings() -> dict:
    out = dict(DEFAULT_SETTINGS)
    for r in query("SELECT * FROM settings"):
        out[r["key"]] = json.loads(r["value"])
    return out


def save_settings(values: dict) -> dict:
    for k, v in values.items():
        execute("INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (k, json.dumps(v)))
    return settings()


def log(who: str, action: str, incident_id: int | None = None, detail: str = "") -> None:
    execute("INSERT INTO events(ts,who,action,incident_id,detail) VALUES(?,?,?,?,?)",
            (time.time(), who, action, incident_id, detail))
