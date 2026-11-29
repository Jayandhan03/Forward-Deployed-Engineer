"""Load and stress testing: prove how the system behaves under traffic BEFORE users do.

Load test   = expected peak traffic: does it meet the SLO (e.g. p95 < 300 ms, errors < 1%)?
Stress test = ramp beyond capacity: where does it break, and does it degrade gracefully and recover?
Soak test   = moderate load for hours: memory leaks, connection leaks.   Spike test = sudden 10x jump.

This script starts a small FastAPI app (with a deliberately limited capacity) on localhost and drives it with an
async load generator, printing the numbers that matter. For real work use Locust/k6 (see locustfile.py next to it).
Test a staging environment that looks like prod, never prod by surprise, and never someone else's service.

Needs: pip install fastapi uvicorn httpx      Run:  python mini_load_test.py
"""

import asyncio
import statistics
import subprocess
import sys
import time
from pathlib import Path

import httpx
from fastapi import FastAPI, Response

app = FastAPI()
CAPACITY = asyncio.Semaphore(8)                          # pretend DB pool of 8 connections
STATS = {"rejected": 0}


@app.get("/work")
async def work(response: Response):
    try:
        await asyncio.wait_for(CAPACITY.acquire(), timeout=0.15)      # queue for a connection, but give up quickly
    except asyncio.TimeoutError:
        STATS["rejected"] += 1
        response.status_code = 503                                    # load shedding: fail fast instead of piling up
        return {"error": "busy"}
    try:
        await asyncio.sleep(0.05)                                     # 50 ms of "database" work
        return {"ok": True}
    finally:
        CAPACITY.release()


@app.get("/stats")
async def stats():
    return STATS


def start_server(port: int) -> subprocess.Popen:
    """The server runs in its OWN process, so the load generator and the app don't fight over one GIL/CPU."""
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "mini_load_test:app", "--port", str(port),
                             "--log-level", "error"], cwd=Path(__file__).parent)
    for _ in range(100):
        try:
            httpx.get(f"http://127.0.0.1:{port}/stats", timeout=1)
            return proc
        except httpx.HTTPError:
            time.sleep(0.1)
    raise RuntimeError("server did not start")


async def run_phase(url: str, users: int, seconds: float) -> dict:
    """`users` concurrent virtual users, each looping request -> short think time, for `seconds`."""
    latencies, statuses = [], []
    stop = time.monotonic() + seconds
    limits = httpx.Limits(max_connections=users + 5)

    async def user(client: httpx.AsyncClient):
        while time.monotonic() < stop:
            t = time.perf_counter()
            try:
                r = await client.get(url)
                statuses.append(r.status_code)
            except httpx.HTTPError:
                statuses.append(0)
            latencies.append((time.perf_counter() - t) * 1000)
            await asyncio.sleep(0.01)                                  # think time

    async with httpx.AsyncClient(limits=limits, timeout=5) as client:
        await asyncio.gather(*(user(client) for _ in range(users)))

    q = statistics.quantiles(latencies * 2, n=100) if len(latencies) < 2 else statistics.quantiles(latencies, n=100)
    ok = sum(1 for s in statuses if s == 200)
    return {"users": users, "rps": round(len(statuses) / seconds), "p50": round(q[49]), "p95": round(q[94]),
            "p99": round(q[98]), "err%": round(100 * (len(statuses) - ok) / len(statuses), 1)}


async def main():
    port = 8765
    server = start_server(port)
    url = f"http://127.0.0.1:{port}/work"
    await run_phase(url, 2, 1.5)                                       # warm-up (connections, imports): not measured

    print("ramping users (the app allows 8 concurrent 50 ms jobs; absolute numbers depend on your machine, look at the SHAPE):")
    print(f"   {'users':>5} {'rps':>5} {'p50ms':>6} {'p95ms':>6} {'p99ms':>6} {'err%':>5}")
    for users in (4, 8, 16, 32, 64):
        r = await run_phase(url, users, 2.0)
        print(f"   {r['users']:>5} {r['rps']:>5} {r['p50']:>6} {r['p95']:>6} {r['p99']:>6} {r['err%']:>5}")

    shed = httpx.get(f"http://127.0.0.1:{port}/stats").json()["rejected"]
    server.terminate()
    print(f"\n   requests shed with 503 by the server: {shed}")
    print("""
How to read it: throughput climbs with users until saturation, then FLATTENS while latency (and errors) climb.
The knee is your capacity (here around 8-16 users). Look at p95/p99, never the average. The 503s are load shedding:
the server refuses work it cannot do soon instead of queueing it forever; without shedding EVERYONE gets slow (and clients retry: meltdown).

Process: 1) define SLOs (p95, error rate) 2) model realistic traffic mix + data 3) run against staging sized like prod
4) watch dashboards (metrics, traces, DB CPU/connections) WHILE testing 5) fix the top bottleneck, re-run, repeat.
Common bottlenecks: DB connections/slow queries (N+1, missing index), sync code in async handlers, single worker
process, external API limits, noisy neighbours, GC/memory. Run the load generator on a separate machine, and
mind the generator's own limits (CPU, ports, open files) or you will measure the tester, not the app.
Tools: Locust (Python, see locustfile.py) | k6 (JS, great CI integration) | wrk/hey/oha (quick one-liners).""")


if __name__ == "__main__":
    asyncio.run(main())
