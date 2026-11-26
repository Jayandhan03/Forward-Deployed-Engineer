"""Redis queues and streams: a simple list queue vs durable streams with consumer groups.

LIST queue (LPUSH + BRPOP): trivial, but a worker that crashes after popping loses the job.
STREAM (XADD / XREADGROUP / XACK): messages persist, a consumer group splits work between workers, each
message must be ACKed, and un-acked ones can be claimed by another worker -> at-least-once delivery.
(In real projects you would usually use Celery/RQ/ARQ on top of this; see 08-async-and-workers.)

Needs: pip install redis fakeredis      Run:  python queues-and-streams.py
"""

import os

import redis

if os.getenv("REDIS_URL"):
    r = redis.Redis.from_url(os.environ["REDIS_URL"], decode_responses=True)
else:
    import fakeredis
    r = fakeredis.FakeRedis(decode_responses=True)


def order_ids(resp) -> list[str]:
    return [fields["order_id"] for _, msgs in resp for _, fields in msgs]


if __name__ == "__main__":
    r.flushdb()

    print("1. list queue (FIFO):")
    for i in range(3):
        r.lpush("jobs", f"job{i}")                     # producer
    print("   popped:", [r.rpop("jobs") for _ in range(3)], "| a real worker uses BRPOP to block-wait")
    print("   weakness: a popped job is gone from Redis; if the worker dies mid-job it is lost")

    print("\n2. stream + consumer group:")
    for i in range(4):
        r.xadd("orders", {"order_id": i, "item": "pen"})
    r.xgroup_create("orders", "workers", id="0")       # group starts at the beginning
    got = r.xreadgroup("workers", "worker-1", {"orders": ">"}, count=2)       # '>' = new, undelivered
    first_ids = [mid for _, msgs in got for mid, _ in msgs]
    print("   worker-1 received orders:", order_ids(got))
    print("   pending (delivered, not acked):", r.xpending("orders", "workers")["pending"])

    r.xack("orders", "workers", first_ids[0])          # finished the first job only
    print("   after one ack:", r.xpending("orders", "workers")["pending"], "pending")

    got2 = r.xreadgroup("workers", "worker-2", {"orders": ">"}, count=5)
    print("   worker-2 received (different messages):", order_ids(got2))

    print("\n3. worker-1 crashed holding an un-acked message -> another worker claims it:")
    claimed = r.xautoclaim("orders", "workers", "worker-2", min_idle_time=0, start_id="0", count=10)
    print("   worker-2 reclaimed orders:", [f["order_id"] for _, f in claimed[1]])

    print("\n4. streams keep history: XLEN =", r.xlen("orders"), "| trim with XADD ... MAXLEN ~ 10000")
    print("\nPick: LIST for throwaway jobs | STREAM for reliable work or event logs | Kafka for huge scale/replay")
    print("Make handlers idempotent: at-least-once means a job can run twice.")
