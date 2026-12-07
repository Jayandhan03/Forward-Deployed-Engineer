"""Threading and thread pools: Thread, ThreadPoolExecutor, futures, exceptions, timeouts, thread-local data, daemon threads.

Threads are for I/O-bound work with blocking libraries (requests, DB drivers, file reads). The GIL is released while blocked.
Run:  python threads_and_pools.py   (stdlib only)
"""

import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed, wait, FIRST_COMPLETED, TimeoutError as FutTimeout


def fetch(i, delay=0.2):
    time.sleep(delay)                            # pretend HTTP request
    if i == 3:
        raise ValueError(f"item {i} failed")
    return f"result-{i}"


if __name__ == "__main__":
    print("1. raw Thread: start, join, daemon")
    out = []
    t = threading.Thread(target=lambda: out.append(threading.current_thread().name), name="worker-1")
    t.start(); t.join()
    print("   ran in", out[0], "| main thread:", threading.main_thread().name, "| active now:", threading.active_count())
    d = threading.Thread(target=lambda: time.sleep(60), daemon=True)
    d.start()
    print("   daemon thread sleeping 60 s does NOT block interpreter exit (killed abruptly: never use daemons for work that must finish cleanly)")

    print("\n2. ThreadPoolExecutor: submit -> Future; map keeps ORDER; as_completed yields as they finish")
    with ThreadPoolExecutor(max_workers=5) as ex:
        t0 = time.perf_counter()
        results = list(ex.map(lambda i: fetch(i + 10), range(10)))
        print(f"   map: 10 tasks x 0.2 s on 5 workers took {time.perf_counter() - t0:.2f}s (2 waves) ->", results[:3], "...")
        futs = {ex.submit(fetch, i, random.Random(i).random() * 0.3): i for i in (0, 1, 2)}
        print("   as_completed order (fastest first):", [futs[f] for f in as_completed(futs)])

    print("\n3. exceptions are captured in the Future and re-raised on .result(): handle them per item")
    with ThreadPoolExecutor(4) as ex:
        futs = [ex.submit(fetch, i, 0.05) for i in range(5)]
        for i, f in enumerate(futs):
            try:
                print(f"   {i}: {f.result()}")
            except ValueError as e:
                print(f"   {i}: FAILED -> {e}")
    print("   (a failure in `map` surfaces when you iterate to that item and stops the iteration; use submit + try/except for per-item handling)")

    print("\n4. timeouts and first-wins")
    with ThreadPoolExecutor(3) as ex:
        slow = ex.submit(time.sleep, 0.6)
        try:
            slow.result(timeout=0.1)
        except FutTimeout:
            print("   result(timeout=0.1) -> TimeoutError; the thread is STILL running (you cannot kill a thread, cancel only works before it starts)")
        fast, slower = ex.submit(fetch, 20, 0.05), ex.submit(fetch, 21, 0.3)
        done, pending = wait([fast, slower], return_when=FIRST_COMPLETED)
        print("   first done:", [f.result() for f in done], "| still pending:", len(pending))

    print("\n5. pool size: I/O pools can be larger than the core count (default is min(32, cpu+4)); too many threads = memory + switching + hitting remote rate limits")
    for workers in (1, 4, 16):
        t0 = time.perf_counter()
        with ThreadPoolExecutor(workers) as ex:
            list(ex.map(lambda _: time.sleep(0.1), range(16)))
        print(f"   {workers:>2} workers, 16 tasks x 0.1 s: {time.perf_counter() - t0:.2f}s")

    print("\n6. thread-local data: each thread gets its own value (per-request context, DB connections that are not thread-safe)")
    local = threading.local()
    seen = []
    def work(n):
        local.value = n
        time.sleep(0.05)
        seen.append((n, local.value))            # still my own value even though others ran meanwhile
    ts = [threading.Thread(target=work, args=(n,)) for n in range(3)]
    [x.start() for x in ts]; [x.join() for x in ts]
    print("   each thread kept its own:", sorted(seen))

    print("\n7. safe sharing rules")
    print("   share nothing if you can: return values from tasks instead of mutating globals | use queue.Queue to hand work/results over |")
    print("   if you must mutate shared state, guard it with a Lock (topic 06) | list.append and dict[key]=v are atomic in CPython but `x += 1` is NOT |")
    print("   never block the main thread's signal handling in a loop without a timeout (Ctrl+C) | libraries: ensure your DB/HTTP client is thread-safe or one per thread")
    print("When: blocking libraries, I/O fan-out (many HTTP calls, file reads) with modest concurrency. For thousands of connections use asyncio (topic 05).")
    print("Note: since 3.13 free-threaded builds exist, but default CPython still has the GIL, so keep the I/O-vs-CPU rule.")
