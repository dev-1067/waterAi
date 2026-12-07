"""Sensor layouts and feature building, shared by training and serving (no skew)."""
from __future__ import annotations

import numpy as np

from .hydraulics import FLOW_NOISE_ABS, FLOW_NOISE_REL, PRESSURE_NOISE, Net

# name -> (pressure loggers per zone, district flow meters fitted?)
LAYOUTS = {
    "P10": (1, False),
    "P20": (2, False),
    "P10+DMA": (1, True),
    "P20+DMA": (2, True),
    "P30+DMA": (3, True),
}


class Layout:
    def __init__(self, net: Net, name: str) -> None:
        per_zone, dma = LAYOUTS[name]
        self.name, self.dma = name, dma
        wn = net.wn
        import networkx as nx
        g = nx.Graph()
        for _, link in wn.links():
            g.add_edge(link.start_node_name, link.end_node_name)
        idx = {j: i for i, j in enumerate(net.junctions)}
        sensors: list[str] = []
        for z in range(10):
            members = [m for m in net.zones["zone_junctions"][z]]
            chosen = [max(members, key=lambda n: (g.degree[n], n))]      # busiest node first
            while len(chosen) < min(per_zone, len(members)):             # then the farthest one
                dist = {m: min(nx.shortest_path_length(g, m, c) for c in chosen) for m in members}
                chosen.append(max(members, key=lambda m: (dist[m], g.degree[m], m)))
            sensors += chosen
        self.sensors = sensors
        self.p_idx = np.array([idx[s] for s in sensors])

        zone = net.zones["junction_to_zone"]
        meters, signs = [], []
        for li, lname in enumerate(net.links):
            link = wn.get_link(lname)
            a, b = zone.get(link.start_node_name, -1), zone.get(link.end_node_name, -1)
            is_pump = link.link_type == "Pump"
            if (dma and a != b) or (not dma and is_pump):
                meters.append(li)
                row = np.zeros(10, np.float32)       # +1: positive flow enters the zone
                if a != b:
                    if b >= 0:
                        row[b] += 1
                    if a >= 0:
                        row[a] -= 1
                signs.append(row)
        self.meters = [net.links[i] for i in meters]
        self.q_idx = np.array(meters)
        self.balance = np.stack(signs, axis=1)       # [zones, meters]

    # ------------------------------------------------------------------
    def observe(self, P, Q, rng, noise=1.0):
        """Add instrument noise to true values. P [..., junctions], Q [..., links]."""
        p = P[..., self.p_idx] + rng.normal(0, PRESSURE_NOISE * noise, P.shape[:-1] + (len(self.p_idx),))
        q = Q[..., self.q_idx]
        q = q + rng.normal(0, 1, q.shape) * (FLOW_NOISE_ABS + FLOW_NOISE_REL * np.abs(q)) * noise
        return p.astype(np.float32), q.astype(np.float32)

    def features(self, p_obs, q_obs, base_p, base_q):
        """p_obs/q_obs [days, checks, n]; base_p/base_q [checks, all] (nominal day)."""
        rp = p_obs - base_p[:, self.p_idx]
        bq = base_q[:, self.q_idx]
        rq = (q_obs - bq) * 100.0
        blocks = [rp, rp - rp.mean(-1, keepdims=True), rq]
        if self.dma:
            got = q_obs @ self.balance.T                      # net inflow of every zone
            want = bq @ self.balance.T
            res = got - want
            big = np.abs(want) > 0.02
            ratio = np.where(big, res / np.where(big, want, 1.0), np.nan)
            k = np.nanmedian(ratio, axis=-1, keepdims=True)    # today's network-wide demand factor
            adj = res - np.nan_to_num(k) * want                # what demand alone cannot explain
            blocks += [res * 100.0, adj * 100.0, np.nan_to_num(k) * 10.0]
        x = np.concatenate(blocks, axis=-1).astype(np.float32)
        # Evidence builds up: also give the model the average of the last three checks.
        roll = x.copy()
        count = np.ones((x.shape[1], 1), np.float32)
        for lag in (1, 2):
            roll[:, lag:] += x[:, :-lag]
            count[lag:] += 1
        return np.concatenate([x, roll / count], axis=-1)
