"""Dynamic programming: recursion + remembering answers to overlapping subproblems. Use when (1) the problem breaks into
smaller copies of itself and (2) the same subproblems repeat.

Recipe: define the state ("answer for the first i items / capacity c"), write the recurrence, handle base cases, then either
memoize (top-down, easy to write) or fill a table (bottom-up, no recursion limit, can shrink memory).
Run:  python dynamic_programming_basics.py   (stdlib only)
"""

import sys
import time
from functools import lru_cache

sys.setrecursionlimit(5000)


def fib_td(n, memo={}):                              # top-down: recursion + cache  O(n)
    if n < 2:
        return n
    if n not in memo:
        memo[n] = fib_td(n - 1) + fib_td(n - 2)
    return memo[n]


def climb_stairs(n):                                 # bottom-up with O(1) space: ways to climb n steps taking 1 or 2
    a, b = 1, 1
    for _ in range(n - 1):
        a, b = b, a + b
    return b


def coin_change_min(coins, amount):
    """Fewest coins to make amount. dp[a] = 1 + min(dp[a - c]). Greedy FAILS here (see demo): DP is exact."""
    INF = float("inf")
    dp = [0] + [INF] * amount
    for a in range(1, amount + 1):
        for c in coins:
            if c <= a and dp[a - c] + 1 < dp[a]:
                dp[a] = dp[a - c] + 1
    return dp[amount] if dp[amount] != INF else -1


def coin_ways(coins, amount):
    """NUMBER of combinations (order does not matter): loop coins on the OUTSIDE."""
    dp = [1] + [0] * amount
    for c in coins:
        for a in range(c, amount + 1):
            dp[a] += dp[a - c]
    return dp[amount]


def knapsack(weights, values, cap):
    """0/1 knapsack: each item once. dp[c] = best value with capacity c. Iterate capacity DOWNWARD so an item is used once."""
    dp = [0] * (cap + 1)
    for w, v in zip(weights, values):
        for c in range(cap, w - 1, -1):
            dp[c] = max(dp[c], dp[c - w] + v)
    return dp[cap]


def lcs(a, b):
    """Longest common subsequence length (diff tools, DNA alignment). 2D table dp[i][j]."""
    dp = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            dp[i][j] = dp[i - 1][j - 1] + 1 if a[i - 1] == b[j - 1] else max(dp[i - 1][j], dp[i][j - 1])
    return dp[-1][-1]


def edit_distance(s, t):
    """Levenshtein: min inserts/deletes/replaces to turn s into t (spell check, fuzzy matching, dedupe)."""
    prev = list(range(len(t) + 1))
    for i in range(1, len(s) + 1):
        cur = [i] + [0] * len(t)
        for j in range(1, len(t) + 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (s[i - 1] != t[j - 1]))
        prev = cur                                    # only two rows kept: O(len(t)) memory
    return prev[-1]


def lis(nums):
    """Longest increasing subsequence, O(n^2) DP."""
    dp = [1] * len(nums)
    for i in range(len(nums)):
        for j in range(i):
            if nums[j] < nums[i]:
                dp[i] = max(dp[i], dp[j] + 1)
    return max(dp, default=0)


def max_subarray(nums):
    """Kadane: best sum of a contiguous run. State = best run ENDING here. O(n), O(1)."""
    best = cur = nums[0]
    for x in nums[1:]:
        cur = max(x, cur + x)
        best = max(best, cur)
    return best


def house_robber(vals):
    take, skip = 0, 0
    for v in vals:
        take, skip = skip + v, max(take, skip)
    return max(take, skip)


@lru_cache(maxsize=None)
def grid_paths(r, c):                                # top-down 2D: paths from the top-left to (r, c) moving right/down
    return 1 if r == 0 or c == 0 else grid_paths(r - 1, c) + grid_paths(r, c - 1)


def fib_naive(n):
    return n if n < 2 else fib_naive(n - 1) + fib_naive(n - 2)


if __name__ == "__main__":
    t = time.perf_counter(); fib_naive(30); naive = time.perf_counter() - t
    t = time.perf_counter(); fib_td(300); dp = time.perf_counter() - t
    print(f"1. fib: naive fib(30) {naive * 1000:.0f} ms (O(2^n)) vs memoized fib(300) {dp * 1e6:.0f} us (O(n)) | climb_stairs(10) = {climb_stairs(10)}")

    print("\n2. coin change: greedy vs DP")
    coins, amt = [1, 3, 4], 6
    greedy, rem = 0, amt
    for c in sorted(coins, reverse=True):
        greedy += rem // c; rem %= c
    print(f"   coins {coins}, amount {amt}: greedy takes {greedy} coins (4+1+1), DP finds {coin_change_min(coins, amt)} (3+3)")
    print("   min coins for 11 with [1,2,5]:", coin_change_min([1, 2, 5], 11), "| impossible case [2] -> 3:", coin_change_min([2], 3), "| ways to make 5 with [1,2,5]:", coin_ways([1, 2, 5], 5))

    print("\n3. knapsack (weights 1,3,4,5 values 1,4,5,7 capacity 7):", knapsack([1, 3, 4, 5], [1, 4, 5, 7], 7), "(expected 9: items 3+4)")
    print("4. LCS('ABCBDAB','BDCABA') =", lcs("ABCBDAB", "BDCABA"), "(expected 4) | edit_distance('kitten','sitting') =", edit_distance("kitten", "sitting"), "(expected 3)")
    print("5. LIS [10,9,2,5,3,7,101,18] =", lis([10, 9, 2, 5, 3, 7, 101, 18]), "(expected 4) | max subarray [-2,1,-3,4,-1,2,1,-5,4] =", max_subarray([-2, 1, -3, 4, -1, 2, 1, -5, 4]), "(expected 6)")
    print("6. house robber [2,7,9,3,1] =", house_robber([2, 7, 9, 3, 1]), "(expected 12) | grid paths 10x10 corner:", grid_paths(9, 9), "(expected 48620)")

    print("\n7. how to spot a DP problem: 'min/max/count the ways/is it possible', choices at each step, and brute force repeats work.")
    print("   Steps: state -> recurrence -> base case -> order of filling -> (optional) shrink memory to the previous row only.")
    print("   Top-down (lru_cache) is quickest to write and only computes needed states; bottom-up avoids recursion depth and is faster.")
    print("   Greedy vs DP: greedy is right only when a local best is always globally best (it failed on coins [1,3,4]); otherwise DP.")
    print("Real uses: diff/merge (LCS), fuzzy matching and spell check (edit distance), resource allocation (knapsack), text segmentation,")
    print("pricing/cost optimisation, Viterbi decoding in speech/NLP, caching decisions. In interviews it is common; in day-to-day backend it is rare:")
    print("know the recipe, reach for a library (rapidfuzz, difflib) when it exists.")
