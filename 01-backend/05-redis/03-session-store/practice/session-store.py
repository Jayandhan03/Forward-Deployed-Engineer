"""Session store in Redis: server-side sessions with a sliding TTL.

The browser holds only a random session id (cookie). The data lives in Redis, so any app server can read it,
you can log a user out instantly (delete the key), and the TTL cleans up abandoned sessions for free.

Needs: pip install redis fakeredis      Run:  python session-store.py
"""

import json
import os
import secrets
import time

import redis

if os.getenv("REDIS_URL"):
    r = redis.Redis.from_url(os.environ["REDIS_URL"], decode_responses=True)
else:
    import fakeredis
    r = fakeredis.FakeRedis(decode_responses=True)

SESSION_TTL = 1800                                     # 30 min idle timeout


def create_session(user_id: int, **data) -> str:
    sid = secrets.token_urlsafe(32)                    # unguessable: 256 bits from the OS CSPRNG
    key = f"sess:{sid}"
    r.hset(key, mapping={"user_id": user_id, **{k: json.dumps(v) for k, v in data.items()}})
    r.expire(key, SESSION_TTL)
    r.sadd(f"user_sessions:{user_id}", sid)            # index so we can "log out everywhere"
    return sid


def get_session(sid: str, ttl: int = SESSION_TTL):
    key = f"sess:{sid}"
    data = r.hgetall(key)
    if not data:
        return None
    r.expire(key, ttl)                                 # sliding expiry: activity extends the session
    return data


def destroy_session(sid: str) -> None:
    uid = r.hget(f"sess:{sid}", "user_id")
    r.delete(f"sess:{sid}")
    if uid:
        r.srem(f"user_sessions:{uid}", sid)


def logout_everywhere(user_id: int) -> int:
    sids = r.smembers(f"user_sessions:{user_id}")
    if sids:
        r.delete(*[f"sess:{s}" for s in sids])
    r.delete(f"user_sessions:{user_id}")
    return len(sids)


if __name__ == "__main__":
    r.flushdb()
    sid = create_session(7, role="admin")
    print("1. created session id:", sid[:12] + "...", "| TTL:", r.ttl(f"sess:{sid}"), "s")
    print("2. read it back      :", get_session(sid))

    r.expire(f"sess:{sid}", 2)                         # pretend the session is about to expire
    get_session(sid)                                   # activity -> TTL is pushed back out
    print("3. TTL was 2s, after one request (sliding expiry) it is", r.ttl(f"sess:{sid}"), "s")

    create_session(7)
    print("4. two devices logged in:", r.scard("user_sessions:7"), "sessions")
    print("   logout_everywhere removed", logout_everywhere(7), "| get_session ->", get_session(sid))

    s3 = create_session(8)
    r.expire(f"sess:{s3}", 1)
    time.sleep(1.1)
    print("5. idle session after TTL ->", get_session(s3), "(Redis expired it, no cleanup job)")

    print("\nSession vs JWT: sessions are revocable instantly; JWTs are stateless but hard to revoke.")
    print("Cookie flags: HttpOnly, Secure, SameSite=Lax. Rotate the id on login (prevents session fixation).")
