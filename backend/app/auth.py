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

SESSION_TTL_SECONDS = 24 * 3600
MAX_LOGIN_ATTEMPTS = 5
LOGIN_LOCKOUT_SECONDS = 5 * 60

_sessions: dict[str, tuple[str, float]] = {}  # token -> (user_id, created_at)
_login_attempts: dict[str, list[float]] = {}  # email -> [failed attempt timestamps]


def _is_locked_out(email: str) -> float | None:
    """Returns seconds remaining in the lockout, or None if not locked out.
    A simple per-email throttle against password-guessing - the kind of
    basic protection a public-facing login endpoint needs even for a
    hackathon demo."""
    now = time.time()
    attempts = [t for t in _login_attempts.get(email, []) if now - t < LOGIN_LOCKOUT_SECONDS]
    _login_attempts[email] = attempts
    if len(attempts) >= MAX_LOGIN_ATTEMPTS:
        return LOGIN_LOCKOUT_SECONDS - (now - attempts[0])
    return None


def _record_failed_attempt(email: str) -> None:
    _login_attempts.setdefault(email, []).append(time.time())


def _clear_failed_attempts(email: str) -> None:
    _login_attempts.pop(email, None)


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
    _sessions[token] = (user_id, time.time())
    return _public(user), token


def login(email: str, password: str) -> tuple[dict, str]:
    email = email.strip().lower()

    remaining = _is_locked_out(email)
    if remaining is not None:
        raise ValueError(f"Too many failed attempts. Try again in {int(remaining) // 60 + 1} minute(s).")

    users = _load_users()
    user = users.get(email)
    if not user or not _verify_password(password, user["password_hash"]):
        _record_failed_attempt(email)
        raise ValueError("Invalid email or password.")

    _clear_failed_attempts(email)
    token = secrets.token_urlsafe(32)
    _sessions[token] = (user["id"], time.time())
    return _public(user), token


DEMO_EMAIL = "demo@jalrakshak.ai"
DEMO_PASSWORD = "demo1234"
DEMO_NAME = "Demo Operator"


def demo_login() -> tuple[dict, str]:
    """One-click 'Try the demo' entry point: logs into the fixed demo
    account, creating it first if this is a fresh deployment with no
    users yet. This is still a real login through the same register/login
    code path - not a bypass - so it works identically to a normal account
    everywhere else in the app."""
    users = _load_users()
    if DEMO_EMAIL not in users:
        try:
            return register(DEMO_EMAIL, DEMO_PASSWORD, DEMO_NAME)
        except ValueError:
            pass  # lost a race with another request creating it; fall through to login
    return login(DEMO_EMAIL, DEMO_PASSWORD)


def logout(token: str) -> None:
    _sessions.pop(token, None)


def _extract_token(authorization: str | None) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated.")
    return authorization.split(" ", 1)[1].strip()


def get_current_user(authorization: str | None = Header(None)) -> dict:
    token = _extract_token(authorization)
    session = _sessions.get(token)
    if not session:
        raise HTTPException(status_code=401, detail="Session expired or invalid. Please sign in again.")

    user_id, created_at = session
    if time.time() - created_at > SESSION_TTL_SECONDS:
        _sessions.pop(token, None)
        raise HTTPException(status_code=401, detail="Session expired or invalid. Please sign in again.")

    users = _load_users()
    for user in users.values():
        if user["id"] == user_id:
            return _public(user)
    raise HTTPException(status_code=401, detail="Session expired or invalid. Please sign in again.")


def get_current_token(authorization: str | None = Header(None)) -> str:
    return _extract_token(authorization)
