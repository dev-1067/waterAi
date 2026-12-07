"""EPANET Net3 hydraulics shared by dataset generation and the live API."""
from __future__ import annotations

import logging
import pickle
import warnings

import numpy as np
import wntr

from .network import compute_zones, load_base_network

HORIZON_H = 24
CHECK_HOURS = list(range(2, 24, 2))          # a reading every 2 hours
LEAK_AREA_RANGE = (0.0002, 0.012)            # m2, about 4 L/s up to a main burst
PRESSURE_NOISE = 0.35                        # m, budget pressure logger
FLOW_NOISE_ABS, FLOW_NOISE_REL = 0.0005, 0.01  # m3/s + 1 % of reading

logging.getLogger("wntr").setLevel(logging.ERROR)
warnings.filterwarnings("ignore", module="wntr")


class Net:
    def __init__(self) -> None:
        wn = load_base_network()
        wn.options.time.duration = HORIZON_H * 3600
        wn.options.time.hydraulic_timestep = 3600
        wn.options.time.report_timestep = 3600
        wn.options.hydraulic.demand_model = "PDD"
        wn.options.hydraulic.minimum_pressure = 0
        wn.options.hydraulic.required_pressure = 20
        self.wn = wn
        self._blob = pickle.dumps(wn)
        self.zones = compute_zones(wn)
        self.junctions = list(wn.junction_name_list)
        self.links = list(wn.link_name_list)
        self.zone_of = np.array([self.zones["junction_to_zone"][j] for j in self.junctions])

    def fresh(self) -> wntr.network.WaterNetworkModel:
        return pickle.loads(self._blob)

    def run(self, leak: str | None = None, area: float = 0.0, start_h: float = 0.0,
            demand_seed: int | None = None, closed: list[str] | None = None,
            close_h: int | None = None, wildness: float = 1.0):
        """Simulate one day. demand_seed=None is the nominal (expected) day."""
        wn = self.fresh()
        if demand_seed is not None:
            rng = np.random.default_rng(demand_seed)
            day = rng.uniform(0.85, 1.15)                 # weather / weekday swing
            zone_day = rng.lognormal(0.0, 0.08 * wildness, 10)       # neighbourhoods swing on their own
            for name, j in wn.junctions():
                own = float(rng.lognormal(0.0, 0.15 * wildness))     # each street differs
                own *= float(zone_day[self.zones['junction_to_zone'][name]])
                for d in j.demand_timeseries_list:
                    d.base_value *= day * own
        if leak is not None:
            wn.get_node(leak).add_leak(wn, area=area, start_time=int(start_h * 3600))
        if closed and close_h is not None:
            from wntr.network.controls import Control, ControlAction, SimTimeCondition
            for name in closed:
                link = wn.get_link(name)
                act = ControlAction(link, "status", wntr.network.LinkStatus.Closed)
                wn.add_control(f"iso_{name}", Control(SimTimeCondition(wn, ">=", close_h * 3600), act))
        return wntr.sim.WNTRSimulator(wn).run_sim()

    def readings(self, res):
        """(pressure [25, junctions], flow [25, links]) as float32 arrays."""
        p = res.node["pressure"].reindex(columns=self.junctions)
        q = res.link["flowrate"].reindex(columns=self.links)
        p = p.reindex(range(0, 24 * 3600 + 1, 3600)).ffill()
        q = q.reindex(range(0, 24 * 3600 + 1, 3600)).ffill()
        return p.to_numpy(np.float32), q.to_numpy(np.float32)
