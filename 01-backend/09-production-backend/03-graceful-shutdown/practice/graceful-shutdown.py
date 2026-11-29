"""Graceful shutdown: deploys without dropped requests.

On deploy the platform sends SIGTERM, waits `terminationGracePeriodSeconds` (30s in k8s), then SIGKILL.
Sequence you want:
  1. SIGTERM arrives                -> stop accepting NEW work, flip /readyz to 503 (LB stops routing to us)
  2. let in-flight requests/jobs finish (with a deadline)
  3. close pools/connections, flush logs/metrics
  4. exit 0 before SIGKILL
Uvicorn/gunicorn already do 1-2 for HTTP; YOU own app-level cleanup (lifespan) and background workers.

Run:  python graceful-shutdown.py      (stdlib only; simulates SIGTERM in-process)
"""

import asyncio
import signal
import time

STATE = {"ready": True, "inflight": 0, "completed": [], "dropped": []}


async def handle_request(i: int, duration: float):
    """A request already in progress when shutdown begins."""
    STATE["inflight"] += 1
    try:
        await asyncio.sleep(duration)
        STATE["completed"].append(i)
    except asyncio.CancelledError:
        STATE["dropped"].append(i)                       # hard cancel = the client sees a 502/connection reset
        raise
    finally:
        STATE["inflight"] -= 1


async def worker(stop: asyncio.Event, done: list):
    """A background worker: checks the stop flag BETWEEN jobs, never abandons a job mid-way."""
    n = 0
    while not stop.is_set():
        await asyncio.sleep(0.05)                        # "process one job"
        n += 1
    done.append(f"worker finished current job and stopped after {n} jobs")


async def shutdown(tasks: list[asyncio.Task], grace: float) -> None:
    STATE["ready"] = False                               # 1. /readyz -> 503: stop receiving new traffic
    print(f"   [{time.monotonic() - T0:4.2f}s] SIGTERM: readiness off, draining {STATE['inflight']} in-flight")
    await asyncio.sleep(0.1)                             # 1b. give the LB a moment to notice (k8s: preStop sleep ~5s)
    done, pending = await asyncio.wait(tasks, timeout=grace)       # 2. wait up to the deadline
    for t in pending:                                    # deadline hit: cancel stragglers (better than SIGKILL mid-write)
        t.cancel()
    await asyncio.gather(*pending, return_exceptions=True)
    print(f"   [{time.monotonic() - T0:4.2f}s] drained: {len(done)} finished, {len(pending)} cancelled at deadline")


async def main(grace: float, durations: list[float]):
    global T0
    T0 = time.monotonic()
    loop = asyncio.get_running_loop()
    stop = asyncio.Event()
    got_signal = asyncio.Event()
    try:
        loop.add_signal_handler(signal.SIGTERM, got_signal.set)    # Unix
    except NotImplementedError:                                    # Windows: fall back to signal.signal
        signal.signal(signal.SIGTERM, lambda *_: loop.call_soon_threadsafe(got_signal.set))

    reqs = [asyncio.create_task(handle_request(i, d)) for i, d in enumerate(durations)]
    notes: list[str] = []
    w = asyncio.create_task(worker(stop, notes))

    await asyncio.sleep(0.2)
    signal.raise_signal(signal.SIGTERM)                  # the platform sends this on deploy
    await got_signal.wait()
    stop.set()
    await shutdown(reqs + [w], grace)
    print("   completed:", sorted(STATE["completed"]), "| dropped:", sorted(STATE["dropped"]), "|", *notes)
    print("   cleanup: close DB pool, flush logs/metrics, then exit(0)")


if __name__ == "__main__":
    print("1. requests finish within the grace period -> nothing dropped:")
    asyncio.run(main(grace=2.0, durations=[0.3, 0.5, 0.7]))
    STATE.update(ready=True, inflight=0, completed=[], dropped=[])

    print("\n2. one request outlives the grace period -> cancelled at the deadline (not SIGKILLed mid-write):")
    asyncio.run(main(grace=0.6, durations=[0.3, 0.5, 5.0]))

    print("""
In FastAPI: put startup/cleanup in `lifespan` (create pools before `yield`, close them after).
Run:  uvicorn app:app --timeout-graceful-shutdown 25     (keep it < k8s terminationGracePeriodSeconds, e.g. 30)
      gunicorn -k uvicorn.workers.UvicornWorker --graceful-timeout 25 ...
Docker gotcha: use exec form CMD ["uvicorn", ...] so uvicorn is PID 1 and receives SIGTERM (shell form swallows it,
then Docker waits 10s and SIGKILLs). Use --init or tini if PID 1 duties matter.
Queue workers: Celery `worker_shutdown` = warm shutdown on SIGTERM (finish current task); with acks_late an
interrupted task is redelivered, so tasks must be idempotent. Make long jobs checkpoint or be short.
Rules: SIGTERM -> readiness 503 -> drain -> close -> exit | deadline shorter than the platform's | idempotent jobs |
rolling deploys (maxUnavailable 0) | test it: send SIGTERM during a load test and count non-2xx.""")
