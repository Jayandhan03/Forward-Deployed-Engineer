"""Decorators: a function that takes a function and returns a replacement. `@d` above `def f` means f = d(f).

Real uses: timing, retry, caching, auth checks, registration (FastAPI @app.get is a decorator that registers a route).
Run:  python decorators_in_practice.py   (stdlib only)
"""

import functools
import time

print("1. the basic shape (ALWAYS use functools.wraps, or you lose name/docstring/signature)")
def timed(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        t = time.perf_counter()
        try:
            return fn(*args, **kwargs)
        finally:
            print(f"   [timed] {fn.__name__} took {(time.perf_counter() - t) * 1000:.2f} ms")
    return wrapper

@timed
def work(n):
    """Sum numbers."""
    return sum(range(n))

print("   result:", work(100_000), "| name preserved:", work.__name__, "|", work.__doc__, "| original at work.__wrapped__")

print("\n2. decorator WITH arguments = a factory returning a decorator (3 levels)")
def retry(times=3, delay=0.0, on=(Exception,)):
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(*a, **kw):
            for attempt in range(1, times + 1):
                try:
                    return fn(*a, **kw)
                except on as e:
                    print(f"   [retry] attempt {attempt}/{times} failed: {e!r}")
                    if attempt == times:
                        raise
                    time.sleep(delay)
        return wrapper
    return deco

calls = {"n": 0}
@retry(times=3, on=(ConnectionError,))
def flaky():
    calls["n"] += 1
    if calls["n"] < 3:
        raise ConnectionError("blip")
    return "ok"
print("   flaky() ->", flaky())

print("\n3. registry decorator (how routers/plugins work): returns the SAME function, just records it")
ROUTES = {}
def route(path):
    def deco(fn):
        ROUTES[path] = fn
        return fn
    return deco
@route("/ping")
def ping():
    return "pong"
print("   ROUTES:", {p: f() for p, f in ROUTES.items()})

print("\n4. auth/guard decorator")
def requires_role(role):
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(user, *a, **kw):
            if role not in user.get("roles", ()):
                raise PermissionError(f"{role} required")
            return fn(user, *a, **kw)
        return wrapper
    return deco
@requires_role("admin")
def delete_all(user):
    return "deleted"
print("   admin:", delete_all({"roles": ["admin"]}))
try:
    delete_all({"roles": []})
except PermissionError as e:
    print("   non-admin ->", e)

print("\n5. class-based decorator keeps state; stacking applies bottom-up")
class CountCalls:
    def __init__(self, fn):
        functools.update_wrapper(self, fn)
        self.fn, self.count = fn, 0
    def __call__(self, *a, **kw):
        self.count += 1
        return self.fn(*a, **kw)
@CountCalls
def hello():
    return "hi"
hello(); hello()
print("   hello called", hello.count, "times")

order = []
def tag(name):
    def deco(fn):
        @functools.wraps(fn)
        def w(*a, **k):
            order.append(name)
            return fn(*a, **k)
        return w
    return deco
@tag("outer")
@tag("inner")
def f():
    pass
f()
print("   stacking: runs", order, "(outermost wrapper runs first; it was applied last)")

print("\n6. built-ins you will use: @property @staticmethod @classmethod @functools.cache @functools.lru_cache @contextmanager @dataclass")
@functools.cache
def slow_square(n):
    print(f"   computing {n}")
    return n * n
slow_square(4); slow_square(4)
print("   (second call was cached, 'computing' printed once)")

print("\nWhen: cross-cutting behaviour (logging, metrics, retry, auth, caching) applied to many functions without editing them.")
print("Gotchas: forgetting @wraps | async functions need an async wrapper (await fn(...)) | decorators run at IMPORT time |")
print("don't hide heavy logic in a decorator that makes debugging hard | for retries in production prefer `tenacity`.")
