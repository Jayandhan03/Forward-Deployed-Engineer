"""Health and readiness checks: what load balancers and Kubernetes ask your app.

Three different questions, three endpoints:
  /livez   "is the process alive?"       fail -> platform RESTARTS it.  Never check dependencies here.
  /readyz  "can it serve traffic now?"   fail -> removed from the load balancer, NOT restarted. Check DB/Redis.
  /startupz (optional) "finished booting?" gives slow starters time before liveness kicks in.
Checking the DB in liveness is a classic outage amplifier: DB blips -> every pod restarts -> total outage.

Needs: pip install fastapi httpx      Run:  python health-and-readiness-checks.py
"""

import asyncio
import time

from fastapi import FastAPI, Response
from fastapi.testclient import TestClient

app = FastAPI()
STATE = {"started": time.time(), "shutting_down": False, "db_up": True, "redis_up": True, "version": "1.4.2"}


async def check_db() -> None:
    await asyncio.sleep(0.01)                            # real: `SELECT 1` through the pool
    if not STATE["db_up"]:
        raise ConnectionError("db down")


async def check_redis() -> None:
    if not STATE["redis_up"]:                            # real: `await redis.ping()`
        raise ConnectionError("redis down")


async def run_check(name, fn, timeout=1.0, critical=True) -> dict:
    t = time.perf_counter()
    try:
        await asyncio.wait_for(fn(), timeout)            # ALWAYS time-box: a hanging check must not hang the probe
        status = "ok"
    except Exception as e:
        status = f"fail: {type(e).__name__}"
    return {"name": name, "status": status, "critical": critical, "ms": round((time.perf_counter() - t) * 1000, 1)}


@app.get("/livez")
def livez():
    return {"status": "alive"}                           # no dependencies: only proves the event loop responds


@app.get("/readyz")
async def readyz(response: Response):
    if STATE["shutting_down"]:                           # tell the LB to drain us BEFORE we stop (see graceful shutdown)
        response.status_code = 503
        return {"status": "shutting_down"}
    results = await asyncio.gather(run_check("db", check_db), run_check("redis", check_redis, critical=False))
    ok = all(r["status"] == "ok" for r in results if r["critical"])      # redis down = degraded, still ready
    response.status_code = 200 if ok else 503
    return {"status": "ready" if ok else "not_ready", "checks": results, "version": STATE["version"]}


if __name__ == "__main__":
    c = TestClient(app)

    def show(label):
        r = c.get("/readyz")
        checks = {x["name"]: x["status"] for x in r.json().get("checks", [])}
        print(f"   {label:24} livez={c.get('/livez').status_code} readyz={r.status_code} {checks or r.json()}")

    print("1. probes under different conditions:")
    show("all healthy")
    STATE["redis_up"] = False
    show("redis down (optional)")
    STATE["db_up"] = False
    show("db down (critical)")
    STATE["db_up"], STATE["redis_up"] = True, True
    STATE["shutting_down"] = True
    show("shutting down")

    print("\nNote: with the DB down, livez stays 200 (no restarts) while readyz is 503 (no traffic).")
    print("\nKubernetes wiring:  livenessProbe /livez (period 10s, failureThreshold 3) | readinessProbe /readyz (period 5s) |")
    print("startupProbe /livez with a generous failureThreshold for slow boots.")
    print("Rules: liveness = process only | readiness = critical deps, time-boxed, cheap | optional deps = degraded not unready |")
    print("fail readiness on SIGTERM | don't expose secrets in the body | return the version for deploy debugging |")
    print("keep probes unauthenticated but only reachable inside the cluster/VPC.")
