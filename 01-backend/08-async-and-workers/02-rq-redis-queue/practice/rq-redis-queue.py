"""RQ (Redis Queue): the simplest real job queue. Enqueue a function call, a separate worker runs it.

Model: producer `queue.enqueue(func, args)` -> job stored in Redis -> worker process pops it and runs it ->
result/exception stored on the job. Great for "send email", "generate PDF", "call slow API" off the request.

Here a fakeredis in-memory connection is used and a SimpleWorker runs in-process (burst mode = drain the queue
and exit), so no Redis server or second terminal is needed.
Real setup:  redis = Redis();  rq worker --url redis://localhost:6379   (in another terminal)

Needs: pip install rq fakeredis      Run:  python rq-redis-queue.py
"""

import fakeredis
from rq import Queue, Retry, SimpleWorker

import rq_jobs                                           # jobs live in an importable module (not __main__)
from rq_jobs import EMAILS_SENT, ATTEMPTS, always_fails, flaky, send_welcome

redis = fakeredis.FakeRedis()                            # real: Redis.from_url(os.environ["REDIS_URL"])


if __name__ == "__main__":
    high, default = Queue("high", connection=redis), Queue("default", connection=redis)

    print("1. enqueue returns immediately with a job handle (the API would return 202 + job id):")
    job = default.enqueue(send_welcome, "ana@example.com", job_timeout=30, result_ttl=3600)
    print("   status:", job.get_status(), "| id:", job.id[:8] + "...", "| queue length:", len(default))

    print("\n2. a worker runs it:")
    SimpleWorker([high, default], connection=redis).work(burst=True, logging_level="CRITICAL")
    job.refresh()
    print("   status:", job.get_status(), "| result:", job.return_value())

    print("\n3. priorities: workers listen to queues in order, so 'high' is drained first:")
    default.enqueue(send_welcome, "low@example.com")
    high.enqueue(send_welcome, "vip@example.com")
    EMAILS_SENT.clear()
    SimpleWorker([high, default], connection=redis).work(burst=True, logging_level="CRITICAL")
    print("   processed order:", EMAILS_SENT)

    print("\n4. retries with backoff (intervals in seconds; here 0 so the demo is instant):")
    j = default.enqueue(flaky, retry=Retry(max=3, interval=[0, 0, 0]))
    SimpleWorker([default], connection=redis).work(burst=True, logging_level="CRITICAL")
    for _ in range(3):                                   # retried jobs are re-queued; drain again
        SimpleWorker([default], connection=redis).work(burst=True, logging_level="CRITICAL")
    j.refresh()
    print("   status:", j.get_status(), "|", j.return_value(), "| attempts:", ATTEMPTS["n"])

    print("\n5. failure is recorded, not lost (RQ's failed registry = a built-in dead-letter list):")
    bad = default.enqueue(always_fails)
    SimpleWorker([default], connection=redis).work(burst=True, logging_level="CRITICAL")
    bad.refresh()
    print("   status:", bad.get_status(), "| failed registry size:", len(default.failed_job_registry))
    print("   error:", bad.latest_result().exc_string.strip().splitlines()[-1])
    default.failed_job_registry.requeue(bad.id)          # replay after fixing the bug
    print("   requeued -> queue length:", len(default))

    print("\nRQ vs Celery: RQ = tiny API, Redis only, fork-per-job, great for small/medium apps. Celery = routing,")
    print("canvas (chains/groups), beat scheduler, many brokers, more knobs and more footguns.")
    print("Rules: pass IDs not objects | small JSON-able args | set job_timeout | idempotent jobs | monitor with rq-dashboard.")
