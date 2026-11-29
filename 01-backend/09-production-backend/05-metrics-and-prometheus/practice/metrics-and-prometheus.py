"""Metrics with Prometheus: numbers over time (rates, error ratios, latency percentiles) for dashboards and alerts.

Logs say WHAT happened to one request; metrics say how the system behaves in aggregate and cheaply.
Pull model: your app exposes GET /metrics (text format); Prometheus scrapes it every ~15s; Grafana graphs it.
Four metric types: Counter (only goes up), Gauge (up/down), Histogram (latency buckets), Summary (rare).

Needs: pip install prometheus-client fastapi httpx      Run:  python metrics-and-prometheus.py
"""

import random
import time

from fastapi import FastAPI, Request, Response
from fastapi.testclient import TestClient
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Gauge, Histogram, generate_latest

registry = CollectorRegistry()                           # own registry = no clashes in tests; default is global
REQUESTS = Counter("http_requests_total", "Requests", ["method", "route", "status"], registry=registry)
LATENCY = Histogram("http_request_duration_seconds", "Latency", ["route"], registry=registry,
                    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5))
INFLIGHT = Gauge("http_requests_in_flight", "Requests being served", registry=registry)
JOBS = Counter("jobs_processed_total", "Background jobs", ["result"], registry=registry)

app = FastAPI()


@app.middleware("http")
async def metrics_mw(request: Request, call_next):
    start = time.perf_counter()
    INFLIGHT.inc()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        INFLIGHT.dec()
        # LABEL = ROUTE TEMPLATE ("/users/{id}"), NOT the raw path: raw paths explode cardinality (one series per id)
        route = request.scope.get("route")
        path = route.path if route else "unmatched"
        REQUESTS.labels(request.method, path, str(status)).inc()
        LATENCY.labels(path).observe(time.perf_counter() - start)


@app.get("/users/{user_id}")
async def user(user_id: int):
    if user_id % 10 == 0:
        return Response(status_code=500)                 # simulate failures
    time.sleep(random.choice([0.002, 0.004, 0.02, 0.07]))
    return {"id": user_id}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(registry), media_type=CONTENT_TYPE_LATEST)


if __name__ == "__main__":
    c = TestClient(app)
    for i in range(1, 61):
        c.get(f"/users/{i}")
    c.get("/nope")
    JOBS.labels("ok").inc(5)
    JOBS.labels("failed").inc()

    body = c.get("/metrics").text
    wanted = ("http_requests_total{", "http_request_duration_seconds_bucket{route=\"/users/{user_id}\",le=\"0.025\"",
              "http_request_duration_seconds_count", "http_requests_in_flight", "jobs_processed_total{")
    print("1. what /metrics exposes (excerpt):")
    for line in body.splitlines():
        if line.startswith(wanted):
            print("  ", line)

    print("\n2. note cardinality: 60 different user ids produced how many http_requests_total series?")
    print("  ", sum(1 for l in body.splitlines() if l.startswith("http_requests_total{")), "(routes x statuses, not ids)")

    print("""
Querying it (PromQL, in Grafana/Prometheus):
  request rate      : sum(rate(http_requests_total[5m])) by (route)
  error ratio       : sum(rate(http_requests_total{status=~"5.."}[5m])) / sum(rate(http_requests_total[5m]))
  p95 latency       : histogram_quantile(0.95, sum(rate(http_request_duration_seconds_bucket[5m])) by (le, route))
  saturation        : http_requests_in_flight, queue depth, DB pool usage, CPU/memory
The 4 golden signals: LATENCY, TRAFFIC, ERRORS, SATURATION.  (RED for services: Rate, Errors, Duration.)
Rules: counters are monotonic: query with rate() | histograms for latency (percentiles; never average latency) |
low-cardinality labels only (no user ids, emails, raw URLs) | name_total / _seconds / _bytes with base units |
alert on symptoms users feel (error ratio, p95) not on causes | multi-process servers need prometheus multiprocess mode.""")
