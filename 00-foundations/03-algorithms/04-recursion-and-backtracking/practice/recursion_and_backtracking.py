"""Recursion and backtracking: a function that solves a smaller version of itself, plus 'try, recurse, UNDO'.

Every recursion needs a BASE CASE and progress toward it. Python limits depth (default 1000 frames) and does no tail-call
optimisation, so deep linear recursion becomes a loop or an explicit stack. Backtracking = DFS over choices, pruning dead ends.
Run:  python recursion_and_backtracking.py   (stdlib only)
"""

import sys
import time
from functools import lru_cache


def factorial(n):
    return 1 if n <= 1 else n * factorial(n - 1)             # base case, then shrink


def sum_nested(x):
    """Recursion fits recursive data: arbitrarily nested lists (think JSON, file trees, ASTs)."""
    return x if isinstance(x, int) else sum(sum_nested(i) for i in x)


def flatten(x):
    for i in x:
        if isinstance(i, list):
            yield from flatten(i)
        else:
            yield i


def hanoi(n, a="A", b="B", c="C", moves=None):
    moves = [] if moves is None else moves
    if n:
        hanoi(n - 1, a, c, b, moves); moves.append((a, c)); hanoi(n - 1, b, a, c, moves)
    return moves


def power_set(items):
    """All subsets: each element is either in or out (2^n results)."""
    res = []
    def go(i, cur):
        if i == len(items):
            res.append(cur[:]); return
        go(i + 1, cur)                                       # skip it
        cur.append(items[i]); go(i + 1, cur); cur.pop()      # take it, recurse, UNDO (backtrack)
    go(0, [])
    return res


def permutations(items):
    res, used, cur = [], [False] * len(items), []
    def go():
        if len(cur) == len(items):
            res.append(cur[:]); return
        for i, x in enumerate(items):
            if not used[i]:
                used[i] = True; cur.append(x)                # choose
                go()                                         # explore
                cur.pop(); used[i] = False                   # un-choose
    go()
    return res


def combination_sum(cands, target):
    """Numbers (reusable) that add to target. Pruning: stop as soon as the running sum exceeds target."""
    cands, res = sorted(cands), []
    def go(start, cur, remaining):
        if remaining == 0:
            res.append(cur[:]); return
        for i in range(start, len(cands)):
            if cands[i] > remaining:
                break                                        # PRUNE: sorted, so every later candidate is too big as well
            cur.append(cands[i]); go(i, cur, remaining - cands[i]); cur.pop()
    go(0, [], target)
    return res


def n_queens(n):
    """Place n queens with no attacks. Backtracking with column/diagonal sets prunes almost the whole search tree."""
    cols, d1, d2, board, out = set(), set(), set(), [], []
    def go(r):
        if r == n:
            out.append(board[:]); return
        for c in range(n):
            if c in cols or (r - c) in d1 or (r + c) in d2:
                continue
            cols.add(c); d1.add(r - c); d2.add(r + c); board.append(c)
            go(r + 1)
            board.pop(); cols.remove(c); d1.remove(r - c); d2.remove(r + c)
    go(0)
    return out


def solve_sudoku_row_demo():
    """Tiny constraint example: fill a 4-digit row so no digit repeats and a given digit stays fixed."""
    row, sols = [0, 3, 0, 0], []
    def go(i):
        if i == 4:
            sols.append(row[:]); return
        if row[i]:
            go(i + 1); return
        for d in range(1, 5):
            if d not in row:
                row[i] = d; go(i + 1); row[i] = 0
    go(0)
    return sols


def fib_naive(n):
    return n if n < 2 else fib_naive(n - 1) + fib_naive(n - 2)

@lru_cache(maxsize=None)
def fib_memo(n):
    return n if n < 2 else fib_memo(n - 1) + fib_memo(n - 2)


if __name__ == "__main__":
    print("1. basics: factorial(10) =", factorial(10), "| sum_nested =", sum_nested([1, [2, [3, 4]], 5]), "| flatten =", list(flatten([1, [2, [3, [4]]], 5])))
    print("   hanoi(3) takes", len(hanoi(3)), "moves (2^n - 1); hanoi(10):", len(hanoi(10)))

    print("\n2. Python's recursion limit:", sys.getrecursionlimit())
    try:
        factorial(5000)
    except RecursionError as e:
        print("   factorial(5000) ->", type(e).__name__, "(no tail-call optimisation; convert to a loop or explicit stack)")
    def fact_loop(n):
        r = 1
        for i in range(2, n + 1):
            r *= i
        return r
    print("   loop version handles it: 5000! has", fact_loop(5000).bit_length(), "bits (str() of it would hit the 4300-digit int->str safety limit)")

    print("\n3. backtracking = choose -> explore -> UNDO")
    print("   subsets of [1,2,3]:", power_set([1, 2, 3]))
    print("   permutations of abc:", ["".join(p) for p in permutations(list("abc"))], "| 6 items ->", len(permutations(list(range(6)))), "(n! grows fast)")
    print("   combination sum 7 from [2,3,6,7]:", combination_sum([2, 3, 6, 7], 7))
    print("   row puzzle [0,3,0,0] fill 1-4 uniquely:", solve_sudoku_row_demo())

    print("\n4. N-Queens: pruning makes it feasible")
    for n in (4, 6, 8):
        t = time.perf_counter(); sols = n_queens(n)
        print(f"   n={n}: {len(sols):>3} solutions in {(time.perf_counter() - t) * 1000:6.1f} ms" + (f" | first: {sols[0]}" if n == 4 else ""))

    print("\n5. overlapping subproblems -> memoize (this leads straight into dynamic programming)")
    t = time.perf_counter(); fib_naive(27); naive = time.perf_counter() - t
    t = time.perf_counter(); fib_memo(27); memo = time.perf_counter() - t
    print(f"   fib(27): naive {naive * 1000:.1f} ms vs memoized {memo * 1e6:.0f} us | calls cached: {fib_memo.cache_info().currsize}")

    print("\nRecipe: 1) define what the function returns for the SMALLEST input (base case) 2) assume it works for smaller inputs, combine")
    print("3) make sure each call gets strictly smaller. Backtracking adds: mutate shared state, recurse, restore it, and prune early.")
    print("Where it shows up: tree/graph traversal, parsers, JSON walkers, directory scans, permutations/search problems, constraint solvers, agent planning.")
    print("Bites: missing base case (RecursionError) | mutating a shared list without undo | appending `cur` instead of `cur[:]` (all results alias)")
    print("| exponential blowup without memoization or pruning.")
