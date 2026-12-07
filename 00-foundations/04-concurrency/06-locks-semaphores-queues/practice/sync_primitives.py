"""Coordination primitives: Lock, RLock, Semaphore, Event, Condition, Queue (threads) and the asyncio equivalents.

Rule 1: prefer message passing (Queue) over shared mutable state. Rule 2: if you share state, protect it with ONE lock and keep
the critical section tiny. Rule 3: never wait on a lock while holding another unless you always take them in the same order.
Run:  python sync_primitives.py   (stdlib only)
"""

import asyncio
import queue
import threading
import time


def run(fn, n=4):
    ts = [threading.Thread(target=fn) for _ in range(n)]
    [t.start() for t in ts]; [t.join() for t in ts]


if __name__ == "__main__":
    print("1. Lock: only one thread inside the critical section at a time")
    total, lock = {"n": 0}, threading.Lock()
    def add_locked():
        for _ in range(100_000):
            with lock:                          # `with` releases even if an exception happens (never use bare acquire/release without finally)
                total["n"] += 1
    run(add_locked)
    print("   4 threads x 100k increments with a lock ->", total["n"], "(expected 400000)")
    print("   non-blocking and timed: acquire(blocking=False) ->", lock.acquire(blocking=False), "then again ->", lock.acquire(blocking=False), "| timeout=0.1 ->", lock.acquire(timeout=0.1))
    lock.release()

    print("\n2. RLock: the same thread may re-acquire (needed when a locked method calls another locked method)")
    r = threading.RLock()
    with r:
        with r:
            print("   re-entered fine. With a plain Lock this would deadlock the thread against itself.")

    print("\n3. Semaphore: at most N holders (limit concurrent connections / API calls)")
    sem, live, peak, m = threading.BoundedSemaphore(2), [0], [0], threading.Lock()
    def limited():
        with sem:
            with m:
                live[0] += 1; peak[0] = max(peak[0], live[0])
            time.sleep(0.05)
            with m:
                live[0] -= 1
    run(limited, 6)
    print("   6 threads, semaphore(2): peak concurrently inside =", peak[0])

    print("\n4. Event: one thread signals many (shutdown flags, 'ready' signals)")
    stop, ticks = threading.Event(), []
    def worker():
        while not stop.is_set():
            ticks.append(1); stop.wait(0.02)    # wait() doubles as an interruptible sleep
    w = threading.Thread(target=worker); w.start()
    time.sleep(0.1); stop.set(); w.join()
    print("   worker loop stopped cleanly after", len(ticks), "iterations: this is how graceful shutdown works for threads")

    print("\n5. Queue: the safest way to share work between threads (already thread-safe, supports backpressure and timeouts)")
    q, results = queue.Queue(maxsize=3), queue.Queue()
    def consume():
        while True:
            item = q.get()
            if item is None:
                q.task_done(); return
            results.put(item * item); q.task_done()
    cs = [threading.Thread(target=consume) for _ in range(2)]
    [c.start() for c in cs]
    for i in range(8):
        q.put(i)                                # blocks when 3 items are waiting: producer slows to consumer speed
    for _ in cs:
        q.put(None)                             # one sentinel per consumer
    q.join(); [c.join() for c in cs]
    print("   squares (any order):", sorted(results.queue))
    try:
        queue.Queue().get(timeout=0.05)
    except queue.Empty:
        print("   get(timeout) -> queue.Empty: always use timeouts so shutdown can't hang forever")

    print("\n6. Condition: wait until a state becomes true (bounded buffer / 'wake me when there is work')")
    cond, box = threading.Condition(), []
    def waiter():
        with cond:
            cond.wait_for(lambda: box)          # releases the lock while waiting, re-checks the predicate on wake-up
            print("   waiter woke and saw:", box)
    wt = threading.Thread(target=waiter); wt.start()
    time.sleep(0.05)
    with cond:
        box.append("job"); cond.notify()
    wt.join()

    print("\n7. Barrier / thread-safe counters / atomic ops: `threading.Barrier(n)` makes n threads wait for each other; for counters use a Lock")
    print("   or `itertools.count()` (next() is atomic in CPython). `dict[key] = v` and `list.append` are atomic; check-then-act sequences are NOT.")

    print("\n8. the asyncio versions (single thread, so no data races between awaits, but logical races still exist across awaits)")
    async def demo():
        alock, sem2, order = asyncio.Lock(), asyncio.Semaphore(2), []
        async def job(i):
            async with sem2:
                async with alock:
                    order.append(i)
                await asyncio.sleep(0.02)
        await asyncio.gather(*(job(i) for i in range(5)))
        ev = asyncio.Event()
        async def setter():
            await asyncio.sleep(0.02); ev.set()
        asyncio.create_task(setter())
        await ev.wait()
        print("   asyncio.Lock/Semaphore/Event/Queue mirror the threaded API; jobs ran in order:", order, "| never use threading.Lock inside async code (it blocks the loop)")
    asyncio.run(demo())

    print("\nWhich one? protect shared data -> Lock | limit concurrency -> Semaphore | signal/stop -> Event | hand over work -> Queue | wait for a condition -> Condition.")
    print("Across PROCESSES/machines these don't work: use multiprocessing primitives, DB row locks / advisory locks, or Redis locks (see 01-backend/05-redis).")
