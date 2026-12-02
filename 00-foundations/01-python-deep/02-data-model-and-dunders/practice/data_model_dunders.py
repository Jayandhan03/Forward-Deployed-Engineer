"""The Python data model: dunder methods let YOUR classes work with len(), +, ==, for, with, print, sorted, [] ...

Syntax calls a hook: len(x) -> x.__len__(), a + b -> a.__add__(b), x[i] -> x.__getitem__(i), f() -> f.__call__().
Run:  python data_model_dunders.py   (stdlib only)
"""

from functools import total_ordering


class Vec:
    def __init__(self, x, y):
        self.x, self.y = x, y
    def __repr__(self):                       # for developers: unambiguous, ideally eval-able. Used in logs, REPL, tracebacks
        return f"Vec({self.x}, {self.y})"
    def __str__(self):                        # for users: print(v), f"{v}"
        return f"<{self.x}, {self.y}>"
    def __add__(self, other):
        if not isinstance(other, Vec):
            return NotImplemented             # lets Python try the other side / raise a clean TypeError
        return Vec(self.x + other.x, self.y + other.y)
    def __mul__(self, k):
        return Vec(self.x * k, self.y * k)
    __rmul__ = __mul__                        # 3 * v
    def __eq__(self, other):
        return isinstance(other, Vec) and (self.x, self.y) == (other.x, other.y)
    def __hash__(self):                       # define __eq__ => must define __hash__ to stay usable in sets/dict keys
        return hash((self.x, self.y))
    def __bool__(self):
        return bool(self.x or self.y)
    def __abs__(self):
        return (self.x ** 2 + self.y ** 2) ** 0.5
    def __iter__(self):                       # enables unpacking: x, y = v
        yield self.x; yield self.y


class Deck:
    """A sequence: __len__ + __getitem__ gives you indexing, slicing, iteration, `in`, reversed(), random.choice()."""
    def __init__(self):
        self._cards = [f"{r}{s}" for s in "SH" for r in "A23"]
    def __len__(self):
        return len(self._cards)
    def __getitem__(self, i):
        return self._cards[i]


@total_ordering                               # define __eq__ and ONE of < <= > >=, get the rest
class Version:
    def __init__(self, s):
        self.parts = tuple(int(p) for p in s.split("."))
    def __eq__(self, o):
        return self.parts == o.parts
    def __lt__(self, o):
        return self.parts < o.parts
    def __repr__(self):
        return "Version('" + ".".join(map(str, self.parts)) + "')"


class Counter:
    def __init__(self):
        self.n = 0
    def __call__(self, step=1):               # instances become callable (stateful functions, many decorators/middleware)
        self.n += step
        return self.n


class Temp:
    """Attribute hooks: __getattr__ runs only when normal lookup FAILS; __setattr__ runs on every assignment."""
    def __init__(self):
        object.__setattr__(self, "_c", 0)
    @property
    def f(self):                              # property = a computed attribute with validation
        return self._c * 9 / 5 + 32
    @f.setter
    def f(self, v):
        self._c = (v - 32) * 5 / 9
    def __getattr__(self, name):
        raise AttributeError(f"Temp has no attribute {name!r}")


class Slotted:
    __slots__ = ("a", "b")                    # no per-instance __dict__: less memory, blocks accidental new attributes
    def __init__(self):
        self.a, self.b = 1, 2


if __name__ == "__main__":
    v, w = Vec(1, 2), Vec(3, 4)
    print("1. repr vs str:", repr(v), "|", str(v), "|", f"{v!r}")
    print("2. operators:", v + w, "|", 3 * v, "|", abs(w), "|", v == Vec(1, 2), "|", len({v, Vec(1, 2)}), "unique in a set")
    x, y = v
    print("3. unpacking via __iter__:", x, y, "| bool(Vec(0,0)) =", bool(Vec(0, 0)))
    try:
        v + 5
    except TypeError as e:
        print("   v + 5 ->", e, "(because __add__ returned NotImplemented)")

    d = Deck()
    print("\n4. sequence protocol:", len(d), d[0], d[-1], d[1:3], "| 'AS' in deck:", "AS" in d, "| iterate:", list(d)[:2], "| reversed:", next(reversed(d)))
    print("5. ordering:", sorted([Version("1.10.0"), Version("1.2.0"), Version("1.9.5")]), "| 1.2.0 < 1.10.0:", Version("1.2.0") < Version("1.10.0"), "(numeric, not string, compare)")
    c = Counter()
    c(); c(5)
    print("6. callable object:", c.n, "| callable(c):", callable(c))
    t = Temp(); t.f = 212
    print("7. property:", round(t._c), "C from 212F | missing attr ->", end=" ")
    try:
        t.nope
    except AttributeError as e:
        print(e)
    s = Slotted()
    try:
        s.c = 3
    except AttributeError as e:
        print("8. __slots__ blocks new attrs:", e)

    print("\nOthers to know: __enter__/__exit__ (with) | __iter__/__next__ | __getitem__/__setitem__ | __contains__ | __lt__ |")
    print("__init_subclass__ | __class_getitem__ (list[int]) | __del__ (avoid) | `dir(obj)` shows what an object supports.")
    print("Rule: implement the protocol, not inheritance. Quack like a list => work with every function that takes a list.")
