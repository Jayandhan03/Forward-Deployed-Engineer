"""Searching: linear O(n) vs binary search O(log n) on SORTED data, the off-by-one-free template, lower/upper bound,
bisect, and 'search on the answer'.

Template (lower bound = first index where predicate is True): keep lo..hi as a half-open range [lo, hi), loop while lo < hi,
mid = (lo + hi) // 2, and move EXACTLY one side past mid. If you use this shape every time, the off-by-one bugs disappear.
Run:  python binary_search_variants.py   (stdlib only)
"""

import bisect
import time


def lower_bound(a, x):
    """First index i with a[i] >= x (insertion point to the left)."""
    lo, hi = 0, len(a)
    while lo < hi:
        mid = (lo + hi) // 2
        if a[mid] < x:
            lo = mid + 1
        else:
            hi = mid
    return lo


def upper_bound(a, x):
    """First index i with a[i] > x (insertion point to the right)."""
    lo, hi = 0, len(a)
    while lo < hi:
        mid = (lo + hi) // 2
        if a[mid] <= x:
            lo = mid + 1
        else:
            hi = mid
    return lo


def find(a, x):
    i = lower_bound(a, x)
    return i if i < len(a) and a[i] == x else -1


def first_true(lo, hi, pred):
    """Generic: smallest n in [lo, hi] with pred(n) True, where pred is False...False True...True (monotonic)."""
    hi += 1
    while lo < hi:
        mid = (lo + hi) // 2
        if pred(mid):
            hi = mid
        else:
            lo = mid + 1
    return lo


def search_rotated(a, x):
    """Sorted array rotated at an unknown pivot, e.g. [4,5,6,7,0,1,2]. Still O(log n): one half is always sorted."""
    lo, hi = 0, len(a) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if a[mid] == x:
            return mid
        if a[lo] <= a[mid]:                       # left half sorted
            if a[lo] <= x < a[mid]: hi = mid - 1
            else: lo = mid + 1
        else:                                     # right half sorted
            if a[mid] < x <= a[hi]: lo = mid + 1
            else: hi = mid - 1
    return -1


def min_capacity(weights, days):
    """Search on the answer: smallest ship capacity that moves all packages (in order) within `days`. Feasibility is monotonic."""
    def ok(cap):
        d, load = 1, 0
        for w in weights:
            if load + w > cap:
                d, load = d + 1, 0
            load += w
        return d <= days
    return first_true(max(weights), sum(weights), ok)


def isqrt(n):
    return first_true(0, n, lambda m: m * m > n) - 1      # largest m with m*m <= n


if __name__ == "__main__":
    a = [1, 3, 3, 3, 5, 8, 13]
    print("1. lower/upper bound on", a)
    print("   lower_bound(3) =", lower_bound(a, 3), "| upper_bound(3) =", upper_bound(a, 3), "| count of 3s =", upper_bound(a, 3) - lower_bound(a, 3))
    print("   insertion point for 4:", lower_bound(a, 4), "| for 100:", lower_bound(a, 100), "| find(8):", find(a, 8), "| find(7):", find(a, 7))
    print("   matches bisect:", all(lower_bound(a, x) == bisect.bisect_left(a, x) and upper_bound(a, x) == bisect.bisect_right(a, x) for x in range(-1, 15)))

    print("\n2. edge cases the template handles: empty, one element, all equal, target smaller/larger than everything")
    for arr, x in [([], 5), ([5], 5), ([5], 4), ([2, 2, 2, 2], 2), ([1, 2, 3], 0), ([1, 2, 3], 9)]:
        print(f"   {str(arr):14} x={x}: lower {lower_bound(arr, x)} upper {upper_bound(arr, x)} find {find(arr, x)}")

    n = 2_000_000
    big = list(range(0, 2 * n, 2))
    t = time.perf_counter(); big.index(2 * n - 2); t_lin = time.perf_counter() - t
    t = time.perf_counter(); r = find(big, 2 * n - 2); t_bin = time.perf_counter() - t
    print(f"\n3. linear vs binary on {n:,} sorted items (worst case, last element): linear {t_lin * 1000:.2f} ms | binary {t_bin * 1e6:.1f} us (found at {r}) | steps ~ {n.bit_length()}")
    print("   binary search needs SORTED data. Sorting costs O(n log n) once, so it pays off after a few searches (or use a set/dict for exact lookups).")

    print("\n4. rotated sorted array [4,5,6,7,0,1,2]: find 0 ->", search_rotated([4, 5, 6, 7, 0, 1, 2], 0), "| find 3 ->", search_rotated([4, 5, 6, 7, 0, 1, 2], 3))

    print("\n5. search on the ANSWER (binary search over a value range, not an array)")
    w = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
    print("   min ship capacity for 5 days:", min_capacity(w, 5), "(expected 15) | integer sqrt(99):", isqrt(99), "| sqrt(100):", isqrt(100))
    print("   same idea in practice: smallest batch size that fits memory, max throughput under a latency limit, min instances to meet load,")
    print("   and `git bisect` (find the first bad commit among n in log n steps).")

    print("\n6. bisect module: bisect_left/right, insort, and key= (3.10+) for records")
    recs = [("ann", 30), ("bob", 25), ("cy", 41)]
    recs.sort(key=lambda r: r[1])
    print("   first person aged >= 30:", recs[bisect.bisect_left(recs, 30, key=lambda r: r[1])], "| sorted ages:", [r[1] for r in recs])

    print("\nBugs to avoid: (lo + hi) overflow is only a C/Java issue | `lo <= hi` vs `lo < hi` mixed with the wrong update (pick one template) |")
    print("forgetting the input must be sorted / the predicate monotonic | infinite loop from `lo = mid` with floor division.")
