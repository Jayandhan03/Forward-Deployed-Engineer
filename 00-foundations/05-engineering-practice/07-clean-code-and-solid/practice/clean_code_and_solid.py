"""Clean code and SOLID by before/after: each principle shown as a smell, the fix, and the benefit.

Clean code = code a teammate (or you in 6 months) understands fast: honest names, small functions with one job, no surprises,
no duplication of KNOWLEDGE, errors handled explicitly, comments that explain WHY.
SOLID = five design guidelines. Guidelines, not laws: apply them when a specific pain shows up.
Run:  python clean_code_and_solid.py   (stdlib only)
"""

from dataclasses import dataclass
from typing import Protocol

print("1. NAMES and small functions: before / after")
def f(d, t):                                                  # BEFORE: what is d? what is t? what does it return?
    r = []
    for x in d:
        if x[2] > t and x[3] == 1:
            r.append(x[0])
    return r
@dataclass
class Order:
    id: str; customer: str; total: int; is_paid: bool
def ids_of_paid_orders_above(orders: list[Order], min_total: int) -> list[str]:        # AFTER: reads like the requirement
    return [o.id for o in orders if o.is_paid and o.total > min_total]
orders = [Order("a1", "ann", 500, True), Order("b2", "bob", 900, False), Order("c3", "cy", 1200, True)]
print("   ", f([("a1", "ann", 500, 1), ("b2", "bob", 900, 0), ("c3", "cy", 1200, 1)], 400), "==", ids_of_paid_orders_above(orders, 400))

print("\n2. GUARD CLAUSES instead of deep nesting; no magic numbers; return early")
MAX_ITEMS = 10
def ship_bad(order):
    if order is not None:
        if order["items"]:
            if len(order["items"]) <= 10:
                if order["paid"]:
                    return "shipped"
                else:
                    return "unpaid"
            else:
                return "too many"
        else:
            return "empty"
    else:
        return "no order"
def ship(order):
    if order is None: return "no order"
    if not order["items"]: return "empty"
    if len(order["items"]) > MAX_ITEMS: return "too many"
    if not order["paid"]: return "unpaid"
    return "shipped"
o = {"items": [1], "paid": True}
print("   same behaviour:", ship_bad(o) == ship(o) == "shipped", "| flat code: the happy path is the last line")

print("\n3. DRY means one source of TRUTH for each piece of knowledge (not 'never type the same text twice')")
print("   duplicated tax-rate logic in 3 places = 3 bugs waiting; two similar-looking functions with different reasons to change should stay separate")

print("\n4. S - Single Responsibility: a module/class has ONE reason to change")
class ReportBad:
    def __init__(self, rows): self.rows = rows
    def compute(self): return sum(self.rows)
    def to_html(self): return f"<b>{self.compute()}</b>"       # change in math AND change in formatting both edit this class
    def save(self, path): open(path, "w").write(self.to_html())  # ...and storage too
def compute_total(rows): return sum(rows)                      # business rule
def render_html(total): return f"<b>{total}</b>"               # presentation
print("   split into compute_total / render_html / save: ", render_html(compute_total([1, 2, 3])), "(each tested and changed independently)")

print("\n5. O - Open/Closed: extend by ADDING code, not by editing working code")
class Discount(Protocol):
    def apply(self, total: int) -> int: ...
class NoDiscount:
    def apply(self, total): return total
class Percent:
    def __init__(self, pct): self.pct = pct
    def apply(self, total): return total * (100 - self.pct) // 100
class FlatOff:
    def __init__(self, cents): self.cents = cents
    def apply(self, total): return max(0, total - self.cents)
def final_price(total: int, d: Discount) -> int: return d.apply(total)       # never edited when a new discount arrives
print("   ", [final_price(1000, d) for d in (NoDiscount(), Percent(10), FlatOff(250))])

print("\n6. L - Liskov Substitution: a subclass must work anywhere its parent does (don't strengthen preconditions or break promises)")
class Bird:
    def move(self): return "moves"
class Sparrow(Bird):
    def fly(self): return "flies"
class PenguinBad(Sparrow):
    def fly(self): raise NotImplementedError("penguins can't fly")   # violates the contract callers expect from Sparrow
print("   if code calls bird.fly() on every Sparrow, PenguinBad breaks it. Model capabilities (Flyer protocol), not a leaky hierarchy.")
try:
    PenguinBad().fly()
except NotImplementedError as e:
    print("   ->", e)

print("\n7. I - Interface Segregation: small, focused interfaces; don't force callers to depend on methods they don't use")
class Reader(Protocol):
    def read(self) -> str: ...
class Writer(Protocol):
    def write(self, s: str) -> None: ...
def copy_all(src: Reader, dst: Writer): dst.write(src.read())     # needs only read() and write(), not a fat 'FileManager'
class Mem:
    def __init__(self, s=""): self.s = s
    def read(self): return self.s
    def write(self, s): self.s += s
dst = Mem(); copy_all(Mem("data"), dst)
print("   copied:", dst.s)

print("\n8. D - Dependency Inversion: high-level logic depends on an abstraction; details are injected")
class SignupService:
    def __init__(self, mailer):                                    # injected: could be SMTP, SES, or a test fake
        self.mailer = mailer
    def signup(self, email):
        self.mailer.send(email, "Welcome!"); return "ok"
class FakeMailer:
    def __init__(self): self.sent = []
    def send(self, to, body): self.sent.append((to, body))
fm = FakeMailer(); SignupService(fm).signup("a@x.com")
print("   test with a fake mailer, nothing sent for real:", fm.sent, "| FastAPI Depends() is this principle")

print("\n9. comments, errors, and other habits")
print("""   comments explain WHY (a business rule, a workaround, a trade-off), not WHAT the code already says; delete stale/commented-out code (git remembers)
   errors: raise specific exceptions with context, never swallow (`except: pass`), don't return None-or-value-or-error shapes
   functions: do one thing, ~20 lines is a smell threshold not a rule, <=3-4 parameters (else group them in a dataclass), no boolean flag arguments that
   switch behaviour (split into two functions), avoid hidden side effects, name predicates is_/has_
   formatting: let tools decide (ruff format/black + ruff check + mypy in CI and pre-commit): never argue about style in review
   YAGNI: don't build for imagined futures; KISS: the simplest thing that works and is readable; refactor under green tests, in small steps
   boy-scout rule: leave the code a little cleaner than you found it (but separate cleanup commits from behaviour changes)""")
print("Principles conflict sometimes (DRY vs simple, SRP vs too many tiny classes). Pick clarity for the NEXT reader and the cost of change you actually see.")
