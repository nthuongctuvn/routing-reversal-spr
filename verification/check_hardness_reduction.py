#!/usr/bin/env python3
"""Check the reduction from independent set used for strong NP-hardness.

Usage:
    python verification/check_hardness_reduction.py

The script builds the network of the hardness proof for the triangle C3
and the complete graph K4, each edge subdivided into a path of 11 edges,
for several rational values of beta and delta and for q = alpha(H) and
q = alpha(H) + 1. In total it builds 22 networks. For each network it
checks with exact rational arithmetic that

* the routes of A (weights 10 on group one, 1 on group two) and of B
  (weights 1 and 10) are the unique shortest paths;
* every nominal demand is at least 1, the instance is uncongested over
  the whole box and A has the lower nominal MLU;

and then computes s* with the per-arc covering formulation (one integer
program per arc, solved with HiGHS) and checks that s* = q' when
alpha(H) >= q and s* = q' + 1 otherwise, where q' = q + n_0.
"""

import itertools
import math
import sys
from fractions import Fraction

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from graphs import symmetric_adjacency, unique_shortest_path

SUBDIVISION_LENGTH = 11
GRAPHS = [
    ("C3", [(0, 1), (1, 2), (0, 2)], 3),
    ("K4", list(itertools.combinations(range(4), 2)), 4),
]
PARAMETERS = {
    "C3": [
        ("1/10", "0"),
        ("1", "0"),
        ("1/10", "1/100"),
        ("1/10", "1/20"),
        ("1/10", "2/25"),
        ("1", "1/4"),
        ("2", "1/2"),
    ],
    "K4": [("1/10", "0"), ("1/10", "1/100"), ("1/10", "1/20"), ("1", "1/4")],
}
GROUP_ONE = 1
GROUP_TWO = 2


def subdivide(edges, num_nodes):
    """Replace every edge by a path with SUBDIVISION_LENGTH edges."""
    result = []
    next_node = num_nodes
    for a, b in edges:
        inner = list(range(next_node, next_node + SUBDIVISION_LENGTH - 1))
        next_node += SUBDIVISION_LENGTH - 1
        nodes = [a] + inner + [b]
        result.extend(zip(nodes, nodes[1:]))
    return result, next_node


def independence_number(edges, num_nodes):
    incidence = np.zeros((len(edges), num_nodes))
    for row, (a, b) in enumerate(edges):
        incidence[row, [a, b]] = 1
    result = milp(
        -np.ones(num_nodes),
        constraints=LinearConstraint(incidence, ub=1),
        integrality=np.ones(num_nodes),
        bounds=Bounds(0, 1),
    )
    return round(-result.fun)


def build_links(edges, num_nodes, num_total):
    """Return {link: group} for the network of the reduction."""
    incident = [[i for i, e in enumerate(edges) if v in e] for v in range(num_nodes)]
    links = {}
    for i in range(len(edges)):
        links[(("l", i), ("r", i))] = GROUP_ONE
        for p in (0, 1):
            links[(("x", i, p), ("l", i))] = GROUP_ONE
            links[(("r", i), ("y", i, p))] = GROUP_ONE
            links[(("x", i, p), ("z", i, p))] = GROUP_TWO
            links[(("z", i, p), ("y", i, p))] = GROUP_TWO
    for v in range(num_nodes):
        order = incident[v]
        links[(("s", v), ("l", order[0]))] = GROUP_ONE
        links[(("r", order[-1]), ("t", v))] = GROUP_ONE
        for first, second in zip(order, order[1:]):
            links[(("r", first), ("l", second))] = GROUP_ONE
    for j in range(num_total):
        links[(("s", j), "a")] = GROUP_TWO
        links[("b", ("t", j))] = GROUP_TWO
    for j in range(num_nodes, num_total):
        links[(("s", j), ("t", j))] = GROUP_ONE
    links[("a", "b")] = GROUP_TWO
    return links


def loads(paths, demands):
    total = {}
    for path, value in zip(paths, demands):
        for arc in path:
            total[arc] = total.get(arc, 0) + value
    return total


def exact_s_star(paths_a, paths_b, nominal, beta, delta, capacity):
    """Compute s* with one covering integer program per arc of A."""
    load_a = loads(paths_a, nominal)
    load_b = loads(paths_b, nominal)
    top_b = max(load_b.values())
    best = None
    for arc in load_a:
        pairs = [j for j, path in enumerate(paths_a) if arc in path]
        if load_a[arc] + beta * len(pairs) < top_b + capacity * delta:
            continue
        rows = [f for f in load_b if load_b[f] - load_a[arc] + capacity * delta > 0]
        need = [math.ceil((load_b[f] - load_a[arc] + capacity * delta) / beta) for f in rows]
        b_sets = [set(paths_b[j]) for j in pairs]
        avoid = np.array([[f not in s for s in b_sets] for f in rows], float)
        if (avoid.sum(axis=1) < np.array(need)).any():
            continue
        result = milp(
            np.ones(len(pairs)),
            constraints=LinearConstraint(avoid, lb=np.array(need, float)),
            integrality=np.ones(len(pairs)),
            bounds=Bounds(0, 1),
        )
        assert result.status == 0, "covering program not solved"
        value = round(result.fun)
        best = value if best is None else min(best, value)
    return best


def check_network(edges, num_nodes, q, beta, delta):
    sigma = beta - delta * (1 + beta)
    assert sigma > 0
    nu = math.ceil(max(2 * beta, delta * (5 * beta + 2) / sigma))
    padding = nu * num_nodes
    num_total = num_nodes + padding
    q_prime = q + padding
    capacity = num_total * (1 + beta) + 4 * beta + 1
    assert delta * capacity < beta * (q_prime - 1)
    background = num_total - 2 - delta * capacity + beta * (q_prime - 1)

    links = build_links(edges, num_nodes, num_total)
    adjacency_a = symmetric_adjacency(links, lambda link: 10 if links[link] == GROUP_ONE else 1)
    adjacency_b = symmetric_adjacency(links, lambda link: 1 if links[link] == GROUP_ONE else 10)

    ods = [(("s", v), ("t", v), Fraction(1)) for v in range(num_total)]
    ods += [(("x", i, p), ("y", i, p), background / 2) for i in range(len(edges)) for p in (0, 1)]
    paths_a = []
    paths_b = []
    for source, target, _ in ods:
        paths_a.append(unique_shortest_path(adjacency_a, source, target))
        paths_b.append(unique_shortest_path(adjacency_b, source, target))

    nominal = [demand for _, _, demand in ods]
    assert min(nominal) >= 1
    top = [demand + beta for demand in nominal]
    assert max(loads(paths_a, top).values()) < capacity
    assert max(loads(paths_b, top).values()) < capacity
    gap = (max(loads(paths_b, nominal).values()) - max(loads(paths_a, nominal).values())) / capacity
    assert gap > 0

    s_star = exact_s_star(paths_a, paths_b, nominal, beta, delta, capacity)
    return s_star, q_prime, num_total, float(gap)


def main():
    count = 0
    for name, base_edges, base_nodes in GRAPHS:
        edges, num_nodes = subdivide(base_edges, base_nodes)
        alpha = independence_number(edges, num_nodes)
        for beta_text, delta_text in PARAMETERS[name]:
            beta = Fraction(beta_text)
            delta = Fraction(delta_text)
            for q in (alpha, alpha + 1):
                s_star, q_prime, num_total, gap = check_network(edges, num_nodes, q, beta, delta)
                expected = q_prime if alpha >= q else q_prime + 1
                assert s_star == expected, "s* does not match the reduction"
                count += 1
                print(
                    "%s beta=%s delta=%s q=%d N=%d g=%.5f s*=%d q'=%d"
                    % (name, beta_text, delta_text, q, num_total, gap, s_star, q_prime)
                )
    print("all checks passed: %d networks" % count)
    return 0


if __name__ == "__main__":
    sys.exit(main())
