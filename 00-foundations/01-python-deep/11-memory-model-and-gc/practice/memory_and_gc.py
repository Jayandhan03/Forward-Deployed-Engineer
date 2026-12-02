"""Python memory model: reference counting + a cycle collector, memory measurement, leaks and how to find them.

CPython frees an object the moment its refcount hits 0. Reference CYCLES (a -> b -> a) never hit 0, so a generational
garbage collector scans for them periodically.
Run:  python memory_and_gc.py   (stdlib only)
"""

import gc
import sys
import tracemalloc
import weakref

print("1. refcounting: freed immediately when the last reference goes")
class Res:
    def __init__(self, name): self.name = name
    def __del__(self): print(f"   {self.name} freed")
r = Res("A")
print("   deleting last reference ->", end="\n")
del r

print("\n2. cycles: refcounts never reach 0, only the cycle collector can free them")
a, b = Res("cycle-a"), Res("cycle-b")
a.other, b.other = b, a
del a, b
print("   after del: nothing printed yet (still referenced by each other)")
print("   gc.collect() found", gc.collect(), "unreachable objects:")

print("\n3. generations: gc.get_threshold() ->", gc.get_threshold(), "(young objects are scanned often, old ones rarely)")
print("   counts now:", gc.get_count(), "| gc.disable() is used by some servers (Instagram) to avoid pauses; rarely a good idea")

print("\n4. sizes: sys.getsizeof is SHALLOW (container only, not what it points to)")
print("   int:", sys.getsizeof(1), "| str 'a':", sys.getsizeof("a"), "| empty list:", sys.getsizeof([]), "| list of 1000 ints:", sys.getsizeof(list(range(1000))), "(just the pointers)")
print("   dict:", sys.getsizeof({}), "| set:", sys.getsizeof(set()), "| tuple(1,2):", sys.getsizeof((1, 2)))

print("\n5. find where memory goes: tracemalloc")
tracemalloc.start()
cache = {i: "x" * 100 for i in range(20_000)}
snap = tracemalloc.take_snapshot()
top = snap.statistics("lineno")[0]
print(f"   top allocation: {top.traceback[0].filename.split(chr(92))[-1]}:{top.traceback[0].lineno} -> {top.size / 1e6:.1f} MB")
tracemalloc.stop()

print("\n6. classic leak: an unbounded module-level cache/list. Fix: bounded cache (lru_cache(maxsize), TTL) or weak references")
class Big:
    pass
strong = {}
weak = weakref.WeakValueDictionary()
obj = Big()
strong["k"], weak["k"] = obj, obj
del obj
print("   after del obj: strong dict still keeps it alive:", "k" in strong, "| weak entry still there too:", "k" in weak)
del strong["k"]
print("   after removing strong ref: weak dict entry gone:", "k" not in weak, "(weakrefs don't keep objects alive)")

print("\n7. memory reuse: freed memory goes back to Python's allocator (pymalloc), not always to the OS, so RSS may not shrink")
print("   reduce footprint: generators instead of lists | __slots__ | array/numpy for numbers | process in chunks | del big refs |")
print("   in long-running workers, restart after N jobs (Celery --max-tasks-per-child, gunicorn --max-requests) to cap slow leaks")

print("\n8. mutable default / closure / global registry / exception tracebacks holding frames / logging handlers / lru_cache on methods = usual leak sources")
print("   (lru_cache on a METHOD holds `self` forever: cache on a module function or use cached_property.)")

print("\nTools: tracemalloc (stdlib) | memory_profiler | objgraph | pympler | py-spy dump | `gc.get_objects()` counts by type.")
