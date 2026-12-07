"""Shared state and request dependencies."""
from __future__ import annotations

import time

from fastapi import Depends, Header, HTTPException

from . import db
from .service import Service

state: dict = {"started": time.time(), "hits": {}}


def svc() -> Service:
    return state["svc"]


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


def rate_limit(key: str, limit: int, window_s: int) -> None:
    """Small in-memory limiter for the endpoints that need no sign-in."""
    now = time.time()
    hits = state["hits"]
    if len(hits) > 5000:
        hits.clear()
    recent = [t for t in hits.get(key, []) if now - t < window_s]
    if len(recent) >= limit:
        raise HTTPException(429, "Too many requests. Please try again later")
    hits[key] = recent + [now]
