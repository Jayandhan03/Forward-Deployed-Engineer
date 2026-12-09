"""Functional thinking: pure functions, immutability, higher-order functions, pipelines, and pushing side effects to the edges.

Pure function = same inputs always give same output AND no side effects (no I/O, no mutation of arguments/globals, no clock/random).
Pure code is trivially testable, safe to cache, safe to run in parallel, and easy to reason about.
Run:  python functional_thinking.py   (stdlib only)
"""

import functools
import itertools
from dataclasses import dataclass, replace
from types import MappingProxyType

print("1. pure vs impure")
tax_rate = 0.2
def total_impure(prices):                      # depends on a global that can change; mutates its argument
    prices.append(0)
    return sum(prices) * (1 + tax_rate)
def total_pure(prices, rate):                  # everything it needs is a parameter; returns a new value
    return sum(prices) * (1 + rate)
p = [10, 20]
print("   impure mutated my list:", (total_impure(p), p), "| pure:", total_pure([10, 20], 0.2), "(same input -> same output, always)")

print("\n2. immutability: build NEW values instead of editing old ones (no spooky action at a distance)")
@dataclass(frozen=True)
class User:
    name: str
    tags: tuple = ()
u1 = User("ann")
u2 = replace(u1, tags=u1.tags + ("admin",))
print("   old:", u1, "| new:", u2)
cfg = MappingProxyType({"debug": False})
try:
    cfg["debug"] = True
except TypeError as e:
    print("   read-only mapping ->", e)
orig = [3, 1, 2]
print("   sorted() returns a new list:", sorted(orig), orig, "| list.sort() mutates in place:", end=" "); orig.sort(); print(orig)

print("\n3. higher-order functions: functions as values (pass, return, compose)")
def apply_twice(f, x): return f(f(x))
def multiplier(k): return lambda x: x * k       # returns a function (closure)
print("   apply_twice(multiplier(3), 2) =", apply_twice(multiplier(3), 2))
orders = [{"id": 1, "amt": 50, "paid": True}, {"id": 2, "amt": 20, "paid": False}, {"id": 3, "amt": 80, "paid": True}]
paid_total = sum(o["amt"] for o in orders if o["paid"])
print("   map/filter/reduce as comprehensions:", paid_total, "| sorted by key:", [o["id"] for o in sorted(orders, key=lambda o: -o["amt"])])
print("   functools.reduce:", functools.reduce(lambda acc, o: acc + o["amt"], orders, 0), "| partial:", functools.partial(pow, 2)(10))

print("\n4. pipelines: small pure steps composed left to right")
def compose(*fns):
    return lambda x: functools.reduce(lambda acc, f: f(acc), fns, x)
clean = compose(str.strip, str.lower, lambda s: " ".join(s.split()))
print("   ", repr(clean("  Hello    WORLD  ")))
lines = ["ok 1", "err 2", "ok 3", "err 4"]
errors = (int(l.split()[1]) for l in lines if l.startswith("err"))       # lazy generator pipeline: nothing runs until consumed
print("   lazy generator pipeline:", list(errors), "(good for streams and files)")
print("   itertools toolbox:", list(itertools.accumulate([1, 2, 3, 4])), list(itertools.islice(itertools.count(5), 3)))

print("\n5. memoisation is only safe for pure functions")
calls = []
@functools.cache
def slow_square(n):
    calls.append(n); return n * n
slow_square(9); slow_square(9)
print("   2 calls, computed", len(calls), "time(s). Caching an impure function (clock, DB read) returns stale results.")

print("\n6. functional core, imperative shell: pure logic in the middle, side effects (DB, HTTP, clock, print) at the edges")
def decide_discount(order_total, is_vip, today_weekday):        # PURE: the business rule. Test with plain asserts, no mocks.
    pct = 10 if is_vip else 0
    if today_weekday == 4:
        pct += 5
    return order_total * (100 - pct) // 100
assert decide_discount(1000, True, 4) == 850 and decide_discount(1000, False, 1) == 1000
print("   decide_discount tested with zero mocks/fixtures: OK")
def handler(order_id, db, clock):                                # SHELL: does the I/O, passes plain values to the core
    order = db[order_id]
    return decide_discount(order["total"], order["vip"], clock())
print("   shell result:", handler(7, {7: {"total": 1000, "vip": True}}, clock=lambda: 4))

print("\n7. Python is multi-paradigm: use functional style where it clarifies, not everywhere")
print("   good fit: data transformation, validation rules, config building, parallel/cached computations, test-friendly business logic")
print("   poor fit: deep recursion (no tail-call optimisation), heavy per-item copying of big structures, I/O-heavy orchestration, long reduce chains")
print("   readable beats clever: a for-loop is often clearer than a 4-level nested lambda/reduce.")
print("Habits: avoid mutating arguments | return new values | inject time/randomness/IO as parameters | keep functions small with one job.")
print("Where it pays: easy tests, safe concurrency (no shared mutable state), reproducible AI pipelines (pure data transforms), fewer 'who changed this?' bugs.")
