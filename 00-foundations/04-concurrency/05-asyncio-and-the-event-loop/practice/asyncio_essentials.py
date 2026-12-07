"""asyncio: ONE thread, an event loop, and tasks that voluntarily yield at `await`. The model behind FastAPI/uvicorn/httpx.

While one coroutine awaits I/O, the loop runs others. It scales to thousands of concurrent waits cheaply, but ONE blocking call
(time.sleep, requests.get, a CPU loop) freezes every task. Async speeds up WAITING, never computing.
Run:  python asyncio_essentials.py   (stdlib only)
"""

import asyncio
import time


async def fetch(i, delay=0.2, fail=False):
    await asyncio.sleep(delay)                    # stands in for `await client.get(...)`
    if fail:
        raise ValueError(f"fetch {i} failed")
    return f"r{i}"


def stamp(t0):
    return f"{time.perf_counter() - t0:4.2f}s"


async def main():
    print("1. calling a coroutine function returns a coroutine object; nothing runs until awaited / scheduled")
    c = fetch(0)
    print("  ", type(c).__name__, "-> awaiting it:", await c)

    print("\n2. sequential awaits add up; gather overlaps them")
    t0 = time.perf_counter()
    for i in range(5):
        await fetch(i)
    print(f"   5 sequential awaits of 0.2 s: {stamp(t0)}")
    t0 = time.perf_counter()
    res = await asyncio.gather(*(fetch(i) for i in range(5)))
    print(f"   gather of 5: {stamp(t0)} -> {res} (results keep input order)")

    print("\n3. errors in gather: first exception propagates; return_exceptions=True collects all")
    try:
        await asyncio.gather(fetch(1), fetch(2, fail=True))
    except ValueError as e:
        print("   default gather raised:", e)
    out = await asyncio.gather(fetch(1), fetch(2, fail=True), return_exceptions=True)
    print("   with return_exceptions:", out)

    print("\n4. TaskGroup (3.11+): structured concurrency. If one task fails, siblings are cancelled and errors come out as an ExceptionGroup")
    try:
        async with asyncio.TaskGroup() as tg:
            ok = tg.create_task(fetch(1))
            tg.create_task(fetch(2, 0.05, fail=True))
            slow = tg.create_task(fetch(3, 5))
    except* ValueError as eg:
        print("   caught:", [str(e) for e in eg.exceptions], "| slow task cancelled:", slow.cancelled(), "(never waited 5 s)")

    print("\n5. timeouts and cancellation")
    try:
        async with asyncio.timeout(0.1):
            await fetch(9, 1.0)
    except TimeoutError:
        print("   asyncio.timeout(0.1) cancelled the 1 s wait -> TimeoutError")
    task = asyncio.create_task(fetch(8, 1.0))
    await asyncio.sleep(0.05); task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        print("   task.cancel() raises CancelledError inside the task at its await point: clean up in finally, then re-raise")

    print("\n6. limiting concurrency with a Semaphore (rate-limit friendly: 'at most 3 calls in flight')")
    sem, live, peak = asyncio.Semaphore(3), 0, 0
    async def limited(i):
        nonlocal live, peak
        async with sem:
            live += 1; peak = max(peak, live)
            await asyncio.sleep(0.1)
            live -= 1
    t0 = time.perf_counter()
    await asyncio.gather(*(limited(i) for i in range(9)))
    print(f"   9 tasks, limit 3: peak in flight {peak}, took {stamp(t0)} (3 waves of 0.1 s)")

    print("\n7. THE classic bug: a blocking call inside async code freezes the whole loop")
    ticks = []
    async def heartbeat():
        for _ in range(6):
            ticks.append(round(time.perf_counter() - t0, 2)); await asyncio.sleep(0.05)
    async def blocker():
        await asyncio.sleep(0.07)
        time.sleep(0.4)                           # BAD: blocks the loop thread
    t0 = time.perf_counter()
    await asyncio.gather(heartbeat(), blocker())
    gaps = [round(b - a, 2) for a, b in zip(ticks, ticks[1:])]
    print(f"   heartbeat gaps (should be ~0.05): {gaps}  <- the ~0.4 s gap is the blocked loop")
    t0 = time.perf_counter(); ticks.clear()
    async def good_blocker():
        await asyncio.sleep(0.07)
        await asyncio.to_thread(time.sleep, 0.4)  # run blocking code in a worker thread
    await asyncio.gather(heartbeat(), good_blocker())
    print("   with asyncio.to_thread the gaps stay small:", [round(b - a, 2) for a, b in zip(ticks, ticks[1:])])

    print("\n8. producer/consumer with asyncio.Queue (bounded => backpressure)")
    q, got = asyncio.Queue(maxsize=2), []
    async def producer():
        for i in range(5):
            await q.put(i)
        await q.put(None)
    async def consumer():
        while (x := await q.get()) is not None:
            await asyncio.sleep(0.02); got.append(x)
    await asyncio.gather(producer(), consumer())
    print("   consumed in order:", got)

    print("\n9. CPU work: offload to processes, the loop must stay free")
    loop = asyncio.get_running_loop()
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(1) as pool:
        print("   run_in_executor(process pool) ->", await loop.run_in_executor(pool, pow, 7, 20))


if __name__ == "__main__":
    asyncio.run(main())                           # creates the loop, runs main to completion, closes the loop
    print("\nRules: `await` only inside `async def` | never call blocking code in a coroutine (use async libraries or to_thread) |")
    print("create tasks and KEEP a reference (the loop only holds weak refs) | bound concurrency with Semaphore | always set timeouts on network calls |")
    print("handle CancelledError correctly | one event loop per process, scale out with several worker processes | `asyncio.run` once at the top level.")
    print("FastAPI: `async def` endpoints run on the loop (must not block); plain `def` endpoints run in a threadpool automatically.")
