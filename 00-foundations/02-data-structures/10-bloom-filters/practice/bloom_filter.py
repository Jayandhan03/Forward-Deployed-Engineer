"""Bloom filters: 'definitely NOT in the set' or 'PROBABLY in the set', using a tiny bit array. Never a false negative,
sometimes a false positive. You trade a little accuracy for a LOT of memory.

Uses: skip disk lookups for keys that don't exist (LSM-tree DBs like Cassandra/RocksDB), 'have I seen this URL', cache
penetration guard, username-taken pre-check, malicious-URL lists.
Run:  python bloom_filter.py   (stdlib only)
"""

import hashlib
import math
import sys


class BloomFilter:
    def __init__(self, expected_items: int, fp_rate: float = 0.01):
        # optimal size m = -n ln p / (ln 2)^2 bits ; optimal hash count k = (m / n) ln 2
        self.m = max(8, math.ceil(-expected_items * math.log(fp_rate) / (math.log(2) ** 2)))
        self.k = max(1, round(self.m / expected_items * math.log(2)))
        self.bits = bytearray((self.m + 7) // 8)
        self.n = 0
    def _positions(self, item: str):
        d = hashlib.sha256(item.encode()).digest()
        h1, h2 = int.from_bytes(d[:8], "big"), int.from_bytes(d[8:16], "big")
        return [(h1 + i * h2) % self.m for i in range(self.k)]            # double hashing: k positions from 2 hashes
    def add(self, item: str):
        for p in self._positions(item):
            self.bits[p // 8] |= 1 << (p % 8)
        self.n += 1
    def __contains__(self, item: str):
        return all(self.bits[p // 8] >> (p % 8) & 1 for p in self._positions(item))
    def expected_fp_rate(self):
        return (1 - math.exp(-self.k * self.n / self.m)) ** self.k


if __name__ == "__main__":
    n = 100_000
    bf = BloomFilter(n, 0.01)
    members = [f"user-{i}" for i in range(n)]
    for u in members:
        bf.add(u)
    print(f"1. sized for {n:,} items at 1% target: {bf.m:,} bits = {len(bf.bits) / 1024:.0f} KiB, {bf.k} hash functions")
    real = {u for u in members}
    print(f"   a Python set of the same strings: ~{(sys.getsizeof(real) + sum(sys.getsizeof(u) for u in members[:1000]) * 100) / 1e6:.1f} MB estimated vs bloom {len(bf.bits) / 1e6:.2f} MB")

    false_neg = sum(1 for u in members if u not in bf)
    probes = [f"stranger-{i}" for i in range(50_000)]
    false_pos = sum(1 for p in probes if p in bf)
    print(f"2. false negatives: {false_neg} (must be 0) | false positives: {false_pos}/{len(probes)} = {false_pos / len(probes):.2%} (target 1%, predicted {bf.expected_fp_rate():.2%})")

    print("\n3. what 'overfilling' does: add 3x more items than planned")
    small = BloomFilter(1000, 0.01)
    for i in range(3000):
        small.add(f"x{i}")
    fp = sum(1 for i in range(20_000) if f"y{i}" in small) / 20_000
    print(f"   sized for 1,000, holding 3,000 -> false positive rate {fp:.1%} (predicted {small.expected_fp_rate():.1%}). Size for your real max.")

    print("\n4. the pattern: filter in front of an expensive lookup")
    calls = {"n": 0}
    def db_lookup(key):
        calls["n"] += 1
        return key in real
    queries = [f"user-{i}" for i in range(0, 1000)] + [f"ghost-{i}" for i in range(9000)]       # 90% of queries are for keys that don't exist
    hits = sum(1 for q in queries if q in bf and db_lookup(q))
    db_calls = calls["n"]
    print(f"   {len(queries):,} queries, 90% for nonexistent keys -> only {db_calls:,} reached the 'database' ({db_calls / len(queries):.1%}); answers correct: {hits == 1000}")

    print("\nLimits: no deletes (use a counting Bloom or cuckoo filter) | can't list members | can't resize without rebuilding | answers 'maybe'.")
    print("In practice: Redis Stack (BF.ADD/BF.EXISTS), `pybloom-live`, RedisBloom; Postgres bloom indexes; Cassandra/RocksDB use them per file.")
    print("Related probabilistic structures: HyperLogLog (count distinct, Redis PFADD) | Count-Min Sketch (approx frequencies) | cuckoo filter.")
