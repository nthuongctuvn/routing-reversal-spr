"""Shortest-path helpers shared by the verification scripts."""

import heapq


def dijkstra(adjacency, source):
    """Shortest paths from source in a graph given as {node: [(neighbour, weight), ...]}.

    Returns the distance, the predecessor and the number of shortest paths
    of every reached node.
    """
    distance = {source: 0}
    predecessor = {}
    count = {source: 1}
    done = set()
    queue = [(0, 0, source)]
    tie_breaker = 0
    while queue:
        dist_u, _, u = heapq.heappop(queue)
        if u in done:
            continue
        done.add(u)
        for v, weight in adjacency.get(u, ()):
            candidate = dist_u + weight
            if v not in distance or candidate < distance[v]:
                distance[v] = candidate
                predecessor[v] = u
                count[v] = count[u]
                tie_breaker += 1
                heapq.heappush(queue, (candidate, tie_breaker, v))
            elif candidate == distance[v] and v not in done:
                count[v] += count[u]
    return distance, predecessor, count


def unique_shortest_path(adjacency, source, target):
    """Return the shortest source-target path as a list of arcs (u, v).

    Raises ValueError if the target is unreachable or the shortest path
    is not unique.
    """
    _, predecessor, count = dijkstra(adjacency, source)
    if target not in count:
        raise ValueError("target not reachable")
    if count[target] != 1:
        raise ValueError("shortest path is not unique")
    arcs = []
    node = target
    while node != source:
        arcs.append((predecessor[node], node))
        node = predecessor[node]
    return arcs[::-1]


def symmetric_adjacency(links, weight_of):
    """Build an adjacency map from undirected links and a weight function."""
    adjacency = {}
    for link in links:
        u, v = link
        weight = weight_of(link)
        adjacency.setdefault(u, []).append((v, weight))
        adjacency.setdefault(v, []).append((u, weight))
    return adjacency
