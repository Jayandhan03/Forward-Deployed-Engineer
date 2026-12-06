"""Sorting: how the classic algorithms work, their costs, stability, and why you almost always call sorted().

Python's sort is Timsort: O(n log n) worst, O(n) on already-sorted/nearly-sorted runs, STABLE (equal keys keep their order).
Run:  python sorting_algorithms.py   (stdlib only)
"""

import heapq
import random
import time


def bubble_sort(a):                              # O(n^2): compare/swap neighbours. Teaching only.
    a = a[:]
    for i in range(len(a)):
        swapped = False
        for j in range(len(a) - 1 - i):
            if a[j] > a[j + 1]:
                a[j], a[j + 1], swapped = a[j + 1], a[j], True
        if not swapped:
            break                                # already sorted: O(n) best case
    return a


def insertion_sort(a):                           # O(n^2) worst, O(n) nearly-sorted. Fast for tiny n (Timsort uses it for small runs).
    a = a[:]
    for i in range(1, len(a)):
        x, j = a[i], i - 1
        while j >= 0 and a[j] > x:
            a[j + 1] = a[j]; j -= 1
        a[j + 1] = x
    return a


def merge_sort(a):                               # O(n log n) always, O(n) extra space, stable. Divide, sort halves, merge.
    if len(a) <= 1:
        return a
    mid = len(a) // 2
    left, right = merge_sort(a[:mid]), merge_sort(a[mid:])
    out, i, j = [], 0, 0
    while i < len(left) and j < len(right):
        if left[i] <= right[j]:                  # <= keeps equal items in original order (stability)
            out.append(left[i]); i += 1
        else:
            out.append(right[j]); j += 1
    return out + left[i:] + right[j:]


def quick_sort(a):                               # O(n log n) average, O(n^2) worst (bad pivots), in-place variants, NOT stable
    if len(a) <= 1:
        return a
    pivot = a[len(a) // 2]
    return quick_sort([x for x in a if x < pivot]) + [x for x in a if x == pivot] + quick_sort([x for x in a if x > pivot])


def heap_sort(a):                                # O(n log n), O(1) extra if done in place; here via heapq for clarity
    h = a[:]; heapq.heapify(h)
    return [heapq.heappop(h) for _ in range(len(h))]


def counting_sort(a, max_val):                   # O(n + k): not comparison-based, beats n log n when the key range k is small
    counts = [0] * (max_val + 1)
    for x in a:
        counts[x] += 1
    return [v for v, c in enumerate(counts) for _ in range(c)]


def timed(fn, *args):
    t = time.perf_counter(); r = fn(*args); return r, (time.perf_counter() - t) * 1000


if __name__ == "__main__":
    rng = random.Random(42)
    data = [rng.randint(0, 10_000) for _ in range(3000)]
    expect = sorted(data)
    print("1. all algorithms agree with sorted() on 3000 random ints:")
    for name, fn in [("bubble", bubble_sort), ("insertion", insertion_sort), ("merge", merge_sort), ("quick", quick_sort), ("heap", heap_sort)]:
        r, ms = timed(fn, data)
        print(f"   {name:10} correct={r == expect}  {ms:8.2f} ms")
    r, ms = timed(counting_sort, data, 10_000)
    print(f"   {'counting':10} correct={r == expect}  {ms:8.2f} ms  (O(n+k), integers in a small range only)")
    _, ms = timed(sorted, data)
    print(f"   {'sorted()':10} {'':13}  {ms:8.2f} ms  <- C Timsort; use this")
    print("   (heap and counting look fast because heapq/list ops run in C; the hand-written pure-Python ones show the algorithmic shape, not raw speed)")

    print("\n2. growth: O(n^2) vs O(n log n) when n doubles (1000 -> 2000)")
    for name, fn in [("bubble", bubble_sort), ("merge", merge_sort)]:
        t1 = min(timed(fn, [rng.random() for _ in range(1000)])[1] for _ in range(3))
        t2 = min(timed(fn, [rng.random() for _ in range(2000)])[1] for _ in range(3))
        print(f"   {name:8} {t1:7.2f} ms -> {t2:7.2f} ms  ratio {t2 / t1:.1f}x  (quadratic ~4x, n log n ~2.1x)")

    print("\n3. adaptive: already-sorted input. Timsort and insertion sort are ~O(n); quicksort-by-copy does not care")
    s = list(range(3000))
    print(f"   insertion on sorted: {timed(insertion_sort, s)[1]:.2f} ms vs on random: {timed(insertion_sort, data)[1]:.2f} ms | sorted() on sorted: {timed(sorted, s)[1]:.3f} ms")

    print("\n4. STABILITY: equal keys keep their original order, so you can sort by several keys in passes")
    people = [("ann", 30), ("bob", 25), ("cy", 30), ("di", 25)]
    print("   sorted by age (stable):", sorted(people, key=lambda p: p[1]))
    print("   sort by name first, then by age -> age groups stay alphabetical:", sorted(sorted(people), key=lambda p: p[1]))
    print("   one pass with a tuple key and descending number:", sorted(people, key=lambda p: (-p[1], p[0])))

    print("\n5. useful sorted() features: key=, reverse=, sort in place with list.sort(); sort strings case-insensitively with key=str.lower")
    print("  ", sorted(["b", "A", "c", "B"]), "vs", sorted(["b", "A", "c", "B"], key=str.lower), "(uppercase sorts before lowercase by default)")
    print("   Gotcha: mixing types raises TypeError in Python 3:", end=" ")
    try:
        sorted([3, "a"])
    except TypeError as e:
        print(e)

    print("\n6. when sorting is the enabling step: binary search, dedupe (sort then compare neighbours), merge joins, group-by, top-k")
    print("   (heapq.nlargest for k << n), median, interval merging, two-pointer problems. Sorting in the DB: ORDER BY on an indexed column is free.")
    print("   Data too big for RAM: external merge sort (sort chunks, write to disk, k-way merge with heapq.merge). That is what DBs and `sort` do.")
    print("\nPick: just call sorted()/ORDER BY | need stability -> merge/Timsort | integers in a small range -> counting/radix | top-k -> heap.")
