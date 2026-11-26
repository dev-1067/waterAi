"""Ties the simulator + trained models together into the one call the API
and the dashboard's "Run Simulation" page actually use. Everything here is
a real WNTR hydraulic simulation and real trained-model inference - there
is no mocked/hand-authored demo data anywhere in this module."""
from __future__ import annotations

import random
import threading
from functools import lru_cache

import joblib
import numpy as np
import pandas as pd
import wntr

from .features import add_derived_features, confirm_with_persistence
from .network import compute_zones
from .scenario_gen import CHECK_HOURS, HORIZON_H, LEAK_AREA_RANGE, NetworkContext, fresh_network

MODELS_DIR = __import__("pathlib").Path(__file__).resolve().parent.parent / "models"

_lock = threading.Lock()
_ctx: NetworkContext | None = None
_baseline_pressure = None
_baseline_flow = None
_models = None


def _load_models():
    global _models
    if _models is None:
        _models = {
            "detector": joblib.load(MODELS_DIR / "leak_detector.joblib"),
            "zone": joblib.load(MODELS_DIR / "zone_localizer.joblib"),
            "junction": joblib.load(MODELS_DIR / "junction_localizer.joblib"),
        }
    return _models


def get_context() -> NetworkContext:
    global _ctx, _baseline_pressure, _baseline_flow
    with _lock:
        if _ctx is None:
            _ctx = NetworkContext.build()
            rng = random.Random(0)
            wn = fresh_network(_ctx)
            sim = wntr.sim.WNTRSimulator(wn)
            res = sim.run_sim()
            _baseline_pressure = res.node["pressure"][_ctx.sensors].to_numpy()
            flows = res.link["flowrate"][_ctx.pump_names].to_numpy()
            _baseline_flow = np.abs(flows).sum(axis=1)
    return _ctx


def network_topology() -> dict:
    """Everything the dashboard's network map needs to draw the graph:
    junction/tank/reservoir coordinates (from the real Net3 INP file),
    pipes, zone membership, sensor placement, and boundary valves."""
    ctx = get_context()
    wn = ctx.wn_template
    zones = ctx.zones

    nodes = []
    for name, node in wn.nodes():
        x, y = node.coordinates
        nodes.append(
            {
                "id": name,
                "type": node.node_type,
                "x": x,
                "y": y,
                "zone": zones["junction_to_zone"].get(name),
                "is_sensor": name in ctx.sensors,
            }
        )

    links = []
    for name, link in wn.links():
        links.append(
            {
                "id": name,
                "type": link.link_type,
                "from": link.start_node_name,
                "to": link.end_node_name,
            }
        )

    return {
        "nodes": nodes,
        "links": links,
        "zones": {str(z): members for z, members in zones["zone_junctions"].items()},
        "zone_boundary_pipes": {str(z): pipes for z, pipes in zones["zone_boundary_pipes"].items()},
        "sensors": ctx.sensors,
        "num_zones": len(zones["zone_junctions"]),
    }


def metrics_report() -> dict:
    import json

    report_path = MODELS_DIR / "metrics_report.json"
    severity_path = MODELS_DIR / "detectability_by_severity.json"
    out = {}
    if report_path.exists():
        out["models"] = json.loads(report_path.read_text())
    if severity_path.exists():
        out["detectability_by_severity"] = json.loads(severity_path.read_text())
    return out


def run_demo_simulation(
    leak_junction: str | None = "random",
    leak_area: float | None = None,
    start_hour: float | None = None,
    seed: int | None = None,
) -> dict:
    """Runs one full simulated day, scores every 2-hour check with the real
    trained models, and (if/when the detector first flags it) works out
    the auto-isolation plan and the real litres saved vs. a "nobody
    noticed until end of day" baseline, computed from WNTR's own
    leak_demand time series - not an invented number."""
    ctx = get_context()
    rng = random.Random(seed if seed is not None else random.randint(0, 10**9))

    has_leak = leak_junction != "none"
    if has_leak:
        if leak_junction in (None, "random"):
            leak_junction = rng.choice(ctx.wn_template.junction_name_list)
        if leak_area is None:
            leak_area = rng.uniform(*LEAK_AREA_RANGE)
        if start_hour is None:
            start_hour = rng.uniform(1, 14)
    else:
        leak_junction = None
        leak_area = 0.0
        start_hour = 0.0

    wn = fresh_network(ctx)
    end_hour = HORIZON_H
    if has_leak:
        node = wn.get_node(leak_junction)
        node.add_leak(wn, area=leak_area, start_time=int(start_hour * 3600), end_time=int(end_hour * 3600))

    sim = wntr.sim.WNTRSimulator(wn)
    res = sim.run_sim()

    sensor_pressure = res.node["pressure"][ctx.sensors].to_numpy()
    flows = res.link["flowrate"][ctx.pump_names].to_numpy()
    master_flow = np.abs(flows).sum(axis=1)
    leak_demand_series = (
        res.node["leak_demand"][leak_junction].to_numpy() if has_leak else np.zeros(sensor_pressure.shape[0])
    )
    hours = np.arange(sensor_pressure.shape[0])  # hourly rows, 0..24

    true_zone = ctx.zones["junction_to_zone"].get(leak_junction) if has_leak else None

    models = _load_models()
    det_bundle, zone_bundle, junc_bundle = models["detector"], models["zone"], models["junction"]

    timeline = []
    detected_at_hour = None
    for check_hour in CHECK_HOURS:
        observed_p = sensor_pressure[check_hour, :] + np.array([rng.gauss(0, 0.35) for _ in ctx.sensors])
        observed_flow = master_flow[check_hour] + rng.gauss(0, 0.00002)
        residual_p = _baseline_pressure[check_hour, :] - observed_p
        residual_flow = observed_flow - _baseline_flow[check_hour]

        row = {"scenario_id": 0, "check_hour": check_hour, "residual_flow": float(residual_flow), "observed_flow": float(observed_flow)}
        for i in range(len(ctx.sensors)):
            row[f"res_p_{i}"] = float(residual_p[i])
            row[f"obs_p_{i}"] = float(observed_p[i])
        timeline.append(row)

    tdf = add_derived_features(pd.DataFrame(timeline))
    det_pred = det_bundle["model"].predict(tdf[det_bundle["columns"]])
    det_proba = det_bundle["model"].predict_proba(tdf[det_bundle["columns"]])[:, 1]
    tdf["pred"] = det_pred
    confirmed = confirm_with_persistence(tdf)["confirmed"].to_numpy()

    results = []
    for i, check_hour in enumerate(CHECK_HOURS):
        is_raw_flag = bool(det_pred[i])
        is_confirmed = bool(confirmed[i])
        results.append(
            {
                "check_hour": int(check_hour),
                "leak_probability": float(det_proba[i]),
                "flagged": is_raw_flag,
                "detected": is_confirmed,
                "true_leak_active": bool(has_leak and start_hour <= check_hour),
            }
        )
        if is_confirmed and detected_at_hour is None:
            detected_at_hour = check_hour

    zone_prediction = None
    junction_predictions = None
    isolation_pipes: list[str] = []
    if detected_at_hour is not None:
        row = tdf[tdf["check_hour"] == detected_at_hour]
        zpred = zone_bundle["model"].predict(row[zone_bundle["columns"]])[0]
        zproba = zone_bundle["model"].predict_proba(row[zone_bundle["columns"]])[0]
        zone_prediction = {"zone": int(zpred), "confidence": float(max(zproba))}
        isolation_pipes = ctx.zones["zone_boundary_pipes"].get(int(zpred), [])

        jmodel = junc_bundle["model"]
        jproba = jmodel.predict_proba(row[junc_bundle["columns"]])[0]
        top_idx = np.argsort(jproba)[::-1][:5]
        junction_predictions = [
            {"junction": str(jmodel.classes_[idx]), "confidence": float(jproba[idx])} for idx in top_idx
        ]

    # Impact: integrate the real leak_demand (m3/s) over time. "No action"
    # = leak runs until end of simulated day. "With AI" = valve closes
    # (flow -> 0) right when our detector first flagged it.
    dt_hours = np.diff(hours, prepend=hours[0])
    volume_no_action_m3 = float(np.sum(leak_demand_series * dt_hours) * 3600) if has_leak else 0.0
    if has_leak and detected_at_hour is not None:
        mask = hours < detected_at_hour
        volume_with_ai_m3 = float(np.sum(leak_demand_series[mask] * dt_hours[mask]) * 3600)
    else:
        volume_with_ai_m3 = volume_no_action_m3

    saved_litres = max(0.0, (volume_no_action_m3 - volume_with_ai_m3) * 1000)

    return {
        "ground_truth": {
            "has_leak": has_leak,
            "leak_junction": leak_junction,
            "leak_zone": true_zone,
            "leak_area_m2": leak_area,
            "start_hour": start_hour,
        },
        "detection_timeline": results,
        "detected_at_hour": detected_at_hour,
        "zone_prediction": zone_prediction,
        "junction_predictions": junction_predictions,
        "isolation_pipes": isolation_pipes,
        "impact": {
            "volume_lost_no_action_litres": volume_no_action_m3 * 1000,
            "volume_lost_with_ai_litres": volume_with_ai_m3 * 1000,
            "litres_saved": saved_litres,
        },
        "sensor_ids": ctx.sensors,
    }
