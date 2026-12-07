"""Run a simulated day through the sensors and the trained network, then plan the response."""
from __future__ import annotations

import json
import threading
from pathlib import Path

import networkx as nx
import numpy as np

from .features import Layout
from .hydraulics import CHECK_HOURS, LEAK_AREA_RANGE, Net
from .nn import Net as Model

MODELS = Path(__file__).resolve().parent.parent / "models"


class Service:
    def __init__(self) -> None:
        self.net = Net()
        self.base_p, self.base_q = (a[CHECK_HOURS] for a in self.net.readings(self.net.run()))
        self.metrics = json.loads((MODELS / "metrics.json").read_text())
        self._layouts: dict[str, tuple[Layout, Model]] = {}
        self._lock = threading.Lock()
        self._critical: list[dict] | None = None
        wn = self.net.wn
        self.sources = [n for n in wn.tank_name_list + wn.reservoir_name_list]
        self.demand = {n: sum(abs(d.base_value) for d in j.demand_timeseries_list) for n, j in wn.junctions()}
        path = MODELS / "baselines.json"
        self.baselines = json.loads(path.read_text()) if path.exists() else {}
        self.zone_centres = {z: tuple(np.mean([wn.get_node(j).coordinates for j in members], axis=0).tolist())
                             for z, members in self.net.zones["zone_junctions"].items()}

    def model_path(self, layout: str) -> Path:
        return MODELS / f"{layout.replace('+', '_')}.npz"

    def layout(self, name: str) -> tuple[Layout, Model]:
        if name not in self.metrics:
            name = "P20+DMA"
        with self._lock:
            if name not in self._layouts:
                self._layouts[name] = (Layout(self.net, name), Model(self.model_path(name)))
            return self._layouts[name]

    # ---------------------------------------------------------------- map
    def topology(self, layout: str) -> dict:
        lay, _ = self.layout(layout)
        wn, zone = self.net.wn, self.net.zones["junction_to_zone"]
        nodes = [{"id": n, "type": node.node_type, "x": node.coordinates[0], "y": node.coordinates[1],
                  "zone": zone.get(n, -1), "sensor": n in lay.sensors, "demand": round(self.demand.get(n, 0) * 1000, 2)}
                 for n, node in wn.nodes()]
        links = [{"id": n, "type": l.link_type, "from": l.start_node_name, "to": l.end_node_name,
                  "meter": n in lay.meters, "length": round(getattr(l, "length", 0)),
                  "diameter_mm": round(getattr(l, "diameter", 0) * 1000)} for n, l in wn.links()]
        total = sum(self.demand.values())
        zones = [{"id": z, "junctions": len(m), "demand_share": sum(self.demand[j] for j in m) / total,
                  "loggers": [s for s in lay.sensors if zone[s] == z],
                  "valves": self.zone_valves(z), "cut_off": len(self.cut_off(self.zone_valves(z)))} for z, m in self.net.zones["zone_junctions"].items()]
        return {"nodes": nodes, "links": links, "zones": zones, "layout": lay.name,
                "loggers": lay.sensors, "meters": lay.meters}

    def zone_valves(self, z: int) -> list[str]:
        zone = self.net.zones["junction_to_zone"]
        return [n for n, l in self.net.wn.links()
                if (zone.get(l.start_node_name) == z) != (zone.get(l.end_node_name) == z)]

    # ----------------------------------------------------------- evidence
    def zone_excess(self, lay: Layout, q_obs: np.ndarray) -> np.ndarray | None:
        """Extra inflow of every zone, in L/s, that city-wide demand cannot explain. [checks, zones]"""
        if not lay.dma:
            return None
        got = q_obs @ lay.balance.T
        want = self.base_q[:, lay.q_idx] @ lay.balance.T
        res = got - want
        big = np.abs(want) > 0.02
        ratio = np.where(big, res / np.where(big, want, 1.0), np.nan)
        k = np.nan_to_num(np.nanmedian(ratio, axis=-1, keepdims=True))
        return (res - k * want) * 1000

    def criticality(self) -> list[dict]:
        """What each pipe or pump takes down with it if it has to be shut."""
        if self._critical is None:
            total = sum(self.demand.values())
            zone = self.net.zones["junction_to_zone"]
            rows = []
            for name, link in self.net.wn.links():
                lost = self.cut_off([name])
                rows.append({"id": name, "type": link.link_type, "from": link.start_node_name, "to": link.end_node_name,
                             "zone": zone.get(link.start_node_name, zone.get(link.end_node_name, -1)),
                             "length": round(getattr(link, "length", 0)),
                             "diameter_mm": round(getattr(link, "diameter", 0) * 1000),
                             "cut_off": len(lost), "demand_share": sum(self.demand[j] for j in lost) / total})
            rows.sort(key=lambda r: (-r["demand_share"], -r["cut_off"], -r["diameter_mm"]))
            self._critical = rows
        return self._critical

    # ---------------------------------------------------------- response
    def cut_off(self, closed: list[str]) -> list[str]:
        """Junctions with no remaining path to any tank or reservoir."""
        g = nx.Graph()
        g.add_nodes_from(self.net.wn.node_name_list)
        for n, l in self.net.wn.links():
            if n not in closed:
                g.add_edge(l.start_node_name, l.end_node_name)
        fed = set()
        for s in self.sources:
            fed |= nx.node_connected_component(g, s)
        return [j for j in self.net.junctions if j not in fed]

    def plan(self, kind: str, valves: list[str], leak: str | None, area: float, start: float,
             seed: int, close_h: int, no_action_m3: float) -> dict:
        lost = self.cut_off(valves)
        cut_set = set(lost)
        # Water still escaping after the valves close, from a real re-simulation.
        after_m3, method = None, "re-simulated"
        if leak is not None and close_h < 24:
            if leak in cut_set:
                after_m3 = self._volume(self.net.run(leak, area, start, seed), leak, upto=close_h)
                method = "leak point cut off from supply"
            else:
                try:
                    res = self.net.run(leak, area, start, seed, closed=valves, close_h=close_h)
                    after_m3 = self._volume(res, leak)
                except Exception:
                    after_m3 = None
        if after_m3 is None:
            after_m3, method = no_action_m3, "no saving could be verified"
        total = sum(self.demand.values())
        return {"kind": kind, "valves": valves, "cut_off": lost, "cut_off_count": len(lost),
                "demand_cut_share": sum(self.demand[j] for j in lost) / total,
                "contains_leak": leak in cut_set if leak else None,
                "lost_litres": after_m3 * 1000,
                "saved_litres": max(0.0, no_action_m3 - after_m3) * 1000, "method": method}

    def _volume(self, res, leak: str, upto: int = 24) -> float:
        series = res.node["leak_demand"][leak]
        return float(sum(series.get(h * 3600, 0.0) for h in range(upto)) * 3600)

    # --------------------------------------------------------------- day
    def run(self, layout: str, leak: str | None, area: float | None, start: float | None,
            seed: int, noise: float = 1.0, dead_logger: str | None = None, delay_h: float = 0.0) -> dict:
        lay, model = self.layout(layout)
        rng = np.random.default_rng(seed)
        if leak == "random":
            leak = str(rng.choice(self.net.junctions))
        if leak is not None:
            if leak not in self.net.junctions:
                raise ValueError("Unknown junction")
            area = float(area if area is not None else rng.uniform(*LEAK_AREA_RANGE))
            start = float(start if start is not None else rng.uniform(1, 12))
        else:
            area, start = 0.0, 0.0
        res = self.net.run(leak, area, start, demand_seed=seed)
        P, Q = (a[CHECK_HOURS] for a in self.net.readings(res))
        p, q = lay.observe(P[None], Q[None], rng, noise)
        if dead_logger and dead_logger in lay.sensors:
            k = lay.sensors.index(dead_logger)
            p[:, :, k] = self.base_p[:, lay.p_idx[k]]
        x = lay.features(p, q, self.base_p, self.base_q)[0]
        prob, zprob, jprob = model(x)
        thr = self.metrics[lay.name]["threshold"]
        excess = self.zone_excess(lay, q[0])

        timeline, alarm = [], None
        for i, hour in enumerate(CHECK_HOURS):
            flagged = bool(prob[i] >= thr)
            confirmed = flagged and i > 0 and bool(prob[i - 1] >= thr)
            if confirmed and alarm is None:
                alarm = i
            drop = self.base_p[i, lay.p_idx] - p[0, i]
            timeline.append({"hour": hour, "probability": float(prob[i]), "flagged": flagged, "confirmed": confirmed,
                             "leaking": bool(leak and start <= hour), "pressure_drop": [round(float(v), 2) for v in drop],
                             "zone_probs": [round(float(v), 4) for v in zprob[i]],
                             "zone_excess": None if excess is None else [round(float(v), 1) for v in excess[i]]})
        leak_total = self._volume(res, leak) if leak else 0.0
        out = {"layout": lay.name, "seed": seed, "threshold": thr, "loggers": lay.sensors, "timeline": timeline,
               "truth": {"leak": leak, "zone": self.net.zones["junction_to_zone"].get(leak) if leak else None,
                         "area_m2": area, "start_hour": start, "flow_lps": None},
               "alarm": None, "no_action_litres": leak_total * 1000}
        if leak:
            flows = res.node["leak_demand"][leak]
            active = flows[flows > 0]
            out["truth"]["flow_lps"] = float(active.mean() * 1000) if len(active) else 0.0
        if alarm is None:
            return out

        zp, jp = zprob[alarm], jprob[alarm]
        zone = int(zp.argmax())
        in_zone = [i for i, z in enumerate(self.net.zone_of) if z == zone]
        ranked = sorted(in_zone, key=lambda i: -jp[i])[:5]
        weight = float(sum(jp[i] for i in in_zone)) or 1.0
        suspects = [{"junction": self.net.junctions[i], "confidence": float(jp[i] / weight)} for i in ranked]
        close_h = int(min(24, np.ceil(CHECK_HOURS[alarm] + delay_h)))
        top = suspects[0]["junction"]
        local = [n for n, l in self.net.wn.links() if top in (l.start_node_name, l.end_node_name)]
        plans = [self.plan("zone", self.zone_valves(zone), leak, area, start, seed, close_h, leak_total),
                 self.plan("pinpoint", local, leak, area, start, seed, close_h, leak_total)]
        flow, drops = None, self.base_p[alarm, lay.p_idx] - p[0, alarm]
        if excess is not None:
            flow = max(0.0, float(excess[max(0, alarm - 1): alarm + 1, zone].mean()))
        worst = [{"junction": lay.sensors[i], "drop_m": round(float(drops[i]), 2)} for i in np.argsort(-drops)[:3]]
        priority = "P2" if flow is None else "P1" if flow >= 60 else "P2" if flow >= 25 else "P3"
        out["alarm"] = {"flow_lps": flow, "priority": priority, "loggers_down": worst, "hour": CHECK_HOURS[alarm], "probability": float(prob[alarm]), "zone": zone,
                        "confidence": float(zp[zone]), "close_hour": close_h,
                        "zone_ranking": [{"zone": int(z), "p": float(zp[z])} for z in np.argsort(-zp)[:3]],
                        "suspects": suspects, "plans": plans,
                        "false_alarm": leak is None or start > CHECK_HOURS[alarm]}
        return out
