"""Graphs: nodes (vertices) + edges. Dependencies, networks, social links, agent plans, task DAGs, maps.

Representations: adjacency LIST (default, O(V+E) memory), adjacency MATRIX (dense graphs, O(1) edge check, O(V^2) memory),
edge list (simple input format). Traversals: BFS (queue, shortest path in unweighted graphs), DFS (stack/recursion).
Run:  python graph_representations.py   (stdlib only)
"""

import heapq
from collections import defaultdict, deque
from graphlib import CycleError, TopologicalSorter

edges = [("A", "B"), ("A", "C"), ("B", "D"), ("C", "D"), ("D", "E"), ("F", "G")]


def build(edges, directed=False):
    g = defaultdict(list)
    for u, v in edges:
        g[u].append(v)
        if not directed:
            g[v].append(u)
    return g


def bfs_path(g, start, goal):
    """Shortest path by number of edges. Mark nodes SEEN when queued (not when popped) or you re-queue them."""
    prev, q = {start: None}, deque([start])
    while q:
        u = q.popleft()
        if u == goal:
            path = []
            while u is not None:
                path.append(u); u = prev[u]
            return path[::-1]
        for v in g[u]:
            if v not in prev:
                prev[v] = u; q.append(v)
    return None


def dfs(g, start):
    seen, order, stack = set(), [], [start]       # iterative: no recursion-limit problems
    while stack:
        u = stack.pop()
        if u in seen:
            continue
        seen.add(u); order.append(u)
        stack.extend(reversed(g[u]))
    return order


def components(g, nodes):
    seen, comps = set(), []
    for n in nodes:
        if n not in seen:
            comp = dfs(g, n); seen.update(comp); comps.append(sorted(comp))
    return comps


def dijkstra(wg, src):
    """Weighted shortest paths with a heap. No negative weights."""
    dist, h = {src: 0}, [(0, src)]
    while h:
        d, u = heapq.heappop(h)
        if d > dist.get(u, float("inf")):
            continue                               # stale entry
        for v, w in wg[u]:
            if d + w < dist.get(v, float("inf")):
                dist[v] = d + w
                heapq.heappush(h, (d + w, v))
    return dist


if __name__ == "__main__":
    g = build(edges)
    print("1. adjacency list:", dict(g))
    nodes = sorted(g)
    idx = {n: i for i, n in enumerate(nodes)}
    mat = [[0] * len(nodes) for _ in nodes]
    for u, v in edges:
        mat[idx[u]][idx[v]] = mat[idx[v]][idx[u]] = 1
    print("2. adjacency matrix row for A:", mat[idx["A"]], "| edge A-B in O(1):", bool(mat[idx["A"]][idx["B"]]), "| V=7 -> 49 cells (matrix is wasteful for sparse graphs)")

    print("3. BFS shortest path A->E:", bfs_path(g, "A", "E"), "| A->G (disconnected):", bfs_path(g, "A", "G"))
    print("4. DFS order from A:", dfs(g, "A"), "| connected components:", components(g, nodes))

    wg = defaultdict(list)
    for u, v, w in [("A", "B", 4), ("A", "C", 1), ("C", "B", 2), ("B", "D", 5), ("C", "D", 8)]:
        wg[u].append((v, w)); wg[v].append((u, w))
    print("5. Dijkstra from A (weighted):", dijkstra(wg, "A"), "(A->B is 3 via C, not the direct 4)")

    print("\n6. directed acyclic graph = dependency order (build systems, Airflow, migrations, task plans)")
    deps = {"deploy": {"test", "build"}, "test": {"build"}, "build": {"install"}, "install": set()}
    print("   topological order:", list(TopologicalSorter(deps).static_order()))
    deps["install"] = {"deploy"}
    try:
        list(TopologicalSorter(deps).static_order())
    except CycleError as e:
        print("   cycle detected ->", e.args[1], "(a circular dependency has no valid order)")

    print("\n7. cost: BFS/DFS O(V+E) | Dijkstra O((V+E) log V) | matrix edge lookup O(1) vs list O(degree)")
    print("   Where graphs appear: dependency resolvers (pip), workflow DAGs, knowledge graphs for RAG, agent/state machines (LangGraph),")
    print("   service call graphs, social/recommendation, routing. Databases: Postgres recursive CTEs, Neo4j; in Python: networkx for analysis.")
    print("Gotchas: undirected = store both directions | mark visited to avoid infinite loops on cycles | BFS for fewest hops, Dijkstra for weights.")
