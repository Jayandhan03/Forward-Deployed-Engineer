"""Caching patterns with Redis: cache-aside, TTL + jitter, stampede lock, negative caching.

Cache-aside: read cache -> on miss read DB -> fill cache. It is the default pattern.
Connects to REDIS_URL if set (e.g. redis://localhost:6379/0), otherwise uses fakeredis (in-memory).

Needs: pip install redis fakeredis      Run:  python caching-patterns.py
"""

import json
import os
import random
import threading
import time

import redis

if os.getenv("REDIS_URL"):
    r = redis.Redis.from_url(os.environ["REDIS_URL"], decode_responses=True)
else:
    import fakeredis
    r = fakeredis.FakeRedis(decode_responses=True)

DB = {1: {"id": 1, "name": "Alice"}, 2: {"id": 2, "name": "Bob"}}
db_reads = 0


def db_get_user(uid: int):
    global db_reads
    db_reads += 1
    time.sleep(0.05)                                   # pretend the DB is slow
    return DB.get(uid)


def ttl_with_jitter(base: int = 60) -> int:
    return base + random.randint(0, base // 10)        # keys written together don't all expire together


def get_user(uid: int):
    """Cache-aside + negative caching (remember 'not found' briefly so bad ids don't hammer the DB)."""
    key = f"user:{uid}"
    cached = r.get(key)
    if cached is not None:
        return json.loads(cached)                      # "null" -> cached miss -> None
    user = db_get_user(uid)
    r.set(key, json.dumps(user), ex=ttl_with_jitter(60) if user else 10)
    return user


def get_user_locked(uid: int):
    """Stampede protection: on a miss only ONE caller rebuilds; the rest wait and re-read the cache."""
    key = f"user:{uid}"
    for _ in range(50):
        cached = r.get(key)
        if cached is not None:
            return json.loads(cached)
        if r.set(f"lock:{key}", "1", nx=True, ex=5):   # NX = only if absent -> I won the lock
            try:
                user = db_get_user(uid)
                r.set(key, json.dumps(user), ex=ttl_with_jitter(60))
                return user
            finally:
                r.delete(f"lock:{key}")
        time.sleep(0.02)
    return db_get_user(uid)                            # lock holder died: fall back to the DB


def hammer(fn, uid: int, n: int = 20) -> int:
    global db_reads
    before = db_reads
    ts = [threading.Thread(target=fn, args=(uid,)) for _ in range(n)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    return db_reads - before


if __name__ == "__main__":
    r.flushdb()
    print("1. cache-aside:")
    for _ in range(3):
        get_user(1)
    print(f"   3 reads -> {db_reads} DB read(s); key TTL = {r.ttl('user:1')}s (60 + jitter)")

    print("\n2. negative caching (unknown id):")
    before = db_reads
    get_user(999); get_user(999); get_user(999)
    print(f"   3 reads of a missing user -> {db_reads - before} DB read(s); cached 'null' TTL = {r.ttl('user:999')}s")

    print("\n3. cache stampede, 20 threads hit one cold key:")
    r.delete("user:2")
    print(f"   without lock    : {hammer(get_user, 2)} DB reads (all miss together)")
    r.delete("user:2")
    print(f"   with SET NX lock: {hammer(get_user_locked, 2)} DB read(s)")

    print("\nPick: cache-aside by default | always set a TTL | jitter the TTL | lock or serve-stale for hot keys")
    print("Cache only data that is read often and changes rarely. Key naming: <entity>:<id>[:<variant>].")
