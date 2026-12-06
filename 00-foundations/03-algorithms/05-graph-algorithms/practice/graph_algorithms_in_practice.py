"""Graph algorithms applied: BFS on grids and word ladders, DFS flood fill / cycle detection, Dijkstra with path rebuild,
Kahn's topological sort, Bellman-Ford (negative weights), and a build-order scheduler.

Builds on 02-data-structures/07-graphs (representations). Here: solve problems.
Run:  python graph_algorithms_in_practice.py   (stdlib only)
"""

import heapq
import string
from collections import defaultdict, deque

GRID = ["S.#.....",
        "..#.###.",
        "..#...#.",
        "....#.#E",
        "###.#..."]


def shortest_path_grid(grid):
    """BFS on an implicit graph: neighbours are up/down/left/right cells. Fewest steps, O(rows*cols)."""
    R, C = len(grid), len(grid[0])
    start = next((r, c) for r in range(R) for c in range(C) if grid[r][c] == "S")
    q, prev = deque([start]), {start: None}
    while q:
        r, c = q.popleft()
        if grid[r][c] == "E":
            path = []
            while (r, c) is not None and (r, c) in prev:
                path.append((r, c))
                nxt = prev[(r, c)]
                if nxt is None:
                    break
                r, c = nxt
            return path[::-1]
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < R and 0 <= nc < C and grid[nr][nc] != "#" and (nr, nc) not in prev:
                prev[(nr, nc)] = (r, c); q.append((nr, nc))
    return None


def count_islands(grid):
    """DFS flood fill: connected components in a grid of 1s and 0s."""
    R, C, seen, n = len(grid), len(grid[0]), set(), 0
    for r in range(R):
        for c in range(C):
            if grid[r][c] == 1 and (r, c) not in seen:
                n += 1
                stack = [(r, c)]
                while stack:
                    y, x = stack.pop()
                    if (y, x) in seen or not (0 <= y < R and 0 <= x < C) or grid[y][x] != 1:
                        continue
                    seen.add((y, x)); stack += [(y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)]
    return n


def word_ladder(begin, end, words):
    """BFS where nodes are words and edges connect words differing by one letter."""
    words, q = set(words), deque([(begin, [begin])])
    seen = {begin}
    while q:
        w, path = q.popleft()
        if w == end:
            return path
        for i in range(len(w)):
            for ch in string.ascii_lowercase:
                nw = w[:i] + ch + w[i + 1:]
                if nw in words and nw not in seen:
                    seen.add(nw); q.append((nw, path + [nw]))
    return None


def has_cycle_directed(g):
    """DFS with three colours: WHITE unvisited, GRAY on the current path, BLACK done. An edge to GRAY = a cycle."""
    color = defaultdict(int)
    def dfs(u):
        color[u] = 1
        for v in g.get(u, ()):
            if color[v] == 1 or (color[v] == 0 and dfs(v)):
                return True
        color[u] = 2
        return False
    return any(color[u] == 0 and dfs(u) for u in list(g))


def kahn_toposort(g):
    """Repeatedly take nodes with in-degree 0. If some nodes are never taken, there is a cycle."""
    indeg = defaultdict(int)
    for u in g:
        indeg.setdefault(u, 0)
        for v in g[u]:
            indeg[v] += 1
    q, order = deque(u for u, d in indeg.items() if d == 0), []
    while q:
        u = q.popleft(); order.append(u)
        for v in g.get(u, ()):
            indeg[v] -= 1
            if indeg[v] == 0:
                q.append(v)
    return order if len(order) == len(indeg) else None


def dijkstra_path(g, src, dst):
    dist, prev, h = {src: 0}, {}, [(0, src)]
    while h:
        d, u = heapq.heappop(h)
        if u == dst:
            break
        if d > dist.get(u, float("inf")):
            continue
        for v, w in g[u]:
            nd = d + w
            if nd < dist.get(v, float("inf")):
                dist[v], prev[v] = nd, u
                heapq.heappush(h, (nd, v))
    if dst not in dist:
        return None, None
    path, u = [dst], dst
    while u != src:
        u = prev[u]; path.append(u)
    return dist[dst], path[::-1]


def bellman_ford(nodes, edges, src):
    """Handles NEGATIVE edge weights (Dijkstra cannot). Relax all edges V-1 times; one more pass finding a change = negative cycle."""
    dist = {n: float("inf") for n in nodes}
    dist[src] = 0
    for _ in range(len(nodes) - 1):
        for u, v, w in edges:
            if dist[u] + w < dist[v]:
                dist[v] = dist[u] + w
    neg_cycle = any(dist[u] + w < dist[v] for u, v, w in edges)
    return dist, neg_cycle


if __name__ == "__main__":
    p = shortest_path_grid(GRID)
    print(f"1. BFS on a grid: shortest path S->E has {len(p) - 1} steps")
    out = [list(r) for r in GRID]
    for r, c in p[1:-1]:
        out[r][c] = "*"
    print("\n".join("   " + "".join(r) for r in out))

    islands = [[1, 1, 0, 0, 0], [1, 0, 0, 1, 1], [0, 0, 0, 1, 0], [1, 0, 0, 0, 0]]
    print("\n2. DFS flood fill: islands =", count_islands(islands), "(expected 3)")
    print("3. word ladder cold->warm:", word_ladder("cold", "warm", ["cord", "card", "ward", "warm", "corm", "worm", "word", "wood"]))

    dag = {"app": ["lib", "db"], "lib": ["core"], "db": ["core"], "core": []}
    cyc = {"a": ["b"], "b": ["c"], "c": ["a"]}
    print("\n4. Kahn topological order:", kahn_toposort(dag), "| cycle graph ->", kahn_toposort(cyc), "(None = cycle) | DFS 3-colour cycle check:", has_cycle_directed(dag), has_cycle_directed(cyc))

    wg = defaultdict(list)
    for u, v, w in [("A", "B", 7), ("A", "C", 9), ("A", "F", 14), ("B", "C", 10), ("B", "D", 15), ("C", "D", 11), ("C", "F", 2), ("D", "E", 6), ("F", "E", 9)]:
        wg[u].append((v, w)); wg[v].append((u, w))
    print("5. Dijkstra A->E:", dijkstra_path(wg, "A", "E"), "(cost, path)")

    d, neg = bellman_ford("ABCD", [("A", "B", 4), ("A", "C", 5), ("B", "C", -3), ("C", "D", 2)], "A")
    print("6. Bellman-Ford with a negative edge:", d, "| negative cycle:", neg)
    _, neg = bellman_ford("ABC", [("A", "B", 1), ("B", "C", -3), ("C", "A", 1)], "A")
    print("   graph with a negative cycle detected:", neg)

    print("\nPick: unweighted shortest path -> BFS | weighted, non-negative -> Dijkstra (heap) | negative weights -> Bellman-Ford |")
    print("reachability/components/cycles -> DFS | dependency order -> topological sort | connect everything cheaply -> MST (Kruskal, union-find).")
    print("Costs: BFS/DFS O(V+E) | Dijkstra O((V+E) log V) | Bellman-Ford O(V*E) | topo sort O(V+E).")
    print("Real uses: build/migration order, package resolution, task DAGs (Airflow), routing, 'degrees of connection', shortest route in maps,")
    print("agent plans as graphs. For huge graphs push the work into the DB (recursive CTE) or a graph engine instead of Python loops.")
