"""CPython internals and the GIL: bytecode, why threads don't speed up CPU work, and which tool to pick.

The GIL (Global Interpreter Lock) lets only ONE thread run Python bytecode at a time (in the default build). It is released
during blocking I/O and inside many C extensions (numpy, hashlib, zlib). Python 3.13+ has an optional free-threaded build.
Run:  python gil_and_concurrency.py   (stdlib only)
"""

import dis
import sys
import sysconfig
import threading
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor


def cpu(n=3_000_000):
    s = 0
    for i in range(n):
        s += i * i
    return s


def io_wait(_=None):
    time.sleep(0.2)                           # stands in for a network/DB call: releases the GIL


def timed(label, fn):
    t = time.perf_counter()
    fn()
    dt = time.perf_counter() - t
    print(f"   {label:34} {dt:6.2f} s")
    return dt


if __name__ == "__main__":
    print("1. Python compiles to BYTECODE run by a stack VM (the .pyc files in __pycache__)")
    def add(a, b):
        return a + b
    dis.dis(add)
    print("   interpreters: CPython (default) | PyPy (JIT) | free-threaded 3.13t | GIL disabled here:", not sys._is_gil_enabled() if hasattr(sys, "_is_gil_enabled") else "n/a",
          "| free-threaded build:", bool(sysconfig.get_config_var("Py_GIL_DISABLED")))

    print("\n2. CPU-bound: threads do NOT help (GIL), processes do")
    base = timed("1 x cpu() sequential", cpu)
    timed("4 x cpu() sequential", lambda: [cpu() for _ in range(4)])
    def threads():
        ts = [threading.Thread(target=cpu) for _ in range(4)]
        [t.start() for t in ts]; [t.join() for t in ts]
    timed("4 x cpu() in 4 threads", threads)
    def procs():
        with ProcessPoolExecutor(4) as ex:
            list(ex.map(cpu, [3_000_000] * 4))
    timed("4 x cpu() in 4 processes", procs)
    print("   (threads ~= sequential or worse. Processes can use several cores, but the gain depends on free cores and start-up cost: on a busy laptop it may be modest)")

    print("\n3. I/O-bound: threads (and asyncio) DO help, the GIL is released while waiting")
    timed("10 sleeps sequential", lambda: [io_wait() for _ in range(10)])
    def pool():
        with ThreadPoolExecutor(10) as ex:
            list(ex.map(io_wait, range(10)))
    timed("10 sleeps in 10 threads", pool)

    print("\n4. the GIL does NOT make your code thread-safe: `n += 1` is several bytecodes, a switch can land in between")
    counter = {"n": 0}
    lock = threading.Lock()
    def unsafe():
        for _ in range(200_000):
            counter["n"] += 1
    def safe():
        for _ in range(200_000):
            with lock:
                counter["n"] += 1
    for name, fn in (("unsafe", unsafe), ("with lock", safe)):
        counter["n"] = 0
        ts = [threading.Thread(target=fn) for _ in range(4)]
        [t.start() for t in ts]; [t.join() for t in ts]
        print(f"   {name:10} expected 800000, got {counter['n']}  (recent CPython may happen to get it right; the lock is still required)")

    print("\n5. which tool?")
    print("""   waiting on network/disk/DB, many tasks  -> asyncio (thousands of connections) or threads (simple, blocking libs)
   heavy CPU in pure Python                -> multiprocessing / ProcessPoolExecutor / Celery workers
   heavy numeric work                      -> numpy/pandas/polars (C releases the GIL), or move to Rust/C extension
   web server                              -> several worker PROCESSES (gunicorn/uvicorn --workers N), each with async or threads
   LLM calls                               -> I/O-bound: asyncio.gather with a semaphore for rate limits""")
    print("Other internals worth knowing: everything is an object with a type pointer and refcount (small ints cached) | dict is an insertion-ordered")
    print("hash table | `import` caches modules in sys.modules | the 3.11+ specialising interpreter makes hot code faster | __pycache__ is safe to delete.")
