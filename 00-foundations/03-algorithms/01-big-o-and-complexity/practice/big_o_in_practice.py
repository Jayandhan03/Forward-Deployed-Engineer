"""Big-O: how work GROWS with input size n. Measure it by doubling n and watching the time ratio.

Doubling n:  O(1) ~1x | O(log n) ~+1 step | O(n) ~2x | O(n log n) ~2.1x | O(n^2) ~4x | O(2^n) explodes.
Constants matter at small n; growth rate wins at large n. Space complexity counts extra memory too.
Run:  python big_o_in_practice.py   (stdlib only)
"""

import bisect
import time


def best_time(fn, repeat=3):
    best = 1e9
    for _ in range(repeat):
        t = time.perf_counter(); fn(); best = min(best, time.perf_counter() - t)
    return best


def O1(data):        return data[len(data) // 2]
def Ologn(data):     return bisect.bisect_left(data, -1)
def On(data):        return sum(data)
def Onlogn(data):    return sorted(data, reverse=True)
def On2(data):
    c = 0
    for x in data:
        for y in data:
            c += x < y
    return c


def has_dup_quadratic(xs):               # O(n^2) time, O(1) space
    return any(xs[i] == xs[j] for i in range(len(xs)) for j in range(i + 1, len(xs)))

def has_dup_sort(xs):                    # O(n log n) time, O(n) space (copy)
    s = sorted(xs)
    return any(a == b for a, b in zip(s, s[1:]))

def has_dup_set(xs):                     # O(n) time, O(n) space: trade memory for speed
    return len(set(xs)) != len(xs)


def fib_slow(n):                         # O(2^n): recomputes the same subproblems
    return n if n < 2 else fib_slow(n - 1) + fib_slow(n - 2)

def fib_fast(n):                         # O(n) time, O(1) space
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


if __name__ == "__main__":
    print("1. empirical growth: time at n vs 2n (ratio tells the class)")
    cases = [("O(1)   index", O1, 1_000_000, 2_000_000), ("O(log n) bisect", Ologn, 1_000_000, 2_000_000),
             ("O(n)   sum", On, 1_000_000, 2_000_000), ("O(n log n) sort", Onlogn, 200_000, 400_000),
             ("O(n^2) double loop", On2, 1_000, 2_000)]
    for name, fn, n1, n2 in cases:
        d1, d2 = list(range(n1)), list(range(n2))
        t1, t2 = best_time(lambda: fn(d1)), best_time(lambda: fn(d2))
        print(f"   {name:20} n={n1:>9,}: {t1 * 1000:9.3f} ms | 2n: {t2 * 1000:9.3f} ms | ratio {t2 / t1:5.1f}x")
    print("   (O(1)/O(log n) ratios are noise near 1x; sorting an already-sorted list is faster than random, so the n log n ratio is rough)")

    print("\n2. same problem, three complexities: does the list contain a duplicate? (no duplicates = worst case)")
    for n in (1_000, 4_000):
        xs = list(range(n))
        print(f"   n={n:>5}: O(n^2) {best_time(lambda: has_dup_quadratic(xs), 1) * 1000:8.2f} ms | O(n log n) {best_time(lambda: has_dup_sort(xs)) * 1000:7.3f} ms | O(n) set {best_time(lambda: has_dup_set(xs)) * 1000:7.3f} ms")
    print("   4x the data -> about 16x for the quadratic one. That is what 'it was fine in testing' looks like in production.")

    print("\n3. exponential: naive fib vs linear")
    for n in (20, 25, 30):
        print(f"   fib({n}): naive {best_time(lambda: fib_slow(n), 1) * 1000:9.2f} ms | loop {best_time(lambda: fib_fast(n)) * 1e6:5.1f} us")

    print("\n4. reading complexity off code")
    print("""   one loop over n                      O(n)
   loop inside a loop (both over n)     O(n^2)
   halving the problem each step        O(log n)       (binary search, balanced tree depth)
   loop + halving inside                O(n log n)     (merge sort, sorting)
   try every subset / every ordering    O(2^n) / O(n!)
   dict/set lookup, list index, append  O(1) (amortized for append)
   `x in list`, list.insert(0), slice   O(n)
   Drop constants and lower terms: 3n^2 + 10n + 5 is O(n^2).""")

    print("\n5. best / average / worst: quicksort is O(n log n) average, O(n^2) worst; dict lookup is O(1) average, O(n) worst;")
    print("   list.append is O(1) AMORTIZED (rare O(n) resize, cheap on average). State which case you mean.")

    print("\n6. space complexity: extra memory beyond the input. set-dedupe is O(n) space; in-place reverse is O(1); recursion depth")
    print("   costs stack space (O(n) for a linear recursion, and Python stops at about 1000 frames by default).")

    print("\n7. backend translation (where Big-O shows up for real)")
    print("   N+1 queries = O(n) round trips instead of O(1) | missing DB index = O(n) scan instead of O(log n) | nested loop join in")
    print("   Python over two big lists = O(n*m) | building a string with += in a loop | `if x in big_list` inside a loop | sorting inside a loop.")
    print("Rule of thumb: ~10^8 simple operations per second in C, ~10^7 in pure Python. n=10^6 needs O(n log n) or better; n=10^3 can afford O(n^2).")
    print("Before optimising: measure (section 04-concurrency/08 profiling). Pick the right data structure first; micro-optimisation last.")
