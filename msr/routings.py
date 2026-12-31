"""Construction of the routing pairs (A, B) used by the experiment.

B routes every OD pair on its unique hop-count shortest path (unit link
weights with a small random perturbation). A is built in one of two ways
for every target ratio rho = MLU(A) / MLU(B):

* "ospf": local search on symmetric integer weights; the first accepted
  weight setting with ratio at most rho is used.
* "milp": arbitrary single paths chosen by a MILP that minimises the
  number of OD pairs rerouted with respect to B, subject to every arc
  load being at most rho times the maximum load of B.
"""

import os
import pickle
import time

import numpy as np
import scipy.sparse as sp

from msr import solvers
from msr.network import (
    Network,
    arc_loads,
    k_shortest_paths,
    ospf_local_search,
    shortest_path_routing,
)
from msr.sndlib import network_path, parse_network

PERTURBATION_TRIES = 20


def routing_key(network, seed, atype, rho):
    """Return the file stem of a routing pair."""
    return "%s__s%d__%s__r%g" % (network, seed, atype, rho)


def routing_file(routing_dir, key):
    """Return the path of a stored routing pair."""
    return os.path.join(routing_dir, key + ".pkl")


def min_change_routing(network, ods, demands, paths_b, k, time_limit, eps, capacity):
    """Choose one path per OD pair with the fewest changes from paths_b.

    Candidates are the path in B and the k shortest hop-count paths.
    Every arc load must be at most capacity. Returns (paths, status) with
    paths set to None when the MILP found no feasible solution.
    """
    arc_weights = np.repeat(1.0 + eps, 2)
    candidates = []
    for (source, target), path_b in zip(ods, paths_b):
        alternatives = k_shortest_paths(network, source, target, k, arc_weights)
        options = [list(path_b)]
        options.extend(p for p in alternatives if p != list(path_b))
        candidates.append(options)

    num_vars = sum(len(options) for options in candidates)
    load_rows = []
    load_cols = []
    load_vals = []
    choice_rows = []
    choice_cols = []
    cost = []
    column = 0
    for i, options in enumerate(candidates):
        for position, path in enumerate(options):
            choice_rows.append(i)
            choice_cols.append(column)
            cost.append(0.0 if position == 0 else 1.0)
            for arc in path:
                load_rows.append(arc)
                load_cols.append(column)
                load_vals.append(demands[i])
            column += 1

    load_matrix = sp.csr_matrix(
        (load_vals, (load_rows, load_cols)), shape=(network.num_arcs, num_vars)
    )
    choice_matrix = sp.csr_matrix(
        (np.ones(len(choice_rows)), (choice_rows, choice_cols)), shape=(len(ods), num_vars)
    )
    x, status = solvers.solve_path_selection(
        np.array(cost), load_matrix, capacity, choice_matrix, time_limit
    )
    if x is None:
        return None, status

    paths = []
    column = 0
    for options in candidates:
        paths.append(options[int(np.argmax(x[column : column + len(options)]))])
        column += len(options)
    return paths, status


def _routing_b(network, ods, num_links, rng):
    for _ in range(PERTURBATION_TRIES):
        eps = rng.uniform(0, 1e-3, size=num_links)
        paths, unique = shortest_path_routing(network, np.ones(num_links) + eps, ods)
        if unique:
            return paths, eps
    raise RuntimeError("no perturbation gives unique shortest paths for B")


def build_routings(config, data_dir, routing_dir, network_name, seed, atype):
    """Build and store the routing pairs of one network, seed and A type.

    One file is written per target ratio in config["rhos"]. Existing files
    are kept, so an interrupted run can be resumed. Returns a short
    summary string.
    """
    rhos = config["rhos"]
    outputs = {
        rho: routing_file(routing_dir, routing_key(network_name, seed, atype, rho)) for rho in rhos
    }
    if all(os.path.exists(path) for path in outputs.values()):
        return "skip"

    t0 = time.time()
    nodes, links, demand_map = parse_network(network_path(data_dir, network_name))
    network = Network(nodes, links)
    ods = [(network.index[s], network.index[t]) for (s, t) in demand_map]
    demands = np.array([demand_map[key] for key in demand_map])
    rng = np.random.default_rng(seed)
    num_links = len(network.links)

    paths_b, eps = _routing_b(network, ods, num_links, rng)
    max_load_b = arc_loads(network.num_arcs, paths_b, demands).max()

    messages = []
    if atype == "ospf":
        snapshots = ospf_local_search(
            network,
            ods,
            demands,
            np.ones(num_links, int),
            eps,
            rng,
            config["ospf_evals"],
            config["ospf_wmax"],
        )
        best_ratio = snapshots[-1][0] / max_load_b

    for rho in rhos:
        if os.path.exists(outputs[rho]):
            continue
        info = {"B_unique": True, "rho_target": rho}
        if atype == "ospf":
            info["ospf_best_ratio"] = float(best_ratio)
            pick = next(
                (paths for value, paths in snapshots if value / max_load_b <= rho + 1e-12),
                None,
            )
            info["reached"] = pick is not None
            paths_a = pick
            if pick is None:
                messages.append("rho %g not reached (best %.3f)" % (rho, best_ratio))
        elif atype == "milp":
            paths_a, status = min_change_routing(
                network,
                ods,
                demands,
                paths_b,
                config["k_paths"],
                config["routing_milp_time"],
                eps,
                rho * max_load_b,
            )
            info["A_milp_status"] = status
            info["reached"] = paths_a is not None
            if paths_a is None:
                messages.append("rho %g: MILP %s" % (rho, status))
        else:
            raise ValueError("unknown A type: " + atype)

        if paths_a is not None:
            loads_a = arc_loads(network.num_arcs, paths_a, demands)
            info["MLU_ratio"] = float(loads_a.max() / max_load_b)
            info["n_rerouted"] = int(sum(1 for pa, pb in zip(paths_a, paths_b) if pa != pb))
            messages.append(
                "rho %g: ratio %.3f, %d ODs rerouted" % (rho, info["MLU_ratio"], info["n_rerouted"])
            )
        info["build_time"] = time.time() - t0

        record = {
            "net": network_name,
            "seed": seed,
            "atype": atype,
            "rho": rho,
            "n": network.num_nodes,
            "m": network.num_arcs,
            "nodes": network.nodes,
            "arcs": network.arcs,
            "ods": ods,
            "d": demands,
            "pA": paths_a,
            "pB": paths_b,
            "info": info,
        }
        os.makedirs(routing_dir, exist_ok=True)
        tmp_path = outputs[rho] + ".tmp"
        with open(tmp_path, "wb") as handle:
            pickle.dump(record, handle)
        os.replace(tmp_path, outputs[rho])

    return "%.1fs; %s" % (time.time() - t0, "; ".join(messages))


def load_routing(routing_dir, key):
    """Load a stored routing pair."""
    with open(routing_file(routing_dir, key), "rb") as handle:
        return pickle.load(handle)
