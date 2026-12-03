"""Tries (prefix trees): one node per character. Lookup/insert cost O(length of the word), independent of how many words exist.

Uses: autocomplete, spell check, prefix routing (URL routers, IP longest-prefix match), dictionaries, T9, command palettes.
Run:  python trie_autocomplete.py   (stdlib only)
"""

import bisect
import time


class TrieNode:
    __slots__ = ("kids", "end", "count")
    def __init__(self):
        self.kids, self.end, self.count = {}, False, 0       # count = how many words pass through (prefix popularity)


class Trie:
    def __init__(self, words=()):
        self.root = TrieNode()
        for w in words:
            self.insert(w)
    def insert(self, word):
        node = self.root
        for ch in word:
            node = node.kids.setdefault(ch, TrieNode())
            node.count += 1
        node.end = True
    def _find(self, prefix):
        node = self.root
        for ch in prefix:
            node = node.kids.get(ch)
            if node is None:
                return None
        return node
    def __contains__(self, word):
        n = self._find(word)
        return bool(n and n.end)
    def starts_with(self, prefix):
        return self._find(prefix) is not None
    def complete(self, prefix, limit=5):
        """All words under a prefix, depth-first (alphabetical because we sort the children)."""
        out, start = [], self._find(prefix)
        def walk(node, path):
            if len(out) >= limit:
                return
            if node.end:
                out.append(prefix + path)
            for ch in sorted(node.kids):
                walk(node.kids[ch], path + ch)
        if start:
            walk(start, "")
        return out
    def longest_prefix_of(self, text):
        """Longest stored word that is a prefix of text: how routers pick the most specific route."""
        node, best = self.root, ""
        for i, ch in enumerate(text):
            node = node.kids.get(ch)
            if not node:
                break
            if node.end:
                best = text[: i + 1]
        return best


def count_nodes(n):
    return 1 + sum(count_nodes(k) for k in n.kids.values())


if __name__ == "__main__":
    words = ["car", "card", "care", "careful", "cart", "cat", "dog", "do", "done"]
    t = Trie(words)
    print("1. contains: 'car'", "car" in t, "| 'ca' (only a prefix)", "ca" in t, "| starts_with('ca')", t.starts_with("ca"), "| starts_with('x')", t.starts_with("x"))
    print("2. autocomplete 'car':", t.complete("car"), "| 'do':", t.complete("do"), "| limit 2:", t.complete("c", 2))
    print("3. shared prefixes save space: 9 words =", sum(map(len, words)), "chars but only", count_nodes(t.root) - 1, "nodes")
    print("   prefix popularity (words through 'ca'):", t._find("ca").count)

    routes = Trie(["/api", "/api/users", "/api/users/admin"])
    print("4. longest-prefix routing: /api/users/42 ->", routes.longest_prefix_of("/api/users/42"), "| /api/orders ->", routes.longest_prefix_of("/api/orders"), "| /x ->", repr(routes.longest_prefix_of("/x")))

    print("\n5. trie vs sorted list + bisect (the simple alternative): both do prefix search")
    big = sorted(f"user{i:06d}" for i in range(100_000))
    bt = Trie(big)
    t0 = time.perf_counter()
    lo = bisect.bisect_left(big, "user0123"); hi = bisect.bisect_left(big, "user0124")
    t_list = time.perf_counter() - t0
    t0 = time.perf_counter(); res = bt.complete("user0123", 100); t_trie = time.perf_counter() - t0
    print(f"   prefix 'user0123': bisect found {hi - lo} items in {t_list * 1e6:.0f} us | trie returned {len(res)} in {t_trie * 1e6:.0f} us")
    print("   Python tries use a LOT of memory (a dict per node). For production autocomplete use: sorted list + bisect, a DB index with")
    print("   LIKE 'abc%' (B-tree), Postgres trigram/GIN, Redis sorted sets, Elasticsearch/OpenSearch, or a compact DAWG/radix tree.")

    print("\nCost: insert/search O(L) for word length L | memory O(total chars) worst case. When: many prefix queries over a fixed word set,")
    print("longest-prefix matching, dictionary/word games. When NOT: you only need exact lookup (use a set/dict).")
