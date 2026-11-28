"""Idempotency and retries: networks fail, clients retry, queues redeliver. The same request WILL arrive twice.

Idempotent = doing it N times has the same effect as doing it once. Retries are only safe when operations are
idempotent. Two tools: (1) retry with exponential backoff + jitter, (2) idempotency keys that dedupe the effect.

Run:  python idempotency-and-retries.py     (stdlib only)
"""

import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor

# ---------- 1. retries: backoff + jitter, only for transient errors ----------


class Transient(Exception):
    pass


def retry(fn, attempts=5, base=0.01, cap=1.0):
    for n in range(1, attempts + 1):
        try:
            return fn()
        except Transient:
            if n == attempts:
                raise
            delay = random.uniform(0, min(cap, base * 2 ** n))      # "full jitter": avoids retry stampedes
            time.sleep(delay)


calls = {"n": 0}


def flaky_api():
    calls["n"] += 1
    if calls["n"] < 4:
        raise Transient("503")
    return "ok"


# ---------- 2. the double-charge bug, and the idempotency-key fix ----------
BALANCE = {"alice": 100}
CHARGES: list[dict] = []
SEEN: dict[str, dict] = {}                                        # idempotency key -> stored response (DB table + UNIQUE)
LOCK = threading.Lock()


def charge_naive(user: str, amount: int, key: str | None = None) -> dict:
    BALANCE[user] -= amount
    CHARGES.append({"user": user, "amount": amount})
    return {"charged": amount}


def charge_idempotent(user: str, amount: int, key: str) -> dict:
    """Same key -> same response, effect applied once. In SQL: INSERT ... ON CONFLICT (key) DO NOTHING,
    in the SAME transaction as the effect, so check and write can't race."""
    with LOCK:                                                    # stands in for the unique constraint
        if key in SEEN:
            return SEEN[key]
        BALANCE[user] -= amount
        CHARGES.append({"user": user, "amount": amount})
        SEEN[key] = {"charged": amount, "replayed": False}
        return SEEN[key] | {"replayed": False}


def demo_charge(fn, label):
    BALANCE["alice"] = 100
    CHARGES.clear()
    SEEN.clear()
    # client timed out and retried 3 times concurrently with the SAME key
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(lambda _: fn("alice", 30, "order-991"), range(3)))
    print(f"   {label:22} balance={BALANCE['alice']} charges={len(CHARGES)}")


# ---------- 3. idempotent consumers: a message processed twice ----------
PROCESSED: set[str] = set()
TOTAL = {"emails": 0}


def handle_message(msg_id: str):
    if msg_id in PROCESSED:                                       # dedupe by message id (persist it atomically with the effect)
        return "skipped duplicate"
    TOTAL["emails"] += 1
    PROCESSED.add(msg_id)
    return "processed"


if __name__ == "__main__":
    print("1. retry with exponential backoff + full jitter:")
    print("   result:", retry(flaky_api), "after", calls["n"], "calls (only Transient errors are retried;")
    print("   never retry 4xx validation errors, they will fail forever)")

    print("\n2. client retries a payment 3x (timeout, the first request may have succeeded):")
    demo_charge(charge_naive, "naive (BUG)")
    demo_charge(charge_idempotent, "with idempotency key")

    print("\n3. at-least-once delivery -> idempotent consumer:")
    print("   ", [handle_message("msg-1") for _ in range(3)], "| emails sent:", TOTAL["emails"])

    print("\nNaturally idempotent: PUT, DELETE, 'set status=paid', upsert by unique key.  NOT: POST create, 'balance -= x',")
    print("'send email', 'increment counter'. Make them idempotent with a key + unique constraint.")
    print("API pattern (Stripe-style): client sends `Idempotency-Key: <uuid>`; server stores key + request hash +")
    print("response; same key+same body -> replay stored response; same key+different body -> 422; expire keys after ~24h.")
    print("Rules: retry only transient failures | exponential backoff + jitter | cap attempts | timeouts on every call |")
    print("dedupe with a unique constraint, not 'check then insert' | after the last retry -> dead-letter queue (next).")
