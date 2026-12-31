#!/usr/bin/env python3
"""Check the structural lemmas on unique shortest paths with symmetric weights.

Usage:
    python verification/check_shortest_path_lemmas.py [--networks N] [--seed S]

For random networks with 8 to 44 nodes and random symmetric integer
weights (resampled until all shortest paths are unique), the script takes
B_k as the arc set of the shortest path of every ordered OD pair k and
checks:

* Contiguity: the common arcs of B_k and B_l form a contiguous segment
  of B_k and appear in the same order on both paths.
* Strong Helly number 3: every subfamily contains at most three paths
  whose intersection equals the intersection of the subfamily.
* Trace degree 2: a set M of m arcs has at most m^2 + 1 traces B_k & M,
  and a set of n pairs has at most n(2n - 1) + 1 traces on the arcs.

It also checks the three-path example of the paper, in which three paths
are needed, so the bound 3 is attained.

The script stops with an AssertionError at the first violation.
"""

import argparse
import itertools
import sys

import numpy as np

from graphs import dijkstra, symmetric_adjacency, unique_shortest_path

TESTS_PER_NETWORK = 20
PAIR_TESTS_PER_NETWORK = 200
MAX_SUBFAMILY = 40
MAX_TRACE_SET = 16


def random_links(rng, num_nodes, extra_links):
    links = set()
    for v in range(1, num_nodes):
        links.add((int(rng.integers(max(0, v - 6), v)), v))
    while len(links) < num_nodes - 1 + extra_links:
        a, b = sorted(int(x) for x in rng.integers(0, num_nodes, 2))
        if a != b:
            links.add((a, b))
    return sorted(links)


def all_shortest_paths(rng, num_nodes, links):
    """Return the arc lists of all OD shortest paths, resampling weights until unique."""
    while True:
        weights = {link: int(rng.integers(1, 10**9)) for link in links}
        adjacency = symmetric_adjacency(links, weights.get)
        paths = []
        unique = True
        for source in range(num_nodes):
            _, predecessor, count = dijkstra(adjacency, source)
            if max(count.values()) > 1:
                unique = False
                break
            for target in range(num_nodes):
                if target == source:
                    continue
                arcs = []
                node = target
                while node != source:
                    arcs.append((predecessor[node], node))
                    node = predecessor[node]
                paths.append(arcs[::-1])
        if unique:
            return paths


def check_contiguity(path_k, path_l):
    position_k = {arc: i for i, arc in enumerate(path_k)}
    position_l = {arc: i for i, arc in enumerate(path_l)}
    common = [arc for arc in path_k if arc in position_l]
    if not common:
        return
    on_k = [position_k[arc] for arc in common]
    on_l = [position_l[arc] for arc in common]
    assert on_k[-1] - on_k[0] == len(common) - 1, "common arcs not contiguous on B_k"
    assert all(x < y for x, y in zip(on_l, on_l[1:])), "common arcs in a different order"
    assert on_l[-1] - on_l[0] == len(common) - 1, "common arcs not contiguous on B_l"


def intersection(masks):
    result = masks[0]
    for mask in masks[1:]:
        result &= mask
    return result


def check_helly(masks, subfamily):
    target = intersection([masks[k] for k in subfamily])
    for size in (1, 2, 3):
        for chosen in itertools.combinations(subfamily, size):
            if intersection([masks[k] for k in chosen]) == target:
                return size
    raise AssertionError("no subfamily of at most three paths has the same intersection")


def check_three_path_example():
    """Unique shortest paths in which any two share an arc but all three share none."""
    weights = {
        ("l12", "r12"): 1,
        ("l13", "r13"): 1,
        ("l23", "r23"): 1,
        ("r12", "l13"): 2,
        ("r12", "l23"): 1,
        ("r23", "l13"): 1,
        ("s1", "l12"): 1,
        ("r13", "t1"): 1,
        ("s2", "l12"): 1,
        ("r23", "t2"): 1,
        ("s3", "l23"): 1,
        ("r13", "t3"): 1,
    }
    adjacency = symmetric_adjacency(weights, weights.get)
    expected = {
        ("s1", "t1"): ["s1", "l12", "r12", "l13", "r13", "t1"],
        ("s2", "t2"): ["s2", "l12", "r12", "l23", "r23", "t2"],
        ("s3", "t3"): ["s3", "l23", "r23", "l13", "r13", "t3"],
    }
    paths = []
    for (source, target), nodes in expected.items():
        arcs = unique_shortest_path(adjacency, source, target)
        assert arcs == list(zip(nodes, nodes[1:])), "unexpected shortest path"
        paths.append(set(arcs))
    for first, second in itertools.combinations(paths, 2):
        assert first & second, "two paths share no arc"
    assert not (paths[0] & paths[1] & paths[2]), "all three paths share an arc"


def check_network(rng, stats):
    num_nodes = int(rng.integers(8, 45))
    links = random_links(rng, num_nodes, int(rng.integers(2, 2 * num_nodes)))
    paths = all_shortest_paths(rng, num_nodes, links)
    arcs = sorted({arc for path in paths for arc in path})
    arc_index = {arc: i for i, arc in enumerate(arcs)}
    masks = [sum(1 << arc_index[arc] for arc in path) for path in paths]

    for _ in range(PAIR_TESTS_PER_NETWORK):
        first, second = rng.choice(len(paths), 2, replace=False)
        check_contiguity(paths[first], paths[second])
        stats["contiguity"] += 1

    for test in range(TESTS_PER_NETWORK):
        if test % 2 == 0:
            size = int(rng.integers(2, min(MAX_SUBFAMILY, len(paths)) + 1))
            subfamily = list(rng.choice(len(paths), size, replace=False))
        else:
            shared = int(rng.integers(len(arcs)))
            through = [k for k, mask in enumerate(masks) if mask >> shared & 1]
            size = int(rng.integers(1, min(MAX_SUBFAMILY, len(through)) + 1))
            subfamily = list(rng.choice(through, size, replace=False))
        stats["helly_max_T"] = max(stats["helly_max_T"], check_helly(masks, subfamily))
        stats["helly"] += 1

    for _ in range(TESTS_PER_NETWORK):
        m = int(rng.integers(1, min(MAX_TRACE_SET, len(arcs)) + 1))
        chosen = rng.choice(len(arcs), m, replace=False)
        arc_set = sum(1 << int(i) for i in chosen)
        traces = {mask & arc_set for mask in masks}
        assert len(traces) <= m * m + 1, "too many traces on a set of arcs"
        stats["trace_arcs"] += 1

    for _ in range(TESTS_PER_NETWORK):
        n = int(rng.integers(1, min(MAX_TRACE_SET, len(paths)) + 1))
        chosen = [int(k) for k in rng.choice(len(paths), n, replace=False)]
        traces = {tuple(k for k in chosen if masks[k] >> f & 1) for f in range(len(arcs))}
        traces.add(())
        assert len(traces) <= n * (2 * n - 1) + 1, "too many traces on a set of pairs"
        stats["trace_pairs"] += 1

    return num_nodes


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--networks", type=int, default=60, help="number of random networks")
    parser.add_argument("--seed", type=int, default=20261230, help="random seed")
    args = parser.parse_args()

    rng = np.random.default_rng(args.seed)
    stats = {
        "contiguity": 0,
        "helly": 0,
        "helly_max_T": 0,
        "trace_arcs": 0,
        "trace_pairs": 0,
    }
    sizes = [check_network(rng, stats) for _ in range(args.networks)]
    check_three_path_example()
    print("networks: %d (nodes %d to %d)" % (len(sizes), min(sizes), max(sizes)))
    print("contiguity tests passed: %d" % stats["contiguity"])
    print(
        "strong Helly tests passed: %d (largest T needed: %d)"
        % (stats["helly"], stats["helly_max_T"])
    )
    print("trace tests on arc sets passed: %d" % stats["trace_arcs"])
    print("trace tests on pair sets passed: %d" % stats["trace_pairs"])
    print("three-path example: three paths needed, as in the paper")
    return 0


if __name__ == "__main__":
    sys.exit(main())
