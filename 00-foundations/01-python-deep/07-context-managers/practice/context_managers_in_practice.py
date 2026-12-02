"""Context managers: guaranteed setup/teardown with `with`, even when exceptions happen. try/finally with a name.

`with A() as a:` -> a = A().__enter__() ... body ... A().__exit__(exc_type, exc, tb). Returning True from __exit__ swallows the error.
Run:  python context_managers_in_practice.py   (stdlib only)
"""

import contextlib
import os
import tempfile
import threading
import time
from contextlib import contextmanager, ExitStack, suppress, redirect_stdout
import io

print("1. class-based")
class Timer:
    def __enter__(self):
        self.t = time.perf_counter()
        return self
    def __exit__(self, exc_type, exc, tb):
        self.ms = (time.perf_counter() - self.t) * 1000
        return False                           # False/None = let any exception propagate
with Timer() as t:
    sum(range(100_000))
print(f"   block took {t.ms:.2f} ms")

print("\n2. generator-based with @contextmanager (code before yield = enter, after = exit; wrap in try/finally)")
@contextmanager
def transaction(log):
    log.append("BEGIN")
    try:
        yield log
        log.append("COMMIT")
    except Exception:
        log.append("ROLLBACK")
        raise
    finally:
        log.append("close")
ok, bad = [], []
with transaction(ok):
    pass
try:
    with transaction(bad):
        raise ValueError("boom")
except ValueError:
    pass
print("   success:", ok, "| failure:", bad)

print("\n3. files, locks, temp dirs are all context managers")
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "a.txt")
    with open(p, "w") as f:                    # closed even if write raises: no leaked file descriptors
        f.write("hi")
    print("   file closed after with:", f.closed)
lock = threading.Lock()
with lock:
    print("   lock held inside:", lock.locked())
print("   lock released after:", not lock.locked(), "(DB connections/sessions, HTTP clients, sockets follow the same pattern)")

print("\n4. handy helpers")
with suppress(FileNotFoundError):
    os.remove("definitely_missing.txt")
print("   suppress(FileNotFoundError) ate the error")
buf = io.StringIO()
with redirect_stdout(buf):
    print("captured")
print("   redirect_stdout captured:", buf.getvalue().strip())

print("\n5. ExitStack: a dynamic number of resources, all cleaned up in reverse order")
with ExitStack() as stack:
    names = []
    for i in range(3):
        stack.callback(lambda i=i: names.append(f"closed {i}"))
print("  ", names)

print("\n6. __exit__ can swallow errors (use sparingly)")
class Swallow:
    def __enter__(self): return self
    def __exit__(self, et, e, tb):
        print("   saw:", et.__name__, e)
        return True
with Swallow():
    1 / 0
print("   program continued after ZeroDivisionError")

print("\n7. async version: `async with` + __aenter__/__aexit__ or @asynccontextmanager (DB sessions, httpx.AsyncClient)")

print("\nWhen: anything that must be released (files, locks, connections, temp state, transactions, timers, env/patch changes).")
print("Gotchas: always try/finally inside @contextmanager | don't return True from __exit__ unless intended | `with a, b:` is fine for two.")
