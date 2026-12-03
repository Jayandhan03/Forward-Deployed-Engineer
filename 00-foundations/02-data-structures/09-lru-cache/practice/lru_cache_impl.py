"""LRU cache: keep the N most recently used items, evict the least recently used. Hash table (O(1) find) + doubly linked
list (O(1) 'move to front' and 'drop the tail') = O(1) get and put.

Where it lives: functools.lru_cache, DB buffer pools, OS page cache, CDN/Redis eviction policies (allkeys-lru), memoizing LLM calls.
Run:  python lru_cache_impl.py   (stdlib only)
"""

import functools
import time
from collections import OrderedDict


class Node:
    __slots__ = ("key", "val", "prev", "next")
    def __init__(self, key=None, val=None):
        self.key, self.val, self.prev, self.next = key, val, None, None


class LRUCache:
    """From scratch: dict + doubly linked list with sentinels. Front = most recent, back = next to evict."""
    def __init__(self, capacity):
        self.cap, self.map = capacity, {}
        self.head, self.tail = Node(), Node()
        self.head.next, self.tail.prev = self.tail, self.head
        self.hits = self.misses = 0
    def _unlink(self, n):
        n.prev.next, n.next.prev = n.next, n.prev
    def _push_front(self, n):
        n.next, n.prev = self.head.next, self.head
        self.head.next.prev = n; self.head.next = n
    def get(self, key):
        n = self.map.get(key)
        if n is None:
            self.misses += 1
            return None
        self.hits += 1
        self._unlink(n); self._push_front(n)       # touch = becomes most recent
        return n.val
    def put(self, key, val):
        if key in self.map:
            n = self.map[key]; n.val = val
            self._unlink(n); self._push_front(n)
            return
        if len(self.map) >= self.cap:
            lru = self.tail.prev                   # least recently used
            self._unlink(lru); del self.map[lru.key]
        n = Node(key, val); self.map[key] = n; self._push_front(n)
    def keys(self):
        out, n = [], self.head.next
        while n is not self.tail:
            out.append(n.key); n = n.next
        return out


class LRUViaOrderedDict:
    """The 8-line production-style version: OrderedDict remembers order and can move_to_end in O(1)."""
    def __init__(self, cap):
        self.cap, self.d = cap, OrderedDict()
    def get(self, k):
        if k not in self.d:
            return None
        self.d.move_to_end(k); return self.d[k]
    def put(self, k, v):
        self.d[k] = v; self.d.move_to_end(k)
        if len(self.d) > self.cap:
            self.d.popitem(last=False)


class TTLCache:
    """LRU alone can serve stale data forever. Add an expiry (what real caches do)."""
    def __init__(self, cap, ttl, clock=time.monotonic):
        self.lru, self.ttl, self.clock, self.exp = LRUCache(cap), ttl, clock, {}
    def get(self, k):
        if k in self.exp and self.clock() > self.exp[k]:
            self.lru.map.pop(k, None) and None     # expired: treat as miss (node left to be evicted naturally)
            del self.exp[k]
            self.lru.map.pop(k, None)
            return None
        return self.lru.get(k)
    def put(self, k, v):
        self.lru.put(k, v); self.exp[k] = self.clock() + self.ttl


if __name__ == "__main__":
    c = LRUCache(2)
    c.put("a", 1); c.put("b", 2)
    print("1. cap 2, put a, b:", c.keys(), "(front = most recent)")
    c.get("a")
    print("2. get a ->", c.keys(), "| put c evicts the LRU, which is b:", end=" ")
    c.put("c", 3)
    print(c.keys(), "| get b ->", c.get("b"), "| hits/misses:", c.hits, c.misses)

    o = LRUViaOrderedDict(2)
    o.put("x", 1); o.put("y", 2); o.get("x"); o.put("z", 3)
    print("3. OrderedDict version evicted y:", list(o.d))

    print("\n4. functools.lru_cache: memoize pure functions")
    calls = {"n": 0}
    @functools.lru_cache(maxsize=128)
    def price(sku):
        calls["n"] += 1
        return sku.upper()
    for s in ["a", "b", "a", "a", "c"]:
        price(s)
    print("   5 calls, real executions:", calls["n"], "|", price.cache_info(), "| price.cache_clear() resets")
    print("   gotchas: args must be hashable | caches live as long as the process | on a METHOD it keeps `self` alive | not shared across workers")

    print("\n5. why hit rate matters: same workload, different capacity")
    import random
    rng = random.Random(0)
    workload = [int(rng.paretovariate(1.2)) % 500 for _ in range(20_000)]      # skewed: a few hot keys
    for cap in (10, 50, 200):
        cc = LRUCache(cap)
        for k in workload:
            if cc.get(k) is None:
                cc.put(k, k)
        print(f"   capacity {cap:>3}: hit rate {cc.hits / (cc.hits + cc.misses):5.1%}")
    print("   skewed (hot-key) traffic is why small caches work; a scan over everything once (no reuse) wrecks LRU, hence LFU/ARC/TinyLFU.")

    now = [0.0]
    tc = TTLCache(2, ttl=10, clock=lambda: now[0])
    tc.put("k", "v"); now[0] = 5
    first = tc.get("k"); now[0] = 11
    print("\n6. TTL cache: at t=5 ->", first, "| at t=11 (expired) ->", tc.get("k"))
    print("Know: get/put O(1) | eviction policy is a trade-off (LRU, LFU, FIFO, TTL) | invalidation is the hard part (see 01-backend/05-redis).")
