"""Exceptions and tracebacks: raise, catch narrowly, chain causes, clean up, group, and read a traceback bottom-up.

Run:  python exceptions_and_tracebacks.py   (stdlib only)
"""

import logging
import sys
import traceback

logging.basicConfig(level=logging.INFO, format="   [log] %(levelname)s %(message)s", stream=sys.stdout)
log = logging.getLogger("demo")


class AppError(Exception):
    """Base for YOUR errors so callers can `except AppError` without catching everything."""

class NotFound(AppError):
    def __init__(self, what):
        super().__init__(f"{what} not found")
        self.what = what


print("1. try / except / else / finally")
def parse(s):
    try:
        n = int(s)
    except ValueError as e:                    # catch the SPECIFIC error
        print(f"   bad input {s!r}: {e}")
        return None
    else:                                      # runs only if no exception: keep the try body tiny
        return n * 2
    finally:
        print(f"   finally ran for {s!r}")
print("  ", parse("21"), parse("x"))

print("\n2. hierarchy: catch most specific first; `except Exception` (not bare except, which also eats Ctrl+C)")
for exc in (KeyError("k"), NotFound("user"), ZeroDivisionError()):
    try:
        raise exc
    except NotFound as e:
        print("   NotFound handled:", e)
    except LookupError as e:
        print("   LookupError (KeyError is one):", repr(e))
    except Exception as e:
        print("   generic:", type(e).__name__)
print("   MRO of KeyError:", [c.__name__ for c in KeyError.__mro__])

print("\n3. chaining: `raise X from e` keeps the root cause (shown as 'direct cause'); bare `raise` re-raises unchanged")
def load(path):
    try:
        open(path)
    except FileNotFoundError as e:
        raise NotFound(path) from e
try:
    load("nope.cfg")
except NotFound as e:
    print("   caught:", e, "| cause:", repr(e.__cause__))

print("\n4. reading a traceback: read from the BOTTOM up. Last line = what; frames above = how we got there (most recent last)")
def a(): b()
def b(): c()
def c(): {}["missing"]
try:
    a()
except KeyError:
    tb = traceback.format_exc().splitlines()
    print("   ", "\n    ".join(tb[-6:]))

print("\n5. log exceptions with the traceback; don't swallow silently")
try:
    1 / 0
except ZeroDivisionError:
    log.exception("calc failed")               # logs message + full traceback at ERROR (use in handlers only)

print("\n6. EAFP vs LBYL: Python prefers 'ask forgiveness' (try) over 'look before you leap' (race-prone checks)")
d = {"a": 1}
try:
    v = d["b"]
except KeyError:
    v = d.get("b", 0)
print("   default:", v, "| for files EAFP avoids the exists()-then-open race")

print("\n7. ExceptionGroup + except* (3.11+): several errors at once, e.g. from asyncio.TaskGroup")
try:
    raise ExceptionGroup("batch", [ValueError("a"), TypeError("b"), ValueError("c")])
except* ValueError as eg:
    print("   ValueErrors:", [str(e) for e in eg.exceptions])
except* TypeError as eg:
    print("   TypeErrors:", [str(e) for e in eg.exceptions])

print("\n8. add context (3.11+) and custom exit codes")
try:
    try:
        int("z")
    except ValueError as e:
        e.add_note("while parsing field 'age' of row 17")
        raise
except ValueError as e:
    print("   notes:", e.__notes__)

print("\n9. HTTP mapping idea: AppError subclasses -> status codes in ONE handler (FastAPI exception_handler)")
STATUS = {NotFound: 404, AppError: 400}
def status_for(e):
    return next((s for t, s in STATUS.items() if isinstance(e, t)), 500)
print("   NotFound ->", status_for(NotFound("x")), "| AppError ->", status_for(AppError()), "| unexpected ->", status_for(RuntimeError()))

print("\nRules: catch narrow | never `except: pass` | raise from | log once at the boundary, not at every layer | custom base class |")
print("don't use exceptions for normal control flow in hot loops | cleanup belongs in finally/with | assert is for bugs, not input validation.")
