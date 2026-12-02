"""Comprehensions, itertools, functools, collections: the 'batteries' for transforming data without hand-written loops.

Run:  python comprehensions_and_itertools.py   (stdlib only)
"""

import itertools as it
import operator
from collections import Counter, defaultdict, deque, ChainMap
from functools import lru_cache, partial, reduce

rows = [{"user": "ann", "team": "a", "amt": 30}, {"user": "bob", "team": "b", "amt": 20},
        {"user": "cy", "team": "a", "amt": 50}, {"user": "di", "team": "b", "amt": 5}]

print("1. comprehensions (list / dict / set / generator), with filter and nested")
print("  ", [r["user"] for r in rows if r["amt"] > 10])
print("  ", {r["user"]: r["amt"] for r in rows})
print("  ", {r["team"] for r in rows})
print("  ", [(a, b) for a in "xy" for b in (1, 2)], "| walrus:", [y for r in rows if (y := r["amt"] * 2) > 50])
print("   rule: if it needs 2+ conditions/levels or side effects, use a normal loop (readability wins)")

print("\n2. group / count with collections")
by_team = defaultdict(list)
for r in rows:
    by_team[r["team"]].append(r["user"])
print("   defaultdict:", dict(by_team))
print("   Counter:", Counter("mississippi").most_common(2), "| Counter of teams:", Counter(r["team"] for r in rows))
dq = deque(maxlen=3)
for n in range(6):
    dq.append(n)
print("   deque(maxlen=3) keeps the last 3 (O(1) both ends):", list(dq))
print("   ChainMap (layered config: CLI > env > defaults):", ChainMap({"port": 1}, {"port": 2, "host": "h"})["port"])

print("\n3. itertools (all lazy)")
print("   chain:", list(it.chain([1, 2], (3,), "a")))
print("   islice:", list(it.islice(it.count(10, 5), 4)), "| cycle:", list(it.islice(it.cycle("ab"), 5)))
print("   groupby needs SORTED input:", {k: [r["user"] for r in g] for k, g in it.groupby(sorted(rows, key=lambda r: r["team"]), key=lambda r: r["team"])})
print("   product:", list(it.product("ab", [1, 2])), "| permutations of 3 choose 2:", len(list(it.permutations(range(3), 2))), "| combinations:", list(it.combinations("abc", 2)))
print("   accumulate:", list(it.accumulate([1, 2, 3, 4])), "| pairwise:", list(it.pairwise([1, 2, 4, 7])))
print("   batched:", list(it.batched(range(7), 3)), "(3.12+)")
print("   zip_longest:", list(it.zip_longest("ab", [1, 2, 3], fillvalue="-")), "| zip(strict=True) catches length bugs")
print("   takewhile:", list(it.takewhile(lambda n: n < 3, range(10))), "| starmap:", list(it.starmap(pow, [(2, 3), (3, 2)])))

print("\n4. functools")
print("   reduce:", reduce(operator.add, [1, 2, 3, 4]), "| partial:", partial(int, base=2)("101"))
@lru_cache(maxsize=None)
def fib(n):
    return n if n < 2 else fib(n - 1) + fib(n - 2)
print("   lru_cache fib(80):", fib(80), fib.cache_info(), "(args must be hashable; cached results live until cleared, so mind memory/staleness)")

print("\n5. sorted / key / min / max / any / all / enumerate / zip")
print("   top spenders:", sorted(rows, key=operator.itemgetter("amt"), reverse=True)[0]["user"],
      "| max by key:", max(rows, key=lambda r: r["amt"])["user"], "| any >40:", any(r["amt"] > 40 for r in rows), "| all >1:", all(r["amt"] > 1 for r in rows))
print("   enumerate(start=1):", list(enumerate("ab", 1)), "| dict from zip:", dict(zip("ab", (1, 2))))
print("   sort is stable: sort by secondary key first, primary last, or use a tuple key (team, -amt):",
      [r["user"] for r in sorted(rows, key=lambda r: (r["team"], -r["amt"]))])

print("\nWhen: comprehension for simple map/filter | generator expression when feeding sum/any/join | itertools for streaming/batching |")
print("Counter/defaultdict for aggregation before reaching for pandas | pandas/SQL once data is big or relational.")
