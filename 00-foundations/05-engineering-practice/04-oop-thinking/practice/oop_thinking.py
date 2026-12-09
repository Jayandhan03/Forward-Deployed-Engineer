"""OOP thinking in Python: use classes when you have STATE + BEHAVIOUR that must stay consistent; otherwise a function is enough.

Key ideas: encapsulation (protect invariants), composition over inheritance ("has-a" beats "is-a"), program to an interface
(Protocol / duck typing), polymorphism instead of if/elif chains, and keep classes small and focused.
Run:  python oop_thinking.py   (stdlib only)
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Protocol


print("1. encapsulation: the class guards its INVARIANT (balance never negative); callers can't bypass it")
class Account:
    def __init__(self, balance=0):
        self._balance = 0                         # leading underscore = 'internal by convention' (Python has no true private)
        self.deposit(balance)
    @property
    def balance(self):                            # read-only view
        return self._balance
    def deposit(self, amount):
        if amount < 0:
            raise ValueError("amount must be >= 0")
        self._balance += amount
    def withdraw(self, amount):
        if amount > self._balance:
            raise ValueError("insufficient funds")
        self._balance -= amount
a = Account(100); a.withdraw(30)
try:
    a.withdraw(500)
except ValueError as e:
    print("   balance", a.balance, "| invalid withdrawal ->", e)
try:
    a.balance = 5
except AttributeError as e:
    print("   cannot set read-only property ->", e)

print("\n2. inheritance trap vs composition")
class Engine:
    def start(self): return "engine on"
class Logger:
    def log(self, m): return f"[log] {m}"
class CarInherit(Engine, Logger):                # BAD: a car IS-NOT an engine or a logger; mixins pile up, behaviour is tangled
    pass
class Car:                                       # GOOD: a car HAS an engine and a logger; swap either without touching Car
    def __init__(self, engine, logger):
        self.engine, self.logger = engine, logger
    def start(self):
        return self.logger.log(self.engine.start())
class ElectricMotor:
    def start(self): return "silent motor on"
print("   inherit:", CarInherit().start(), "| compose:", Car(Engine(), Logger()).start(), "|", Car(ElectricMotor(), Logger()).start())
print("   use inheritance for a genuine 'is-a' with shared behaviour and a stable base; default to composition.")

print("\n3. polymorphism replaces if/elif chains: add a type by adding a class, not by editing every conditional")
def area_bad(shape):
    if shape["kind"] == "circle": return 3.14159 * shape["r"] ** 2
    if shape["kind"] == "rect": return shape["w"] * shape["h"]
    raise ValueError("unknown shape")           # every new shape edits this function (and every other like it)
class Shape(ABC):
    @abstractmethod
    def area(self): ...
@dataclass
class Circle(Shape):
    r: float
    def area(self): return 3.14159 * self.r ** 2
@dataclass
class Rect(Shape):
    w: float; h: float
    def area(self): return self.w * self.h
print("   total area:", round(sum(s.area() for s in [Circle(1), Rect(2, 3)]), 2), "| ABC can't be instantiated:", end=" ")
try:
    Shape()
except TypeError as e:
    print("TypeError")

print("\n4. interfaces in Python: Protocol = structural typing (no inheritance needed, just the right methods)")
class Notifier(Protocol):
    def send(self, to: str, msg: str) -> None: ...
class EmailNotifier:
    def send(self, to, msg): print(f"   email to {to}: {msg}")
class SlackNotifier:
    def send(self, to, msg): print(f"   slack to {to}: {msg}")
def alert(n: Notifier, who):                     # depends on the SHAPE, not a concrete class
    n.send(who, "deploy finished")
alert(EmailNotifier(), "ann"); alert(SlackNotifier(), "#ops")

print("\n5. special methods make your objects feel built-in (see 01-python-deep/02): __repr__, __eq__, __iter__, __enter__")
@dataclass(frozen=True)
class Money:
    cents: int
    cur: str = "USD"
    def __add__(self, o):
        assert self.cur == o.cur, "currency mismatch"
        return Money(self.cents + o.cents, self.cur)
print("  ", Money(150) + Money(250), "| value objects: immutable, compared by value, no identity")

print("\n6. when a CLASS helps vs when it hurts")
@dataclass
class Cart:
    items: list = field(default_factory=list)
    def add(self, name, cents): self.items.append((name, cents))
    def total(self): return sum(c for _, c in self.items)
c = Cart(); c.add("pen", 150); c.add("book", 1200)
print("   class earns its keep: state (items) + behaviour (add/total) + invariants:", c.total())
class StringHelper:                              # BAD: no state, just a namespace
    @staticmethod
    def shout(s): return s.upper() + "!"
def shout(s): return s.upper() + "!"             # GOOD: a plain function (modules are namespaces)
print("   a class with only static methods is just a module; Java-style getters/setters and deep hierarchies are not idiomatic Python.")

print("\n7. state machines and objects with lifecycle fit classes (connection pools, clients, sessions, agents):")
class Connection:
    def __init__(self): self.open = False
    def __enter__(self): self.open = True; return self
    def __exit__(self, *exc): self.open = False
with Connection() as conn:
    inside = conn.open
print("   open inside the with:", inside, "| after:", conn.open)

print("\nHeuristics: does it have state that must stay valid? -> class | just transforms input to output? -> function | need to swap")
print("implementations (DB, LLM provider, payment gateway)? -> Protocol + dependency injection | deep inheritance (>2 levels)? -> flatten with composition |")
print("big class doing many things? -> split by responsibility (see 07). Law of Demeter: talk to your friends, not to friends of friends (a.b.c.d()).")
