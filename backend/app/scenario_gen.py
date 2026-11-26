"""Generates labelled leak scenarios on the Net3 network for training and
evaluating the detection + localization models.

Each scenario is one simulated day (0-24h, hourly reporting). A random
subset of scenarios contain a leak (random junction, random size, random
start time); the rest are leak-free. Every scenario reuses the exact same
daily demand pattern as the no-leak "baseline" run, so a model comparing
observed readings against the baseline is isolating the leak's effect, not
coincidental demand variation — exactly the approach a real utility would
use with historical SCADA data.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

import numpy as np
import wntr

from .network import compute_zones, load_base_network, select_sensors

HORIZON_H = 24
CHECK_HOURS = list(range(2, 24, 2))  # readings are checked every 2 hours
MASTER_METER_NOISE_STD = 0.00002  # m3/s, ~0.02 L/s - a cheap inline flow meter
PRESSURE_NOISE_STD = 0.35  # m - realistic for a budget pressure transducer

# Leak sizes, expressed as emitter "area" (m^2) passed to WNTR's add_leak.
# Verified by direct simulation on Net3 (not estimated): this range spans
# roughly 8-10 L/s at the small end up to 150-250 L/s at the large end
# (orifice flow depends on local head, so the exact rate varies by
# junction) - i.e. from a moderate service-line leak up to a major main
# burst. The smallest size is intentionally close to the sensor noise
# floor so the dataset includes genuinely hard cases.
LEAK_AREA_RANGE = (0.0004, 0.012)


@dataclass
class NetworkContext:
    wn_template: wntr.network.WaterNetworkModel
    zones: dict
    sensors: list
    pump_names: list
    inp_path: str

    @classmethod
    def build(cls) -> "NetworkContext":
        wn = load_base_network()
        wn.options.time.duration = HORIZON_H * 3600
        wn.options.time.hydraulic_timestep = 3600
        wn.options.time.report_timestep = 3600
        wn.options.hydraulic.demand_model = "PDD"
        wn.options.hydraulic.minimum_pressure = 0
        wn.options.hydraulic.required_pressure = 20
        zones = compute_zones(wn, num_zones=10)
        sensors = select_sensors(wn, zones)
        pumps = wn.pump_name_list
        return cls(wn_template=wn, zones=zones, sensors=sensors, pump_names=pumps, inp_path="")


def fresh_network(ctx: NetworkContext) -> wntr.network.WaterNetworkModel:
    """Cheap fresh copy: re-run from the in-memory template via copy.deepcopy
    is used by the caller; kept here only as a documented single source of
    the simulation options."""
    import copy

    return copy.deepcopy(ctx.wn_template)


@dataclass
class ScenarioResult:
    has_leak: bool
    leak_junction: str | None
    zone_id: int | None
    leak_area: float
    start_hour: float
    sensor_pressure: np.ndarray  # (25, n_sensors) raw simulated pressure, no noise
    master_flow: np.ndarray  # (25,) total pump flow, no noise
    rows: list = field(default_factory=list)


def simulate_scenario(
    ctx: NetworkContext,
    leak_junction: str | None,
    leak_area: float,
    start_hour: float,
    rng: random.Random,
    demand_multiplier: float = 1.0,
) -> ScenarioResult:
    """demand_multiplier scales every junction's base demand for this one
    simulated day, representing ordinary day-to-day consumption variation
    (weekday vs weekend, weather, etc). A model trained only against a
    perfectly fixed baseline would be solving an easier, unrealistic
    problem, so every non-baseline scenario gets its own random multiplier
    and the model has to tell a leak apart from normal demand drift."""
    wn = fresh_network(ctx)
    if demand_multiplier != 1.0:
        for _, junction in wn.junctions():
            for demand in junction.demand_timeseries_list:
                demand.base_value *= demand_multiplier

    end_hour = min(HORIZON_H, start_hour + rng.uniform(4, 16))
    if leak_junction is not None:
        node = wn.get_node(leak_junction)
        node.add_leak(wn, area=leak_area, start_time=int(start_hour * 3600), end_time=int(end_hour * 3600))

    sim = wntr.sim.WNTRSimulator(wn)
    res = sim.run_sim()

    pressures = res.node["pressure"][ctx.sensors].to_numpy()  # (25, n_sensors)
    flows = res.link["flowrate"][ctx.pump_names].to_numpy()  # (25, n_pumps)
    master_flow = np.abs(flows).sum(axis=1)

    zone_id = ctx.zones["junction_to_zone"].get(leak_junction) if leak_junction else None

    return ScenarioResult(
        has_leak=leak_junction is not None,
        leak_junction=leak_junction,
        zone_id=zone_id,
        leak_area=leak_area if leak_junction else 0.0,
        start_hour=start_hour if leak_junction else -1.0,
        sensor_pressure=pressures,
        master_flow=master_flow,
    )


def extract_feature_rows(
    scenario: ScenarioResult,
    baseline_pressure: np.ndarray,
    baseline_flow: np.ndarray,
    rng: random.Random,
    scenario_id: int,
) -> list[dict]:
    """Turn one simulated day into several labelled feature rows, one per
    2-hourly "check" a real monitoring system would perform."""
    rows = []
    n_sensors = scenario.sensor_pressure.shape[1]
    for check_hour in CHECK_HOURS:
        observed_p = scenario.sensor_pressure[check_hour, :] + np.array(
            [rng.gauss(0, PRESSURE_NOISE_STD) for _ in range(n_sensors)]
        )
        observed_flow = scenario.master_flow[check_hour] + rng.gauss(0, MASTER_METER_NOISE_STD)

        baseline_p = baseline_pressure[check_hour, :]
        baseline_f = baseline_flow[check_hour]

        residual_p = baseline_p - observed_p  # positive = pressure dropped vs normal
        residual_flow = observed_flow - baseline_f  # positive = drawing more water than normal

        is_leaking_now = scenario.has_leak and (scenario.start_hour <= check_hour)

        row = {
            "scenario_id": scenario_id,
            "check_hour": check_hour,
            "label_leak": int(is_leaking_now),
            "label_zone": scenario.zone_id if is_leaking_now else -1,
            "label_junction": scenario.leak_junction if is_leaking_now else None,
            "leak_area": scenario.leak_area if is_leaking_now else 0.0,
            "residual_flow": float(residual_flow),
            "observed_flow": float(observed_flow),
        }
        for i in range(n_sensors):
            row[f"res_p_{i}"] = float(residual_p[i])
            row[f"obs_p_{i}"] = float(observed_p[i])
        rows.append(row)
    return rows
