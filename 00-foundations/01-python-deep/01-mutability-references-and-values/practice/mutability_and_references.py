"""Mutability, references and values: names are labels on objects, not boxes holding values.

`a = b` never copies; it makes a second label on the SAME object. Mutating through one label is visible through the other.
Run:  python mutability_and_references.py   (stdlib only)
"""

import copy
import sys

print("1. names are references; is vs ==")
a = [1, 2, 3]
b = a
b.append(4)
print("   a after b.append(4):", a, "| same object:", a is b, "| id equal:", id(a) == id(b))
c = [1, 2, 3, 4]
print("   equal but distinct:", a == c, a is c, "(== compares values, `is` compares identity; use `is` only for None/True/False)")

print("\n2. mutable vs immutable")
s = "hi"
t = s
s += "!"                                     # strings are immutable: += builds a NEW string and rebinds s
print("   s:", s, "| t unchanged:", t)
tup = (1, [2, 3])
tup[1].append(99)                            # the tuple's slots are fixed, but the list inside is still mutable
print("   tuple holding a list can still change:", tup)
print("   immutable (safe dict keys/set members): int float str bytes tuple frozenset | mutable: list dict set bytearray")

print("\n3. function arguments: 'pass by object reference'")
def add_item(lst):
    lst.append("x")                          # mutates caller's object
def rebind(lst):
    lst = ["new"]                            # only rebinds the local label
mine = []
add_item(mine); rebind(mine)
print("   after add_item + rebind:", mine, "(mutation leaks out, rebinding does not)")

print("\n4. THE classic bug: mutable default argument (evaluated ONCE at def time)")
def bad(x, acc=[]):
    acc.append(x); return acc
def good(x, acc=None):
    acc = [] if acc is None else acc
    acc.append(x); return acc
print("   bad :", bad(1), bad(2), "<- shared list across calls")
print("   good:", good(1), good(2))

print("\n5. copies: shallow vs deep")
orig = {"tags": ["a", "b"], "n": 1}
shallow = orig.copy()                        # also dict(orig), orig[:] for lists, copy.copy
deep = copy.deepcopy(orig)
orig["tags"].append("c")
print("   shallow shares nested list:", shallow["tags"], "| deep is independent:", deep["tags"])
row = [[0] * 2] * 3                          # 3 references to ONE inner list
row[0][0] = 9
print("   [[0]*2]*3 gotcha:", row, "-> use [[0]*2 for _ in range(3)]")

print("\n6. interning: small ints and some strings are shared (an implementation detail; never rely on `is` for values)")
x, y = 256, 256
print("   256 is 256:", x is y, "| equality is what you want:", x == y)

print("\n7. reference counts: when it hits 0 the object is freed immediately (CPython)")
obj = object()
print("   refcount of obj (the +1 is the getrefcount argument itself):", sys.getrefcount(obj))
holder = [obj, obj]
print("   after two more references:", sys.getrefcount(obj))

print("\n8. hashability: only immutables are safe keys, because the hash must not change")
try:
    {[1, 2]: "v"}
except TypeError as e:
    print("   list as dict key ->", e)

print("\nRules: never use a mutable default | copy when you must not share (deepcopy for nested) | `is` only for None |")
print("in APIs, don't mutate arguments unless documented | prefer returning new values (tuples, frozen dataclasses).")
