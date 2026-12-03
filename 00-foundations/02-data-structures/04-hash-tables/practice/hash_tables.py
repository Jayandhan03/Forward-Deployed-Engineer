"""Hash tables: key -> hash -> bucket index. O(1) average get/set/delete. Python dict and set are hash tables.

Collisions (two keys, same bucket) are handled by chaining (lists per bucket) or open addressing (probe to the next slot;
CPython does this). Resizing keeps the load factor low. Keys must be hashable, i.e. immutable, with a stable hash.
Run:  python hash_tables.py   (stdlib only)
"""

import time


class ChainedHashMap:
    """Hash table with separate chaining and resizing, to see what dict does for you."""
    def __init__(self, buckets=4):
        self.buckets = [[] for _ in range(buckets)]
        self.n = 0
    def _bucket(self, key):
        return self.buckets[hash(key) % len(self.buckets)]
    def put(self, key, val):
        b = self._bucket(key)
        for i, (k, _) in enumerate(b):
            if k == key:
                b[i] = (key, val); return
        b.append((key, val)); self.n += 1
        if self.n / len(self.buckets) > 0.75:     # load factor too high -> chains get long -> resize
            self._resize()
    def get(self, key, default=None):
        for k, v in self._bucket(key):
            if k == key:
                return v
        return default
    def _resize(self):
        old = [kv for b in self.buckets for kv in b]
        self.buckets = [[] for _ in range(len(self.buckets) * 2)]
        self.n = 0
        for k, v in old:
            self.put(k, v)


class BadKey:
    """All keys hash to the same bucket: lookups degrade from O(1) to O(n)."""
    def __init__(self, v): self.v = v
    def __hash__(self): return 1
    def __eq__(self, o): return self.v == o.v


def bench(fn):
    t = time.perf_counter(); fn(); return (time.perf_counter() - t) * 1000


if __name__ == "__main__":
    m = ChainedHashMap()
    for i in range(20):
        m.put(f"k{i}", i)
    longest = max(len(b) for b in m.buckets)
    print(f"1. my map: 20 keys -> {len(m.buckets)} buckets after resizes, longest chain {longest}, get('k7') = {m.get('k7')}, missing = {m.get('zzz')}")

    print("\n2. hash() of immutables is stable inside a run; strings are salted per process (PYTHONHASHSEED) so don't persist hash() values")
    print("   hash(42) =", hash(42), "| hash((1,2)) =", hash((1, 2)), "| equal objects must have equal hashes")
    for bad in ([1], {"a": 1}):
        try:
            hash(bad)
        except TypeError as e:
            print("   unhashable ->", e)

    print("\n3. dict lookup vs list scan (n = 50,000, 200 lookups of the LAST element)")
    n = 50_000
    lst = list(range(n)); dct = dict.fromkeys(lst); st = set(lst)
    print(f"   list : {bench(lambda: [n - 1 in lst for _ in range(200)]):8.2f} ms   (O(n) each)")
    print(f"   dict : {bench(lambda: [n - 1 in dct for _ in range(200)]):8.2f} ms   (O(1))")
    print(f"   set  : {bench(lambda: [n - 1 in st for _ in range(200)]):8.2f} ms   (O(1))")

    print("\n4. a terrible hash function: collisions make dict O(n)")
    good = {i: i for i in range(2000)}
    bad = {BadKey(i): i for i in range(2000)}
    probe = BadKey(1999)
    print(f"   2000 lookups, good keys: {bench(lambda: [good[i] for i in range(2000)]):.2f} ms | all-collide keys: {bench(lambda: [bad[probe] for _ in range(2000)]):.2f} ms")
    print("   (this is also a DoS vector: attacker-chosen keys that collide, which is why string hashes are randomised)")

    print("\n5. dicts keep insertion order (3.7+); keys can be any hashable; mutating while iterating raises")
    d = {"b": 1, "a": 2}
    print("   order:", list(d), end=" | ")
    try:
        for k in d:
            d[k + "x"] = 0
    except RuntimeError as e:
        print("RuntimeError:", e)

    print("\n6. everyday patterns")
    words = "the cat and the hat and the bat".split()
    freq = {}
    for w in words:
        freq[w] = freq.get(w, 0) + 1
    print("   frequency:", freq)
    seen, dups = set(), set()
    for w in words:
        if w in seen:
            dups.add(w)
        seen.add(w)
    print("   duplicates via set:", sorted(dups), "| set ops:", {1, 2, 3} & {2, 3, 4}, {1, 2} | {5}, {1, 2, 3} - {2})
    nums, target = [2, 7, 11, 15], 9
    idx = {}
    for i, x in enumerate(nums):
        if target - x in idx:
            print(f"   two-sum via dict (O(n) instead of O(n^2)): indexes {idx[target - x]}, {i}")
        idx[x] = i
    print("   group by key: dict[key] -> list (defaultdict(list)); cache: dict[args] -> result; index: dict[id] -> row")

    print("\nWhere hash tables hide: dict/set | caches (Redis is a giant hash table) | DB hash indexes and hash joins | sharding by hash(key) % N |")
    print("consistent hashing | deduplication | Counter | symbol tables. Know: O(1) AVERAGE, O(n) worst case; keys immutable; memory heavier than a list.")
