import logging

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr

from . import auth, simulation_service

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="JalRakshak AI - Water Network Leak Guardian API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    name: str = ""


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class SimulateRequest(BaseModel):
    mode: str = "random_leak"  # "random_leak" | "no_leak" | "specific_leak"
    leak_junction: str | None = None
    leak_area: float | None = None
    start_hour: float | None = None
    seed: int | None = None


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "jalrakshak-backend"}


@app.post("/api/auth/register")
def register(req: RegisterRequest):
    try:
        user, token = auth.register(req.email, req.password, req.name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"token": token, "user": user}


@app.post("/api/auth/login")
def login(req: LoginRequest):
    try:
        user, token = auth.login(req.email, req.password)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    return {"token": token, "user": user}


@app.post("/api/auth/demo-login")
def demo_login():
    try:
        user, token = auth.demo_login()
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    return {"token": token, "user": user}


@app.post("/api/auth/logout")
def logout(token: str = Depends(auth.get_current_token)):
    auth.logout(token)
    return {"status": "ok"}


@app.get("/api/auth/me")
def me(current_user: dict = Depends(auth.get_current_user)):
    return current_user


@app.get("/api/network/topology")
def get_topology(current_user: dict = Depends(auth.get_current_user)):
    return simulation_service.network_topology()


@app.get("/api/models/metrics")
def get_metrics(current_user: dict = Depends(auth.get_current_user)):
    return simulation_service.metrics_report()


@app.post("/api/simulate/run")
def simulate_run(req: SimulateRequest, current_user: dict = Depends(auth.get_current_user)):
    if req.mode == "no_leak":
        leak_junction = "none"
    elif req.mode == "specific_leak" and req.leak_junction:
        leak_junction = req.leak_junction
    else:
        leak_junction = "random"

    try:
        result = simulation_service.run_demo_simulation(
            leak_junction=leak_junction,
            leak_area=req.leak_area,
            start_hour=req.start_hour,
            seed=req.seed,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Simulation failed: {exc}") from exc
    return result
