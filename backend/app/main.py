"""JalRakshak AI API. Also serves the built dashboard from ../frontend/dist."""
from __future__ import annotations

import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse
from starlette.datastructures import MutableHeaders

from . import db
from .deps import state, svc  # noqa: F401  (state is used by the tests)
from .routes import admin, auth, field, incidents, insights, public
from .seed import seed_demo
from .service import Service

DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init()
    state["svc"] = Service()
    if not db.one("SELECT 1 FROM settings WHERE key='device_key'"):
        db.save_settings({"device_key": "node-" + secrets.token_hex(8)})
    seed_demo(state["svc"])
    yield


app = FastAPI(title="JalRakshak AI", version="3.0", lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=1000)


class SecureHeaders:
    """Plain ASGI middleware, so a browser that leaves mid-request cannot raise a server error."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        async def add(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers.setdefault("X-Content-Type-Options", "nosniff")
                headers.setdefault("X-Frame-Options", "DENY")
                headers.setdefault("Referrer-Policy", "no-referrer")
                if scope["path"].startswith("/api/"):
                    headers.setdefault("Cache-Control", "no-store")
            await send(message)

        await self.app(scope, receive, add if scope["type"] == "http" else send)


app.add_middleware(SecureHeaders)


@app.get("/api/health", tags=["administration"])
def health():
    return {"status": "ok", "version": app.version, "database": db.one("SELECT 1 ok")["ok"] == 1,
            "model": db.settings()["layout"]}


for module in (auth, insights, incidents, public, field, admin):
    app.include_router(module.router)


@app.get("/{path:path}", include_in_schema=False)
def spa(path: str):
    if path.startswith("api/"):
        raise HTTPException(404, "Not found")
    file = (DIST / path).resolve()
    if path and file.is_file() and DIST.resolve() in file.parents:
        return FileResponse(file)
    if not (DIST / "index.html").exists():
        raise HTTPException(503, "Dashboard not built: run npm run build in frontend/")
    return FileResponse(DIST / "index.html")
