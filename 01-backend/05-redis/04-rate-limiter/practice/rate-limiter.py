"""Rate limiting with Redis: fixed window (INCR+EXPIRE) and sliding window (sorted set).

Why Redis: the counters are shared by every app instance, and INCR/EXPIRE are atomic and fast.
(The in-memory token bucket in 02-fastapi only works for a single process.)

Needs: pip install redis fakeredis      Run:  python rate-limiter.py
"""

import os
import time
import uuid

import redis

if os.getenv("REDIS_URL"):
    r = redis.Redis.from_url(os.environ["REDIS_URL"], decode_responses=True)
else:
    import fakeredis
    r = fakeredis.FakeRedis(decode_responses=True)


def fixed_window(key: str, limit: int, window_s: int) -> tuple[bool, int]:
    """Cheapest. Weakness: a burst at the boundary can let through up to 2x limit."""
    bucket = f"rl:fw:{key}:{int(time.time() // window_s)}"
    pipe = r.pipeline()
    pipe.incr(bucket)
    pipe.expire(bucket, window_s)
    count, _ = pipe.execute()
    return count <= limit, max(0, limit - count)


def sliding_window(key: str, limit: int, window_s: int) -> tuple[bool, int]:
    """Accurate: store each request's timestamp in a sorted set, drop the old ones, count the rest."""
    k, now = f"rl:sw:{key}", time.time()
    pipe = r.pipeline()
    pipe.zremrangebyscore(k, 0, now - window_s)
    pipe.zadd(k, {f"{now}:{uuid.uuid4().hex[:6]}": now})
    pipe.zcard(k)
    pipe.expire(k, window_s)
    _, _, count, _ = pipe.execute()
    return count <= limit, max(0, limit - count)


if __name__ == "__main__":
    r.flushdb()
    print("1. fixed window, limit 3 per 10s (may straddle a window edge if run at the wrong instant):")
    print("  ", [fixed_window("ip:1.2.3.4", 3, 10)[0] for _ in range(5)], "<- 4th and 5th blocked")
    print("   another client is independent:", fixed_window("ip:9.9.9.9", 3, 10))

    print("\n2. sliding window, limit 3 per 1s:")
    print("  ", [sliding_window("user:7", 3, 1)[0] for _ in range(5)])
    time.sleep(1.1)
    print("   after the window slides:", sliding_window("user:7", 3, 1)[0], "<- allowed again")

    print("\nIn FastAPI: a dependency/middleware calls this, returns 429 + Retry-After when blocked,")
    print("and sets X-RateLimit-Remaining. Key by user id when logged in, else by IP.")
    print("For exact atomicity under heavy load, run the steps in a Lua script (r.register_script).")
    print("Decide fail-open vs fail-closed for when Redis is down (usually fail-open).")
