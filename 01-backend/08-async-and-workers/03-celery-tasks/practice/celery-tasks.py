"""Celery tasks: the industry-standard distributed task queue (broker + workers + result backend).

Pieces: your app calls `task.delay(...)` -> a BROKER (Redis/RabbitMQ) holds the message -> a WORKER process
executes it -> an optional RESULT BACKEND stores the return value. Retries, routing, chains/groups and a beat
scheduler are built in.

This demo uses an in-memory broker and runs a real worker in a background thread, so no Redis is required.
Real setup:
    app = Celery("proj", broker="redis://localhost:6379/0", backend="redis://localhost:6379/1")
    celery -A proj worker -l info -Q default,emails --concurrency 4

Needs: pip install celery      Run:  python celery-tasks.py
"""

import threading

from celery import Celery, chain, group
from celery.contrib.testing.worker import start_worker

app = Celery("demo", broker="memory://", backend="cache+memory://")
app.conf.update(
    task_acks_late=True,                 # ack AFTER the task finishes: a crashed worker's job is redelivered
    worker_prefetch_multiplier=1,        # don't hoard tasks: fair dispatch for long jobs
    task_time_limit=60, task_soft_time_limit=50,
    task_serializer="json", result_expires=3600,
    task_routes={"demo.send_email": {"queue": "emails"}},        # route heavy/slow work to its own workers
)
ATTEMPTS = {"n": 0}


@app.task(name="demo.add")
def add(x, y):
    return x + y


@app.task(name="demo.send_email", bind=True, autoretry_for=(ConnectionError,),
          retry_kwargs={"max_retries": 4, "countdown": 0})       # real code: retry_backoff=True, retry_jitter=True
def send_email(self, to: str):
    ATTEMPTS["n"] += 1
    if ATTEMPTS["n"] < 3:
        raise ConnectionError("smtp down")
    return f"sent to {to} (attempt {self.request.retries + 1})"


@app.task(name="demo.fetch_user")
def fetch_user(uid):
    return {"id": uid, "name": f"user{uid}"}


@app.task(name="demo.enrich")
def enrich(user):                                                # receives the previous task's result
    return {**user, "plan": "pro"}


if __name__ == "__main__":
    with start_worker(app, perform_ping_check=False, pool="solo", queues=["celery", "emails"], loglevel="ERROR"):
        print("1. delay() returns an AsyncResult immediately:")
        r = add.delay(2, 3)
        print("   result:", r.get(timeout=10), "| state:", r.state)

        print("\n2. autoretry on transient errors (routed to the 'emails' queue):")
        r = send_email.delay("ana@example.com")
        print("   ", r.get(timeout=20), "| total attempts:", ATTEMPTS["n"])

        print("\n3. canvas: chain (pipeline) and group (parallel):")
        print("   chain :", chain(fetch_user.s(7), enrich.s())().get(timeout=10))
        print("   group :", group(add.s(i, i) for i in range(4))().get(timeout=10))

        print("\n4. apply_async options: countdown (delay), expires, queue, priority")
        r = add.apply_async((10, 5), countdown=0, expires=60)
        print("   ", r.get(timeout=10))

    print("\nProduction checklist:")
    print(" - args must be JSON-serializable and SMALL: pass ids, load fresh data inside the task")
    print(" - acks_late + idempotent tasks (a task may run twice) | time limits | autoretry + backoff + jitter")
    print(" - separate queues per workload (emails, reports) | don't block on results inside tasks")
    print(" - run web and workers as separate processes/containers; monitor with Flower")
    print(" - FastAPI: use BackgroundTasks for tiny fire-and-forget work, Celery/RQ when it must survive restarts.")
