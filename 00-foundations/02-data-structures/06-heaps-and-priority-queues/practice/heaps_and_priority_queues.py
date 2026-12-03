"""Heaps and priority queues: 'give me the smallest (or largest) next' in O(log n), peek in O(1).

A binary heap is a complete tree stored in a plain list: children of i are 2i+1 and 2i+2. Python's heapq is a MIN-heap.
Uses: schedulers, top-k, merging sorted streams, Dijkstra, timers/retries, 'next job due'.
Run:  python heaps_and_priority_queues.py   (stdlib only)
"""

import heapq
import itertools
import random
import time
from dataclasses import dataclass, field


class MinHeap:
    """Hand-written, to see sift-up / sift-down."""
    def __init__(self):
        self.a = []
    def push(self, x):
        self.a.append(x)
        i = len(self.a) - 1
        while i and self.a[(i - 1) // 2] > self.a[i]:           # sift up
            p = (i - 1) // 2
            self.a[p], self.a[i] = self.a[i], self.a[p]; i = p
    def pop(self):
        top, last = self.a[0], self.a.pop()
        if self.a:
            self.a[0] = last
            i, n = 0, len(self.a)
            while True:                                            # sift down
                l, r, s = 2 * i + 1, 2 * i + 2, i
                if l < n and self.a[l] < self.a[s]: s = l
                if r < n and self.a[r] < self.a[s]: s = r
                if s == i: break
                self.a[i], self.a[s] = self.a[s], self.a[i]; i = s
        return top


@dataclass(order=True)
class Task:
    priority: int
    name: str = field(compare=False)                              # only priority participates in ordering


class PriorityQueue:
    """heapq + counter for FIFO tie-breaking + lazy deletion (heaps can't remove from the middle cheaply)."""
    def __init__(self):
        self.h, self.count, self.removed = [], itertools.count(), set()
    def push(self, item, priority):
        heapq.heappush(self.h, (priority, next(self.count), item))
    def cancel(self, item):
        self.removed.add(item)
    def pop(self):
        while self.h:
            _, _, item = heapq.heappop(self.h)
            if item not in self.removed:
                return item
        raise IndexError("empty")


class RunningMedian:
    """Two heaps: max-heap of the lower half, min-heap of the upper half. Median in O(1), insert O(log n)."""
    def __init__(self):
        self.lo, self.hi = [], []
    def add(self, x):
        heapq.heappush(self.lo, -x)
        heapq.heappush(self.hi, -heapq.heappop(self.lo))
        if len(self.hi) > len(self.lo):
            heapq.heappush(self.lo, -heapq.heappop(self.hi))
    def median(self):
        return -self.lo[0] if len(self.lo) > len(self.hi) else (-self.lo[0] + self.hi[0]) / 2


if __name__ == "__main__":
    mh = MinHeap()
    for x in [5, 3, 8, 1, 9, 2]:
        mh.push(x)
    print("1. my heap pops sorted:", [mh.pop() for _ in range(6)])

    h = [5, 3, 8, 1]
    heapq.heapify(h)                                              # O(n), cheaper than n pushes
    heapq.heappush(h, 0)
    print("2. heapq: peek h[0] =", h[0], "| pop:", heapq.heappop(h), "| heap list is NOT fully sorted:", h)
    mx = [-x for x in (5, 1, 9)]; heapq.heapify(mx)
    print("   max-heap trick: push negatives, negate on the way out ->", -heapq.heappop(mx))

    print("\n3. top-k without sorting everything: O(n log k) vs O(n log n)")
    data = [random.Random(7).randint(0, 10**6) for _ in range(200_000)]
    t = time.perf_counter(); a = sorted(data, reverse=True)[:10]; ts = time.perf_counter() - t
    t = time.perf_counter(); b = heapq.nlargest(10, data); th = time.perf_counter() - t
    print(f"   sorted()[:10] {ts * 1000:.1f} ms | heapq.nlargest(10) {th * 1000:.1f} ms | same answer: {a == b}")
    print("   NOTE: sorted() is C-optimised, so at this size it can win on wall-clock; the heap wins on MEMORY (O(k)) and for streams you cannot hold in RAM")
    print("   streaming top-k: keep a min-heap of size k, replace the smallest when a bigger item arrives (memory O(k))")

    print("\n4. priority queue with tie-breaking, dataclass ordering, and cancellation")
    pq = PriorityQueue()
    for item, pri in [("email", 2), ("page-oncall", 0), ("report", 5), ("sms", 2)]:
        pq.push(item, pri)
    pq.cancel("report")
    print("   pop order:", [pq.pop() for _ in range(3)], "(equal priority keeps insertion order thanks to the counter; 'report' skipped)")
    print("   Task dataclass:", sorted([Task(3, "c"), Task(1, "a")])[0])

    print("\n5. merge sorted streams lazily: heapq.merge")
    print("  ", list(heapq.merge([1, 4, 9], [2, 3, 10], [0, 5])))

    print("\n6. timers / retry scheduler: heap of (due_time, job); sleep until the earliest")
    now = 100
    timers = [(now + 30, "retry-A"), (now + 5, "heartbeat"), (now + 12, "flush")]
    heapq.heapify(timers)
    print("   next due:", timers[0], "| order:", [heapq.heappop(timers)[1] for _ in range(3)], "(asyncio's loop keeps its scheduled callbacks in a heap)")

    rm = RunningMedian()
    meds = []
    for x in [5, 2, 8, 1, 9]:
        rm.add(x); meds.append(rm.median())
    print("7. running median of 5,2,8,1,9:", meds)

    print("\nCosts: push/pop O(log n), peek O(1), heapify O(n), arbitrary remove O(n) (use lazy deletion). Not for 'find x' or sorted iteration.")
    print("When: 'next best item' repeatedly | top-k of a stream | Dijkstra/A* | schedulers | merge k sorted lists. Else sorting once is simpler.")
