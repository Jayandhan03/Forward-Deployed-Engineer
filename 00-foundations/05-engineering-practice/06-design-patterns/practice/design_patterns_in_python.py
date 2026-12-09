"""Design patterns that earn their keep in backend/AI code, and the Pythonic shortcut for each. Patterns are NAMED solutions to
recurring problems: they give a team shared vocabulary. Using one where there is no problem is over-engineering.

Covered: Strategy, Factory, Adapter, Observer, Decorator (wrapper), Repository, Unit of Work, Singleton (and why not), Builder/dataclass.
Run:  python design_patterns_in_python.py   (stdlib only)
"""

import sqlite3
from collections import defaultdict
from dataclasses import dataclass
from typing import Callable, Protocol

print("1. STRATEGY: swap an algorithm at runtime. In Python a strategy is often just a function.")
def price_regular(base): return base
def price_black_friday(base): return base * 70 // 100
def checkout(base, pricing: Callable[[int], int] = price_regular): return pricing(base)
print("   regular:", checkout(1000), "| black friday:", checkout(1000, price_black_friday), "(no Strategy class hierarchy needed)")

print("\n2. FACTORY: one place decides WHICH concrete class to build (config -> object)")
class OpenAIClient:
    def complete(self, p): return f"openai:{p}"
class AnthropicClient:
    def complete(self, p): return f"anthropic:{p}"
class FakeClient:
    def complete(self, p): return f"fake:{p}"
CLIENTS = {"openai": OpenAIClient, "anthropic": AnthropicClient, "fake": FakeClient}
def make_client(provider: str):
    try:
        return CLIENTS[provider]()
    except KeyError:
        raise ValueError(f"unknown provider {provider!r}; choose from {sorted(CLIENTS)}") from None
print("   ", make_client("anthropic").complete("hi"), "| tests use make_client('fake'); switching provider = a config change.")

print("\n3. ADAPTER: make a third-party/legacy interface fit the one YOUR code expects (isolates vendor churn)")
class VendorSMS:                                   # their API: weird names, can't change it
    def push_text(self, number, body, flash=False): return f"sms->{number}:{body}"
class SmsSender(Protocol):
    def send(self, to: str, msg: str) -> str: ...
class VendorSMSAdapter:
    def __init__(self, vendor): self.vendor = vendor
    def send(self, to, msg): return self.vendor.push_text(to, msg)
def notify(sender: SmsSender): return sender.send("+155501", "hello")
print("   ", notify(VendorSMSAdapter(VendorSMS())))

print("\n4. OBSERVER / pub-sub: publishers don't know who listens (events, webhooks, signals)")
class EventBus:
    def __init__(self): self.subs = defaultdict(list)
    def subscribe(self, event, fn): self.subs[event].append(fn)
    def publish(self, event, **data):
        for fn in self.subs[event]:
            fn(**data)
bus, log = EventBus(), []
bus.subscribe("order_paid", lambda order_id, **_: log.append(f"email receipt #{order_id}"))
bus.subscribe("order_paid", lambda order_id, **_: log.append(f"update inventory #{order_id}"))
bus.publish("order_paid", order_id=42)
print("   ", log, "| adding a subscriber needs no change to the publisher. At scale this becomes Redis pub/sub, Kafka, SNS.")

print("\n5. DECORATOR (wrapper): add behaviour around an object/function without changing it (logging, retry, cache, auth)")
def with_retry(fn, times=3):
    def wrapper(*a, **k):
        for i in range(times):
            try: return fn(*a, **k)
            except ConnectionError:
                if i == times - 1: raise
    return wrapper
state = {"n": 0}
def flaky():
    state["n"] += 1
    if state["n"] < 3: raise ConnectionError
    return "ok"
print("   ", with_retry(flaky)(), "after", state["n"], "attempts (language-level @decorator syntax: see 01-python-deep/06)")

print("\n6. REPOSITORY: hide persistence behind a collection-like interface so business code never sees SQL")
@dataclass
class Todo:
    id: int | None
    title: str
    done: bool = False
class TodoRepo(Protocol):
    def add(self, t: Todo) -> Todo: ...
    def get(self, id: int) -> Todo | None: ...
class SqlTodoRepo:
    def __init__(self, conn): self.c = conn; conn.execute("CREATE TABLE IF NOT EXISTS todo (id INTEGER PRIMARY KEY, title TEXT, done INT)")
    def add(self, t):
        cur = self.c.execute("INSERT INTO todo (title, done) VALUES (?,?)", (t.title, int(t.done))); t.id = cur.lastrowid; return t
    def get(self, id):
        r = self.c.execute("SELECT id,title,done FROM todo WHERE id=?", (id,)).fetchone()
        return Todo(r[0], r[1], bool(r[2])) if r else None
class MemoryTodoRepo:                              # same interface, no DB: for fast unit tests
    def __init__(self): self.d = {}
    def add(self, t): t.id = len(self.d) + 1; self.d[t.id] = t; return t
    def get(self, id): return self.d.get(id)
def create_todo(repo: TodoRepo, title): return repo.add(Todo(None, title))      # business code sees only the interface
for repo in (SqlTodoRepo(sqlite3.connect(":memory:")), MemoryTodoRepo()):
    t = create_todo(repo, "write tests")
    print(f"   {type(repo).__name__:15} -> saved id {t.id}, loaded {repo.get(t.id)}")

print("\n7. UNIT OF WORK: group several changes into ONE atomic transaction (all or nothing)")
class UnitOfWork:
    def __init__(self, conn): self.conn = conn
    def __enter__(self): self.conn.execute("BEGIN"); return self
    def __exit__(self, et, e, tb):
        self.conn.execute("ROLLBACK" if et else "COMMIT"); return False
db = sqlite3.connect(":memory:", isolation_level=None)
db.execute("CREATE TABLE acct (name TEXT PRIMARY KEY, bal INT)"); db.executemany("INSERT INTO acct VALUES (?,?)", [("a", 100), ("b", 0)])
try:
    with UnitOfWork(db):
        db.execute("UPDATE acct SET bal = bal - 60 WHERE name='a'")
        raise RuntimeError("crash before crediting b")
except RuntimeError:
    pass
print("   after failed transfer (rolled back):", dict(db.execute("SELECT name, bal FROM acct").fetchall()), "| SQLAlchemy Session is a unit of work (01-backend/04)")

print("\n8. SINGLETON: usually a smell. A module-level object already is one; prefer passing the dependency in (testable).")
print("   (global DB handle / config / client created at import time makes tests share state and hides dependencies)")

print("\n9. BUILDER: for objects with many options, Python uses keyword args + dataclass defaults, not a Builder class.")
@dataclass
class Request:
    url: str
    method: str = "GET"
    timeout: float = 10.0
    retries: int = 0
print("   ", Request("https://x.io", retries=3))

print("\nWHEN NOT to use a pattern: there is exactly one implementation and no sign of a second | a function or dict would do | you are adding")
print("layers 'for flexibility' nobody asked for (rule of three: abstract on the third repetition, not the first) | it makes the code harder to follow")
print("than the problem was. Reach for a pattern when you feel a specific pain: giant if/elif on type (Strategy/polymorphism), vendor lock-in (Adapter),")
print("tests need a DB (Repository + fake), fan-out of reactions (Observer), partial failure in multi-step writes (Unit of Work).")
