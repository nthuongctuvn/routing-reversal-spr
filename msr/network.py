"""Directed network model, shortest-path routing and link loads."""

import heapq
import math

import networkx as nx
import numpy as np


class Network:
    """Network with bidirected links.

    Link l between nodes u and v is split into arc 2l (u to v) and
    arc 2l + 1 (v to u). Nodes are indexed in the order given.
    """

    def __init__(self, nodes, links):
        self.nodes = list(nodes)
        self.index = {name: i for i, name in enumerate(self.nodes)}
        self.links = [(self.index[u], self.index[v]) for u, v in links]
        self.arcs = []
        for u, v in self.links:
            self.arcs.append((u, v))
            self.arcs.append((v, u))
        self.adjacency = [[] for _ in self.nodes]
        for arc, (u, v) in enumerate(self.arcs):
            self.adjacency[u].append((v, arc))
        self.num_nodes = len(self.nodes)
        self.num_arcs = len(self.arcs)


def shortest_path_tree(network, arc_weights, source, tol=1e-9):
    """Run Dijkstra from source.

    Returns the predecessor arc of every node and a flag that is True
    when every node has a unique shortest path from source.
    """
    dist = [math.inf] * network.num_nodes
    pred = [-1] * network.num_nodes
    count = [0] * network.num_nodes
    done = [False] * network.num_nodes
    dist[source] = 0.0
    count[source] = 1
    queue = [(0.0, source)]
    while queue:
        d, u = heapq.heappop(queue)
        if done[u]:
            continue
        done[u] = True
        for v, arc in network.adjacency[u]:
            candidate = d + arc_weights[arc]
            if candidate < dist[v] - tol:
                dist[v] = candidate
                pred[v] = arc
                count[v] = count[u]
                heapq.heappush(queue, (candidate, v))
            elif abs(candidate - dist[v]) <= tol and not done[v]:
                count[v] += count[u]
    unique = all(c <= 1 for c in count)
    return pred, unique


def shortest_path_routing(network, link_weights, ods):
    """Route every OD pair on a shortest path for symmetric link weights.

    Returns the list of paths (as arc lists) and a flag that is True when
    all shortest paths from the sources used are unique.
    """
    arc_weights = np.repeat(np.asarray(link_weights, float), 2)
    trees = {}
    unique = True
    paths = []
    for source, target in ods:
        if source not in trees:
            trees[source], tree_unique = shortest_path_tree(network, arc_weights, source)
            unique = unique and tree_unique
        pred = trees[source]
        path = []
        node = target
        while node != source:
            arc = pred[node]
            if arc < 0:
                raise ValueError("network is not connected")
            path.append(arc)
            node = network.arcs[arc][0]
        paths.append(path[::-1])
    return paths, unique


def arc_loads(num_arcs, paths, demands):
    """Return the load of every arc for the given paths and demands."""
    loads = np.zeros(num_arcs)
    for path, value in zip(paths, demands):
        loads[path] += value
    return loads


def ospf_local_search(network, ods, demands, initial_weights, eps, rng, evaluations, max_weight):
    """Local search on symmetric integer link weights.

    Each step either raises the weight of the most loaded link or resets
    a random link to a random weight, and keeps the move when routing
    stays unique and the two largest loads improve lexicographically.
    Returns the list of accepted routings as (maximum load, paths).
    """
    num_links = len(network.links)
    weights = np.array(initial_weights, int)

    def evaluate(candidate_weights):
        paths, unique = shortest_path_routing(network, candidate_weights + eps, ods)
        loads = arc_loads(network.num_arcs, paths, demands)
        ordered = np.sort(loads)[::-1]
        second = ordered[1] if len(ordered) > 1 else 0.0
        return (ordered[0], second), paths, unique, loads

    best, best_paths, _, best_loads = evaluate(weights)
    snapshots = [(best[0], best_paths)]
    for _ in range(evaluations):
        candidate = weights.copy()
        if rng.random() < 0.7:
            arc = int(np.argmax(best_loads))
            link = arc // 2
            candidate[link] = min(max_weight, candidate[link] + rng.integers(1, 4))
        else:
            link = rng.integers(num_links)
            candidate[link] = rng.integers(1, max_weight + 1)
        value, paths, unique, loads = evaluate(candidate)
        if unique and value < best:
            weights = candidate
            best = value
            best_paths = paths
            best_loads = loads
            snapshots.append((best[0], best_paths))
    return snapshots


def k_shortest_paths(network, source, target, k, arc_weights):
    """Return up to k shortest simple paths (Yen) as arc lists."""
    graph = nx.DiGraph()
    for arc, (u, v) in enumerate(network.arcs):
        graph.add_edge(u, v, weight=float(arc_weights[arc]), arc=arc)
    result = []
    for nodes in nx.shortest_simple_paths(graph, source, target, weight="weight"):
        arcs = [graph[nodes[i]][nodes[i + 1]]["arc"] for i in range(len(nodes) - 1)]
        result.append(arcs)
        if len(result) >= k:
            break
    return result
