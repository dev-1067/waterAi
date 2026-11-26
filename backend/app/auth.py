"""Minimal real authentication: bcrypt-hashed passwords in a local JSON
file, bearer-token sessions kept in memory. No mocked/fake login - this is
a genuine register/login flow, just without the operational overhead of a
database server for a hackathon demo."""
import json
import re
import secrets
import time
import uuid
from pathlib import Path

import bcrypt
from fastapi import Header, HTTPException

USERS_FILE = Path(__file__).resolve().parent.parent / "data" / "users.json"
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

_sessions: dict[str, str] = {}  # token -> user_id


def _load_users() -> dict:
    if not USERS_FILE.exists():
        return {}
    return json.loads(USERS_FILE.read_text())


def _save_users(users: dict) -> None:
    USERS_FILE.parent.mkdir(parents=True, exist_ok=True)
    USERS_FILE.write_text(json.dumps(users, indent=2))


def _hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def _public(user: dict) -> dict:
    return {"id": user["id"], "email": user["email"], "name": user.get("name", ""), "created_at": user["created_at"]}


def register(email: str, password: str, name: str = "") -> tuple[dict, str]:
    email = email.strip().lower()
    if not EMAIL_RE.match(email):
        raise ValueError("Please enter a valid email address.")
    if len(password) < 6:
        raise ValueError("Password must be at least 6 characters long.")

    users = _load_users()
    if email in users:
        raise ValueError("An account with this email already exists.")

    user_id = str(uuid.uuid4())
    user = {
        "id": user_id,
        "email": email,
        "name": name.strip() or email.split("@")[0],
        "password_hash": _hash_password(password),
        "created_at": time.time(),
    }
    users[email] = user
    _save_users(users)

    token = secrets.token_urlsafe(32)
    _sessions[token] = user_id
    return _public(user), token


def login(email: str, password: str) -> tuple[dict, str]:
    email = email.strip().lower()
    users = _load_users()
    user = users.get(email)
    if not user or not _verify_password(password, user["password_hash"]):
        raise ValueError("Invalid email or password.")

    token = secrets.token_urlsafe(32)
    _sessions[token] = user["id"]
    return _public(user), token


def logout(token: str) -> None:
    _sessions.pop(token, None)


def _extract_token(authorization: str | None) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated.")
    return authorization.split(" ", 1)[1].strip()


def get_current_user(authorization: str | None = Header(None)) -> dict:
    token = _extract_token(authorization)
    user_id = _sessions.get(token)
    if not user_id:
        raise HTTPException(status_code=401, detail="Session expired or invalid. Please sign in again.")
    users = _load_users()
    for user in users.values():
        if user["id"] == user_id:
            return _public(user)
    raise HTTPException(status_code=401, detail="Session expired or invalid. Please sign in again.")


def get_current_token(authorization: str | None = Header(None)) -> str:
    return _extract_token(authorization)
