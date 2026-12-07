"""Accounts and sessions."""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .. import db
from ..deps import rate_limit, token_of, user

router = APIRouter(prefix="/api/auth", tags=["accounts"])


class Credentials(BaseModel):
    email: str = Field(max_length=120)
    password: str = Field(max_length=200)
    name: str = Field("", max_length=60)


class Profile(BaseModel):
    name: str | None = Field(None, max_length=60)
    old_password: str | None = Field(None, max_length=200)
    new_password: str | None = Field(None, max_length=200)


@router.post("/register")
def register(c: Credentials, request: Request):
    rate_limit(f"register:{request.client.host if request.client else '?'}", 20, 600)
    try:
        u = db.create_user(c.email, c.password, c.name)
    except ValueError as e:
        raise HTTPException(400, str(e))
    db.log(u["name"], "created account")
    return {"user": u, "token": db.new_session(u["id"])}


@router.post("/login")
def login(c: Credentials):
    try:
        u, token = db.login(c.email, c.password)
    except ValueError as e:
        raise HTTPException(401, str(e))
    db.log(u["name"], "signed in")
    return {"user": u, "token": token}


@router.post("/logout")
def logout(token: str = Depends(token_of)):
    db.execute("DELETE FROM sessions WHERE token=?", (token,))
    return {"ok": True}


@router.get("/me")
def me(u: dict = Depends(user)):
    return u


@router.patch("/me")
def update_me(p: Profile, u: dict = Depends(user), token: str = Depends(token_of)):
    if p.name is not None:
        if not p.name.strip():
            raise HTTPException(400, "Name cannot be empty")
        db.execute("UPDATE users SET name=? WHERE id=?", (p.name.strip(), u["id"]))
    if p.new_password:
        if u["email"] in db.DEMO_EMAILS:
            raise HTTPException(400, "Demo account passwords are fixed")
        if not db.check_password(u["id"], p.old_password or ""):
            raise HTTPException(400, "Current password is wrong")
        try:
            db.check_strength(p.new_password)
        except ValueError as e:
            raise HTTPException(400, str(e))
        with db.tx() as con:
            con.execute("UPDATE users SET password=? WHERE id=?", (db.hash_password(p.new_password), u["id"]))
            con.execute("DELETE FROM sessions WHERE user_id=? AND token<>?", (u["id"], token))
    return db.user_for(token)
