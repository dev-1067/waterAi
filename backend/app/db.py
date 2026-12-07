"""SQLite storage with migrations, indexes and real transactions.

Tables: users, sessions, login_failures, incidents, events (audit trail), crews,
reports (from residents), readings (from field nodes) and settings.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path

import bcrypt

DB_PATH = Path(os.environ.get("JAL_DB", Path(__file__).resolve().parent.parent / "data" / "jalrakshak.db"))
SESSION_TTL = 24 * 3600
DEMO_PASSWORD = "Jal@2026Demo"   # public demo accounts, local app only
DEMO_USERS = [("admin@jalrakshak.app", "Asha Admin", "admin"),
              ("operator@jalrakshak.app", "Om Operator", "operator"),
              ("viewer@jalrakshak.app", "Vani Viewer", "viewer")]
DEMO_EMAILS = {d[0] for d in DEMO_USERS}
DEFAULT_SETTINGS = {"layout": "P20+DMA", "water_cost_per_kl": 30.0, "approval_delay_h": 0.0,
                    "pressure_logger_cost": 25000, "flow_meter_cost": 150000, "litres_per_person": 135.0}
DEFAULT_CREWS = [("Crew A", 0), ("Crew B", 4), ("Crew C", 8)]
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_write = threading.RLock()

# One entry per schema version. Never edit an old one: add a new one.
MIGRATIONS = [
    """
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
      password TEXT NOT NULL, role TEXT NOT NULL, created REAL NOT NULL);
    CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,
      user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, created REAL NOT NULL);
    CREATE TABLE IF NOT EXISTS incidents(id INTEGER PRIMARY KEY, created REAL NOT NULL, status TEXT NOT NULL,
      zone INTEGER NOT NULL, confidence REAL NOT NULL, detected_hour INTEGER NOT NULL, saved_litres REAL NOT NULL,
      affected INTEGER NOT NULL, assignee TEXT DEFAULT '', data TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, ts REAL NOT NULL, who TEXT NOT NULL,
      action TEXT NOT NULL, incident_id INTEGER, detail TEXT DEFAULT '');
    CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
    """,
    """
    ALTER TABLE incidents ADD COLUMN flow_lps REAL NOT NULL DEFAULT 0;
    ALTER TABLE incidents ADD COLUMN priority TEXT NOT NULL DEFAULT 'P2';
    ALTER TABLE incidents ADD COLUMN sample INTEGER NOT NULL DEFAULT 0;
    CREATE TABLE crews(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, base_zone INTEGER NOT NULL,
      on_duty INTEGER NOT NULL DEFAULT 1);
    CREATE TABLE reports(id INTEGER PRIMARY KEY, ref TEXT UNIQUE NOT NULL, created REAL NOT NULL,
      kind TEXT NOT NULL CHECK(kind IN ('leak','no_water','low_pressure','dirty_water')),
      junction TEXT NOT NULL, zone INTEGER NOT NULL, note TEXT NOT NULL DEFAULT '',
      status TEXT NOT NULL DEFAULT 'new' CHECK(status IN ('new','linked','closed')),
      incident_id INTEGER REFERENCES incidents(id) ON DELETE SET NULL, sample INTEGER NOT NULL DEFAULT 0);
    CREATE TABLE readings(id INTEGER PRIMARY KEY, ts REAL NOT NULL, node TEXT NOT NULL, layout TEXT NOT NULL,
      check_no INTEGER NOT NULL, probability REAL NOT NULL, flagged INTEGER NOT NULL, confirmed INTEGER NOT NULL,
      zone INTEGER NOT NULL, zone_confidence REAL NOT NULL, pressures TEXT NOT NULL, flows TEXT NOT NULL);
    CREATE TABLE login_failures(email TEXT NOT NULL, ts REAL NOT NULL);
    CREATE INDEX ix_incidents_status ON incidents(status);
    CREATE INDEX ix_incidents_zone ON incidents(zone);
    CREATE INDEX ix_incidents_created ON incidents(created);
    CREATE INDEX ix_events_incident ON events(incident_id);
    CREATE INDEX ix_events_ts ON events(ts);
    CREATE INDEX ix_reports_status ON reports(status);
    CREATE INDEX ix_readings_node ON readings(node, id);
    CREATE INDEX ix_sessions_user ON sessions(user_id);
    CREATE INDEX ix_failures ON login_failures(email, ts);
    """,
]


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=15, isolation_level=None)   # we manage transactions ourselves
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    con.execute("PRAGMA synchronous=NORMAL")
    return con


@contextmanager
def tx():
    """One atomic write transaction: everything inside is committed together or not at all."""
    with _write:
        con = connect()
        try:
            con.execute("BEGIN IMMEDIATE")
            yield con
            con.execute("COMMIT")
        except BaseException:
            if con.in_transaction:
                con.execute("ROLLBACK")
            raise
        finally:
            con.close()


def query(sql: str, args=()) -> list[dict]:
    con = connect()          # WAL lets readers run alongside a writer
    try:
        return [dict(r) for r in con.execute(sql, args).fetchall()]
    finally:
        con.close()


def one(sql: str, args=()) -> dict | None:
    rows = query(sql, args)
    return rows[0] if rows else None


def execute(sql: str, args=()) -> int:
    with tx() as con:
        return con.execute(sql, args).lastrowid


def init() -> None:
    with _write:
        con = connect()
        try:
            con.execute("PRAGMA journal_mode=WAL")
            version = con.execute("PRAGMA user_version").fetchone()[0]
            for number, script in enumerate(MIGRATIONS[version:], version + 1):
                con.executescript(f"BEGIN;\n{script}\nPRAGMA user_version={number};\nCOMMIT;")
        finally:
            con.close()
    for email, name, role in DEMO_USERS:
        if not one("SELECT 1 FROM users WHERE email=?", (email,)):
            create_user(email, DEMO_PASSWORD, name, role)
    if not one("SELECT 1 FROM crews"):
        for name, zone in DEFAULT_CREWS:
            execute("INSERT INTO crews(name,base_zone) VALUES(?,?)", (name, zone))
    execute("DELETE FROM sessions WHERE created<?", (time.time() - SESSION_TTL,))


# ------------------------------------------------------------------ users
def public(u: dict) -> dict:
    return {k: u[k] for k in ("id", "email", "name", "role", "created")}


def check_strength(password: str) -> None:
    if len(password) < 8 or not re.search(r"\d", password) or not re.search(r"[A-Za-z]", password):
        raise ValueError("Password needs 8+ characters with letters and numbers")
    if len(password.encode()) > 72:
        raise ValueError("Password is too long")


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def create_user(email: str, password: str, name: str, role: str = "operator") -> dict:
    email = email.strip().lower()
    if not EMAIL.match(email):
        raise ValueError("Enter a valid email address")
    check_strength(password)
    try:
        uid = execute("INSERT INTO users(email,name,password,role,created) VALUES(?,?,?,?,?)",
                      (email, name.strip()[:60] or email.split("@")[0], hash_password(password), role, time.time()))
    except sqlite3.IntegrityError:
        raise ValueError("That email already has an account")
    return public(one("SELECT * FROM users WHERE id=?", (uid,)))


def check_password(user_id: int, password: str) -> bool:
    row = one("SELECT password FROM users WHERE id=?", (user_id,))
    return bool(row) and len(password.encode()) <= 72 and bcrypt.checkpw(password.encode(), row["password"].encode())


def login(email: str, password: str) -> tuple[dict, str]:
    email = email.strip().lower()
    cutoff = time.time() - 300
    if one("SELECT COUNT(*) n FROM login_failures WHERE email=? AND ts>?", (email, cutoff))["n"] >= 5:
        raise ValueError("Too many attempts. Try again in a few minutes")
    row = one("SELECT * FROM users WHERE email=?", (email,))
    if not row or not check_password(row["id"], password):
        with tx() as con:
            con.execute("DELETE FROM login_failures WHERE ts<?", (cutoff,))
            con.execute("INSERT INTO login_failures VALUES(?,?)", (email, time.time()))
        raise ValueError("Wrong email or password")
    execute("DELETE FROM login_failures WHERE email=?", (email,))
    return public(row), new_session(row["id"])


def new_session(user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    execute("INSERT INTO sessions VALUES(?,?,?)", (token, user_id, time.time()))
    return token


def user_for(token: str) -> dict | None:
    row = one("SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token=? AND s.created>?",
              (token, time.time() - SESSION_TTL))
    return public(row) if row else None


# --------------------------------------------------------------- settings
def settings() -> dict:
    out = dict(DEFAULT_SETTINGS)
    for r in query("SELECT * FROM settings"):
        out[r["key"]] = json.loads(r["value"])
    return out


def save_settings(values: dict) -> dict:
    with tx() as con:
        for k, v in values.items():
            con.execute("INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                        (k, json.dumps(v)))
    return settings()


def log(who: str, action: str, incident_id: int | None = None, detail: str = "", con=None, ts: float | None = None) -> None:
    sql = "INSERT INTO events(ts,who,action,incident_id,detail) VALUES(?,?,?,?,?)"
    args = (ts or time.time(), who, action, incident_id, detail)
    if con is None:
        execute(sql, args)
    else:
        con.execute(sql, args)
