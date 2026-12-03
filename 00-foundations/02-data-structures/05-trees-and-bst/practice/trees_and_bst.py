"""Trees and binary search trees: hierarchy + ordered data. BST: left < node < right gives O(log n) search WHEN BALANCED.

A sorted array gives O(log n) search but O(n) insert; a BST gives both in O(log n) on average; a balanced B-tree (what
database indexes are) keeps wide nodes so each disk read does a lot of work. A degenerate BST (sorted input) is a linked list.
Run:  python trees_and_bst.py   (stdlib only)
"""

import bisect
import random
import sys
from collections import deque

sys.setrecursionlimit(10_000)


class Node:
    __slots__ = ("key", "left", "right")
    def __init__(self, key):
        self.key, self.left, self.right = key, None, None


class BST:
    def __init__(self):
        self.root, self.size = None, 0
    def insert(self, key):
        if not self.root:
            self.root = Node(key); self.size += 1; return
        cur = self.root
        while True:
            if key == cur.key:
                return
            side = "left" if key < cur.key else "right"
            nxt = getattr(cur, side)
            if nxt is None:
                setattr(cur, side, Node(key)); self.size += 1; return
            cur = nxt
    def __contains__(self, key):
        cur = self.root
        while cur:
            if key == cur.key:
                return True
            cur = cur.left if key < cur.key else cur.right
        return False
    def inorder(self):                          # left, node, right => SORTED output
        def walk(n):
            if n:
                yield from walk(n.left); yield n.key; yield from walk(n.right)
        return walk(self.root)
    def height(self):
        def h(n):
            return 0 if not n else 1 + max(h(n.left), h(n.right))
        return h(self.root)
    def delete(self, key):
        def rm(n, key):
            if not n:
                return None
            if key < n.key:
                n.left = rm(n.left, key)
            elif key > n.key:
                n.right = rm(n.right, key)
            else:
                if not n.left: return n.right        # 0 or 1 child: splice out
                if not n.right: return n.left
                succ = n.right                       # 2 children: replace with the in-order successor (smallest on the right)
                while succ.left:
                    succ = succ.left
                n.key = succ.key
                n.right = rm(n.right, succ.key)
            return n
        self.root = rm(self.root, key)


def bfs_levels(root):
    out, q = [], deque([root] if root else [])
    while q:
        out.append([n.key for n in q])
        for _ in range(len(q)):
            n = q.popleft()
            q.extend(c for c in (n.left, n.right) if c)
    return out


def is_valid_bst(n, lo=float("-inf"), hi=float("inf")):
    """Common bug: checking only parent vs child. You must carry bounds down the whole subtree."""
    return not n or (lo < n.key < hi and is_valid_bst(n.left, lo, n.key) and is_valid_bst(n.right, n.key, hi))


if __name__ == "__main__":
    t = BST()
    for k in [50, 30, 70, 20, 40, 60, 80]:
        t.insert(k)
    print("1. built BST; inorder is sorted:", list(t.inorder()), "| 60 in t:", 60 in t, "| 65 in t:", 65 in t)
    print("2. level order (BFS):", bfs_levels(t.root), "| height", t.height(), "| valid BST:", is_valid_bst(t.root))
    t.delete(20); t.delete(70); t.delete(50)
    print("3. after deleting a leaf (20), a node with 2 children (70), and the root (50):", list(t.inorder()), "| root now", t.root.key)

    n = 2000
    rnd, srt = BST(), BST()
    keys = random.Random(1).sample(range(10 * n), n)
    for k in keys:
        rnd.insert(k)
    for k in sorted(keys)[:500]:                 # only 500: sorted input makes a chain (recursion-free insert, but height = n)
        srt.insert(k)
    print(f"\n4. balance matters: random inserts of {n} -> height {rnd.height()} (~log2 n = {n.bit_length()}) | SORTED inserts of 500 -> height {srt.height()} (a linked list: O(n))")
    print("   fix = self-balancing trees (AVL, red-black) or B-trees; you use them via libraries, not by writing them.")

    print("\n5. Python has no built-in BST. For sorted data use bisect on a list, or sortedcontainers.SortedList (pip)")
    arr = []
    for k in keys[:10]:
        bisect.insort(arr, k)                    # O(log n) search + O(n) shift
    i = bisect.bisect_left(arr, arr[4])
    print("   bisect sorted:", arr[:5], "| position of", arr[4], "=", i, "| range query: all keys between", arr[2], "and", arr[6], "->", arr[bisect.bisect_left(arr, arr[2]): bisect.bisect_right(arr, arr[6])])

    print("\n6. real trees you already use: file system | HTML DOM | JSON | org charts | ASTs (code parsers) | dependency trees | decision trees |")
    print("   DB indexes (B+ tree: each node = one disk page with hundreds of keys, so 3-4 reads find a row among millions).")
    print("Traversals: inorder (sorted for BST) | preorder (copy a tree) | postorder (delete children first) | BFS/level order (use a queue).")
    print("Know: search/insert/delete O(log n) balanced, O(n) degenerate | recursion depth limits on deep trees (use iterative) | range queries are the BST edge over hash tables.")
