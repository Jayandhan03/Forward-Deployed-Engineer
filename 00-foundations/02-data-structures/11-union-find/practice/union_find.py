"""Union-find (disjoint set union, DSU): track which items belong to the same group, merging groups as you learn links.

find(x) = the group's representative; union(a, b) = merge groups. With path compression + union by size, each operation is
effectively O(1) (inverse Ackermann). Uses: connected components, Kruskal's MST, duplicate/entity resolution, network
connectivity, detecting cycles in an undirected graph, 'accounts merge'.
Run:  python union_find.py   (stdlib only)
"""

import time


class UnionFind:
    def __init__(self, items=()):
        self.parent, self.size, self.groups = {}, {}, 0
        for x in items:
            self.add(x)
    def add(self, x):
        if x not in self.parent:
            self.parent[x], self.size[x] = x, 1
            self.groups += 1
    def find(self, x):
        root = x
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[x] != root:                 # path compression: point everything on the path straight at the root
            self.parent[x], x = root, self.parent[x]
        return root
    def union(self, a, b) -> bool:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False                              # already together (this edge would form a cycle)
        if self.size[ra] < self.size[rb]:             # union by size: hang the smaller tree under the bigger one
            ra, rb = rb, ra
        self.parent[rb] = ra
        self.size[ra] += self.size[rb]
        self.groups -= 1
        return True
    def connected(self, a, b):
        return self.find(a) == self.find(b)


class NaiveUF:
    """No compression, no balancing: trees degenerate into long chains."""
    def __init__(self, n):
        self.p = list(range(n))
    def find(self, x):
        while self.p[x] != x:
            x = self.p[x]
        return x
    def union(self, a, b):
        self.p[self.find(a)] = self.find(b)


def kruskal(nodes, weighted_edges):
    """Minimum spanning tree: take the cheapest edges that don't create a cycle."""
    uf, total, picked = UnionFind(nodes), 0, []
    for w, u, v in sorted(weighted_edges):
        if uf.union(u, v):
            total += w; picked.append((u, v, w))
    return total, picked


if __name__ == "__main__":
    uf = UnionFind(range(8))
    for a, b in [(0, 1), (2, 3), (1, 3), (5, 6)]:
        uf.union(a, b)
    print("1. after unions (0,1) (2,3) (1,3) (5,6): groups =", uf.groups, "| 0~3:", uf.connected(0, 3), "| 0~5:", uf.connected(0, 5), "| 7 alone:", uf.find(7) == 7)
    print("   union(0,3) again returns", uf.union(0, 3), "(already connected: adding this edge would make a cycle)")

    print("\n2. entity resolution / 'accounts merge': records sharing an email are the same person")
    accounts = {"acc1": ["a@x.com", "b@x.com"], "acc2": ["c@x.com"], "acc3": ["b@x.com", "d@x.com"], "acc4": ["e@x.com"]}
    u = UnionFind()
    owner = {}
    for acc, emails in accounts.items():
        u.add(acc)
        for e in emails:
            if e in owner:
                u.union(acc, owner[e])
            else:
                owner[e] = acc
    merged = {}
    for acc in accounts:
        merged.setdefault(u.find(acc), []).append(acc)
    print("  ", list(merged.values()), "(acc1 and acc3 share b@x.com)")

    print("\n3. Kruskal minimum spanning tree (cheapest way to connect everything, e.g. cabling/network design)")
    edges = [(4, "A", "B"), (1, "A", "C"), (2, "C", "B"), (5, "B", "D"), (8, "C", "D"), (3, "D", "E")]
    print("  ", kruskal("ABCDE", edges))

    print("\n4. why compression + size matter: 200k unions chained as a path, then 20k finds")
    n = 200_000
    fast, slow = UnionFind(range(n)), NaiveUF(n)
    t = time.perf_counter()
    for i in range(n - 1):
        fast.union(i, i + 1)
    for i in range(0, n, 10):
        fast.find(i)
    t_fast = time.perf_counter() - t
    m = 10_000                                        # naive degrades quadratically, so keep it modest
    t = time.perf_counter()
    for i in range(m - 1):
        slow.p[slow.find(i)] = slow.find(i + 1)       # hangs the whole old tree under the new node -> a long chain 0->1->2->...
    for i in range(0, m, 10):
        slow.find(i)
    t_slow = time.perf_counter() - t
    print(f"   optimised: {n:,} nodes in {t_fast * 1000:.0f} ms | naive on only {m:,} nodes: {t_slow * 1000:.0f} ms (chains make each find O(n))")

    print("\nCost: find/union ~O(1) amortized | memory O(n) | supports merge only (no split/undo). When: dynamic connectivity, grouping by shared keys.")
    print("Alternatives: BFS/DFS components (static graph, one pass) | graph DB | SQL recursive CTE. Union-find wins when edges arrive incrementally.")
