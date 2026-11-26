"""Redis pub/sub: fire-and-forget broadcast to whoever is listening RIGHT NOW.

Publishers send to a channel, every current subscriber gets a copy. Nothing is stored: a subscriber that is
offline or slow misses the message. Use it for live fan-out (WebSocket broadcast across app instances,
cache-invalidation signals). For anything that must not be lost, use a stream (next topic).

Needs: pip install redis fakeredis      Run:  python pub-sub.py
"""

import os
import threading
import time

import redis

if os.getenv("REDIS_URL"):
    r = redis.Redis.from_url(os.environ["REDIS_URL"], decode_responses=True)
else:
    import fakeredis
    server = fakeredis.FakeServer()                    # shared in-memory server so pub and sub see each other
    r = fakeredis.FakeRedis(server=server, decode_responses=True)


def listener(name: str, patterns: list[str], received: list, ready: threading.Event) -> None:
    ps = r.pubsub(ignore_subscribe_messages=True)
    ps.psubscribe(*patterns)
    ready.set()
    deadline = time.time() + 1.5
    while time.time() < deadline:
        msg = ps.get_message(timeout=0.1)
        if msg:
            received.append((name, msg["channel"], msg["data"]))
    ps.close()


if __name__ == "__main__":
    got: list = []
    evs = [threading.Event(), threading.Event()]
    ts = [threading.Thread(target=listener, args=("A", ["chat:room1"], got, evs[0])),
          threading.Thread(target=listener, args=("B", ["chat:*"], got, evs[1]))]      # B uses a pattern
    [t.start() for t in ts]
    [e.wait() for e in evs]
    time.sleep(0.2)                                    # let the subscriptions register

    n1 = r.publish("chat:room1", "hello room1")        # returns the number of subscribers that received it
    n2 = r.publish("chat:room2", "hello room2")
    print("1. publish() reached:", n1, "and", n2, "subscribers  (room1: A + B, room2: only B)")
    [t.join() for t in ts]
    for row in sorted(got):
        print("  ", row)

    print("\n2. nobody listening ->", r.publish("chat:room1", "lost forever"), "subscribers (message is gone)")

    print("\nTypical use: each app instance subscribes; a message published by any instance is pushed to the")
    print("WebSocket clients connected to every instance. At-most-once delivery, no history, no acks.")
