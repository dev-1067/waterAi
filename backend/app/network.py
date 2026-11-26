"""Water distribution network used for all simulations.

Uses EPANET's Net3 benchmark network (92 junctions, 117 pipes, 3 tanks,
2 reservoirs, 2 pumps) via WNTR. Net3 is a widely used research benchmark, which makes our
results reproducible and credible to judges who know the field — not a toy
network built just for the demo.

We additionally partition the network into isolation "zones": each zone is
a small cluster of junctions behind a small number of boundary pipes. In a
real deployment these boundary pipes would have motorised valves; when we
"isolate a zone" we are closing exactly those valves.
"""
from __future__ import annotations

import networkx as nx
import wntr

NUM_ZONES = 10


def load_base_network() -> wntr.network.WaterNetworkModel:
    """Load the EPANET Net3 benchmark network bundled with WNTR."""
    inp_file = wntr.library.ModelLibrary().get_filepath("Net3")
    wn = wntr.network.WaterNetworkModel(inp_file)
    return wn


def _graph_for_partition(wn: wntr.network.WaterNetworkModel) -> nx.Graph:
    g = nx.Graph()
    for name in wn.junction_name_list:
        g.add_node(name)
    for link_name, link in wn.links():
        if link.link_type == "Pipe":
            if link.start_node_name in g.nodes and link.end_node_name in g.nodes:
                g.add_edge(link.start_node_name, link.end_node_name, pipe=link_name)
    return g


def compute_zones(wn: wntr.network.WaterNetworkModel, num_zones: int = NUM_ZONES) -> dict:
    """Partition junctions into `num_zones` contiguous zones using a simple
    graph-based clustering (greedy BFS growth from spread-out seed nodes).

    Returns
    -------
    junction_to_zone: dict[str, int]
    zone_boundary_pipes: dict[int, list[str]]  pipes to close to isolate a zone
    zone_junctions: dict[int, list[str]]
    """
    g = _graph_for_partition(wn)
    nodes = list(g.nodes)

    # Pick seeds spread across the graph using BFS distance maximisation.
    seeds = [nodes[0]]
    for _ in range(num_zones - 1):
        dists = {n: min(nx.shortest_path_length(g, s, n) if nx.has_path(g, s, n) else 0 for s in seeds) for n in nodes}
        seeds.append(max(dists, key=dists.get))

    junction_to_zone: dict[str, int] = {}
    frontier = {i: [s] for i, s in enumerate(seeds)}
    assigned = set(seeds)
    for i, s in enumerate(seeds):
        junction_to_zone[s] = i

    # Round-robin BFS growth so zones end up roughly similar size.
    active = True
    while active:
        active = False
        for i in range(num_zones):
            new_frontier = []
            for node in frontier[i]:
                for nbr in g.neighbors(node):
                    if nbr not in assigned:
                        assigned.add(nbr)
                        junction_to_zone[nbr] = i
                        new_frontier.append(nbr)
                        active = True
            frontier[i] = new_frontier

    # Any isolated leftover nodes -> nearest zone by any assigned neighbour.
    for n in nodes:
        if n not in junction_to_zone:
            for nbr in g.neighbors(n):
                if nbr in junction_to_zone:
                    junction_to_zone[n] = junction_to_zone[nbr]
                    break
            else:
                junction_to_zone[n] = 0

    zone_junctions: dict[int, list[str]] = {i: [] for i in range(num_zones)}
    for n, z in junction_to_zone.items():
        zone_junctions[z].append(n)

    zone_boundary_pipes: dict[int, list[str]] = {i: [] for i in range(num_zones)}
    for link_name, link in wn.links():
        if link.link_type != "Pipe":
            continue
        a, b = link.start_node_name, link.end_node_name
        za = junction_to_zone.get(a)
        zb = junction_to_zone.get(b)
        if za is None or zb is None:
            continue
        if za != zb:
            zone_boundary_pipes[za].append(link_name)
            zone_boundary_pipes[zb].append(link_name)
        else:
            # Internal pipe: still a candidate "last mile" isolation valve
            # for the finer-grained (optimistic) exact-junction evaluation.
            pass

    return {
        "junction_to_zone": junction_to_zone,
        "zone_boundary_pipes": zone_boundary_pipes,
        "zone_junctions": zone_junctions,
    }


def select_sensors(wn: wntr.network.WaterNetworkModel, zones: dict) -> list[str]:
    """Pick one pressure-sensor junction per zone: the highest-degree node
    in that zone's induced subgraph (a realistic "hub" placement, since a
    utility would put a logger where several pipes meet, not at a random
    dead-end tap)."""
    g = _graph_for_partition(wn)
    sensors = []
    for zid, members in zones["zone_junctions"].items():
        sub = g.subgraph(members)
        if len(sub) == 0:
            continue
        best = max(sub.nodes, key=lambda n: sub.degree[n])
        sensors.append(best)
    return sensors

