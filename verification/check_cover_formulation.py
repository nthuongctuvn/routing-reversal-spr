#!/usr/bin/env python3
"""Check the per-arc covering formulation of s* against a general integer program.

Usage:
    python verification/check_cover_formulation.py [--instances N] [--seed S]

Each instance is a random connected network with 8 to 14 nodes and about
1.7 links per node. A and B route every ordered OD pair on a shortest
path for two independent random asymmetric arc weights. Nominal demands
and surge bounds are random integers in [0, 11], capacities are 1 and the
margin delta is 0, 1 or 2. B is the routing with the larger nominal MLU.

For every instance the script computes s* in two ways:

* general: for every arc e of A, a mixed-integer program over continuous
  increases 0 <= u_k <= U_k and binary indicators z_k (u_k <= U_k z_k)
  that minimizes sum z_k subject to load_A(e) >= load_B(f) + delta for
  every arc f;
* covering: the formulation of the paper, where only pairs routed over e
  in A are raised to their full bound and pair k covers arc f when its
  B path avoids f.

The script checks that both values agree (including infeasibility) and
prints the number of instances and of instances with a finite s*.
"""

import argparse
import sys

import networkx as nx
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

TOL = 1e-9


def routing_matrix(graph, ods, arc_index, weight):
    """Incidence matrix arcs x OD pairs of the shortest-path routing for weight."""
    matrix = np.zeros((len(arc_index), len(ods)))
    paths = dict(nx.all_pairs_dijkstra_path(graph, weight=weight))
    for k, (s, t) in enumerate(ods):
        nodes = paths[s][t]
        for arc in zip(nodes, nodes[1:]):
            matrix[arc_index[arc], k] = 1
    return matrix


def general_s_star(route_a, route_b, demands, bounds, delta):
    """Minimum support by a mixed-integer program per arc of A."""
    best = np.inf
    uncertain = np.where(bounds > 0)[0]
    loads_a = route_a @ demands
    loads_b = route_b @ demands
    for e in range(route_a.shape[0]):
        coefficients = (route_a[e] - route_b)[:, uncertain]
        rhs = delta + loads_b - loads_a[e]
        upper = bounds[uncertain]
        if (np.maximum(coefficients, 0) @ upper < rhs - TOL).any():
            continue
        useful = np.where(coefficients.max(axis=0) > TOL)[0]
        if len(useful) == 0:
            if (rhs <= TOL).all():
                best = 0
            continue
        coefficients = coefficients[:, useful]
        upper = upper[useful]
        size = len(useful)
        cost = np.r_[np.zeros(size), np.ones(size)]
        constraints = [
            LinearConstraint(np.c_[coefficients, np.zeros_like(coefficients)], rhs - TOL, np.inf),
            LinearConstraint(np.c_[np.eye(size), -np.diag(upper)], -np.inf, 0),
        ]
        result = milp(
            cost,
            integrality=np.r_[np.zeros(size), np.ones(size)],
            bounds=Bounds(0, np.r_[upper, np.ones(size)]),
            constraints=constraints,
        )
        if result.x is not None:
            best = min(best, round(result.fun))
    return best


def covering_s_star(route_a, route_b, demands, bounds, delta):
    """Minimum support by the per-arc covering formulation."""
    best = np.inf
    loads_b = route_b @ demands
    for e in range(route_a.shape[0]):
        pairs = np.where((route_a[e] > 0) & (bounds > 0))[0]
        need = delta + loads_b - route_a[e] @ demands
        cover = ((route_b[:, pairs] == 0) * bounds[pairs]).astype(float)
        if (cover.sum(axis=1) < need - TOL).any():
            continue
        if len(pairs) == 0:
            best = min(best, 0)
            continue
        result = milp(
            np.ones(len(pairs)),
            integrality=np.ones(len(pairs)),
            bounds=Bounds(0, 1),
            constraints=LinearConstraint(cover, need - TOL, np.inf),
        )
        best = min(best, round(result.fun))
    return best


def random_instance(seed):
    """Return (A, B, demands, bounds, delta) or None if the instance is rejected."""
    rng = np.random.default_rng(seed)
    num_nodes = int(rng.integers(8, 15))
    graph = nx.gnm_random_graph(num_nodes, int(1.7 * num_nodes), seed=seed)
    if not nx.is_connected(graph):
        return None
    directed = nx.DiGraph(graph)
    ods = [(s, t) for s in directed for t in directed if s != t]
    arc_index = {arc: i for i, arc in enumerate(directed.edges)}
    for weight in ("wa", "wb"):
        for u, v in directed.edges:
            directed[u][v][weight] = int(rng.integers(1, 20)) + 1e-4 * rng.random()
    route_a = routing_matrix(directed, ods, arc_index, "wa")
    route_b = routing_matrix(directed, ods, arc_index, "wb")
    demands = rng.integers(0, 12, len(ods)).astype(float)
    bounds = rng.integers(0, 12, len(ods)).astype(float)
    delta = float(rng.integers(0, 3))
    mlu_a = (route_a @ demands).max()
    mlu_b = (route_b @ demands).max()
    if mlu_a == mlu_b:
        return None
    if mlu_a > mlu_b:
        route_a, route_b = route_b, route_a
    return route_a, route_b, demands, bounds, delta


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--instances", type=int, default=109, help="number of instances")
    parser.add_argument("--seed", type=int, default=0, help="first random seed")
    args = parser.parse_args()

    checked = 0
    finite = 0
    seed = args.seed
    while checked < args.instances:
        instance = random_instance(seed)
        seed += 1
        if instance is None:
            continue
        general = general_s_star(*instance)
        covering = covering_s_star(*instance)
        assert general == covering, "formulations disagree (seed %d)" % (seed - 1)
        checked += 1
        finite += general < np.inf
    print("instances: %d (seeds %d to %d)" % (checked, args.seed, seed - 1))
    print("instances with a reversal: %d" % finite)
    print("all checks passed: both formulations give the same s*")
    return 0


if __name__ == "__main__":
    sys.exit(main())
