"""dataclasses, NamedTuple, TypedDict, enum: pick the right 'record' type.

Run:  python dataclasses_and_namedtuples.py   (stdlib only)
"""

import sys
from dataclasses import FrozenInstanceError, asdict, dataclass, field, replace
from enum import Enum, IntEnum, StrEnum, auto
from typing import NamedTuple

print("1. dataclass: auto __init__, __repr__, __eq__ from annotated fields")
@dataclass
class User:
    id: int
    name: str
    tags: list[str] = field(default_factory=list)       # NEVER `= []`: dataclasses raise ValueError for mutable defaults
    active: bool = True
u = User(1, "ann")
print("  ", u, "| equal:", u == User(1, "ann"), "| asdict:", asdict(u))
try:
    @dataclass
    class Bad:
        xs: list = []
except ValueError as e:
    print("   mutable default ->", e)

print("\n2. frozen (immutable, hashable), slots (smaller), order, __post_init__ validation, replace")
@dataclass(frozen=True, slots=True, order=True)
class Money:
    amount: int
    currency: str = "USD"
    def __post_init__(self):
        if self.amount < 0:
            raise ValueError("negative")
m = Money(5)
try:
    m.amount = 6
except FrozenInstanceError as e:
    print("   frozen:", type(e).__name__)
print("   hashable:", len({m, Money(5)}), "| sortable:", sorted([Money(9), Money(2)]), "| replace:", replace(m, amount=7))
try:
    Money(-1)
except ValueError as e:
    print("   __post_init__ validation:", e)

print("\n3. field options: init=False, repr=False, compare=False, kw_only")
@dataclass(kw_only=True)
class Job:
    name: str
    secret: str = field(default="", repr=False)         # keep secrets out of logs
    attempts: int = field(default=0, compare=False)
print("  ", Job(name="x", secret="tok"))

print("\n4. NamedTuple: an immutable, tuple-compatible record (unpackable, indexable)")
class Point(NamedTuple):
    x: float
    y: float = 0.0
p = Point(1, 2)
x, y = p
print("  ", p, p[0], p.x, x + y, "| _asdict:", p._asdict(), "| _replace:", p._replace(x=9))

print("\n5. memory: tuples/slots are lighter than normal objects")
@dataclass
class Plain:
    a: int; b: int
@dataclass(slots=True)
class Slim:
    a: int; b: int
print("   instance + __dict__ bytes:", sys.getsizeof(Plain(1, 2)) + sys.getsizeof(Plain(1, 2).__dict__), "| slots:", sys.getsizeof(Slim(1, 2)), "| tuple:", sys.getsizeof((1, 2)))

print("\n6. enum: a closed set of named constants (statuses, roles). StrEnum compares/serialises as a string")
class Status(StrEnum):
    PENDING = auto()
    DONE = auto()
class Level(IntEnum):
    LOW = 1
    HIGH = 2
print("  ", Status.DONE, Status.DONE == "done", Status("pending"), list(Status), "| IntEnum:", Level.HIGH > Level.LOW)
try:
    Status("nope")
except ValueError as e:
    print("   invalid value ->", e)

print("\n7. which one?")
print("""   dataclass          -> default choice for internal domain objects (mutable or frozen)
   NamedTuple         -> small immutable record you also want to unpack / use as dict key / return from functions
   TypedDict          -> typing a dict you receive as JSON (no runtime class)
   Pydantic BaseModel -> data from OUTSIDE (HTTP bodies, env, LLM output): validates + coerces + serialises
   plain dict         -> truly dynamic keys
   Enum               -> fixed choices instead of magic strings""")
print("Gotchas: dataclass does NOT validate types | mutable default needs default_factory | eq=True without frozen makes it unhashable.")
