"""Races beyond threads: lost updates in a DATABASE (check-then-act), the fixes, plus deadlock detection with lock timeouts.

The same bug shows up everywhere state is read, modified in your code, then written back while someone else does the same:
two requests both read balance=100, both subtract 30, both write 70 -> one withdrawal vanished.
Complements races_and_deadlocks.py (thread races + lock ordering). Uses sqlite3 (stdlib) so it runs anywhere.
Run:  python db_races_and_deadlock_fixes.py
"""

import os
import sqlite3
import tempfile
import threading
import time

DB = os.path.join(tempfile.mkdtemp(), "bank.db")


def connect():
    c = sqlite3.connect(DB, timeout=10, isolation_level=None, check_same_thread=False)   # autocommit; we manage BEGIN ourselves
    c.execute("PRAGMA journal_mode=WAL")
    return c


def reset(balance=100):
    c = connect()
    c.execute("CREATE TABLE IF NOT EXISTS acct (id INTEGER PRIMARY KEY, bal INTEGER, version INTEGER DEFAULT 0)")
    c.execute("DELETE FROM acct"); c.execute("INSERT INTO acct VALUES (1, ?, 0)", (balance,)); c.close()


def balance():
    c = connect(); b = c.execute("SELECT bal FROM acct WHERE id=1").fetchone()[0]; c.close(); return b


def withdraw_racy(amount):
    """BUG: read, think in Python, write back. The gap between SELECT and UPDATE is the race window."""
    c = connect()
    bal = c.execute("SELECT bal FROM acct WHERE id=1").fetchone()[0]
    time.sleep(0.01)                                       # request handling work widens the window
    c.execute("UPDATE acct SET bal=? WHERE id=1", (bal - amount,))
    c.close()


def withdraw_atomic(amount):
    """FIX 1: let the database do the arithmetic in ONE statement (atomic), and guard the invariant in the WHERE."""
    c = connect()
    cur = c.execute("UPDATE acct SET bal = bal - ? WHERE id=1 AND bal >= ?", (amount, amount))
    c.close()
    return cur.rowcount == 1                               # 0 rows = insufficient funds, no negative balance possible


def withdraw_locked(amount):
    """FIX 2: pessimistic lock. BEGIN IMMEDIATE takes the write lock up front (Postgres: SELECT ... FOR UPDATE)."""
    c = connect()
    c.execute("BEGIN IMMEDIATE")
    bal = c.execute("SELECT bal FROM acct WHERE id=1").fetchone()[0]
    time.sleep(0.01)
    ok = bal >= amount
    if ok:
        c.execute("UPDATE acct SET bal=? WHERE id=1", (bal - amount,))
    c.execute("COMMIT"); c.close()
    return ok


def withdraw_optimistic(amount, retries=50):
    """FIX 3: optimistic concurrency. Write only if the version is unchanged; otherwise re-read and retry (good when conflicts are rare)."""
    for attempt in range(retries):
        c = connect()
        bal, ver = c.execute("SELECT bal, version FROM acct WHERE id=1").fetchone()
        time.sleep(0.005)
        cur = c.execute("UPDATE acct SET bal=?, version=version+1 WHERE id=1 AND version=?", (bal - amount, ver))
        c.close()
        if cur.rowcount == 1:
            return attempt                                 # number of retries needed
    raise RuntimeError("too much contention")


def hammer(fn, n=10, amount=10):
    ts = [threading.Thread(target=fn, args=(amount,)) for _ in range(n)]
    [t.start() for t in ts]; [t.join() for t in ts]


if __name__ == "__main__":
    print("1. lost update: 10 concurrent withdrawals of 10 from a balance of 100 (correct final balance: 0)")
    reset(); hammer(withdraw_racy)
    print("   racy read-modify-write   ->", balance(), "(WRONG, and the exact number varies run to run: updates overwrote each other)")
    reset(); hammer(withdraw_atomic)
    print("   atomic UPDATE bal=bal-?  ->", balance())
    reset(); hammer(withdraw_locked)
    print("   BEGIN IMMEDIATE (lock)   ->", balance())
    reset(); retries = []
    hammer(lambda a: retries.append(withdraw_optimistic(a)))
    print("   optimistic version check ->", balance(), f"| total retries needed: {sum(retries)} (conflicts detected and redone)")

    print("\n2. invariant guard: withdraw 30 five times from 100 with the conditional UPDATE: only 3 may succeed")
    reset(); wins = []
    ts = [threading.Thread(target=lambda: wins.append(withdraw_atomic(30))) for _ in range(5)]
    [t.start() for t in ts]; [t.join() for t in ts]
    print("   successes:", sum(wins), "| balance:", balance(), "(never negative, no explicit lock needed)")

    print("\n3. which fix?")
    print("""   one statement can do it (increment, decrement with guard)  -> atomic UPDATE (best: fastest, no deadlocks)
   must read, compute in code, then write, conflicts COMMON   -> pessimistic lock (SELECT ... FOR UPDATE), short transactions
   same, but conflicts RARE (editing a document)               -> optimistic version/ETag column + retry (or HTTP 409/If-Match)
   exactly-once effects across retries                         -> idempotency keys + UNIQUE constraints (see 01-backend/08)
   cross-service / cross-process mutual exclusion              -> DB advisory lock or Redis lock with TTL (and fencing tokens)""")

    print("\n4. deadlock with timeouts as the safety net: two locks taken in OPPOSITE order")
    a, b, log = threading.Lock(), threading.Lock(), []
    def t1():
        with a:
            time.sleep(0.05)
            if b.acquire(timeout=0.3): b.release(); log.append("t1 ok")
            else: log.append("t1 TIMED OUT waiting for b (deadlock avoided, can retry/alert)")
    def t2():
        with b:
            time.sleep(0.05)
            if a.acquire(timeout=0.6): a.release(); log.append("t2 ok")
            else: log.append("t2 timed out")
    x, y = threading.Thread(target=t1), threading.Thread(target=t2)
    x.start(); y.start(); x.join(); y.join()
    print("  ", log)
    print("   Fixes: one global lock order (always a then b) | acquire(timeout) + retry | hold fewer locks | avoid calling out while locked.")
    print("   Databases detect deadlocks and kill one transaction (Postgres error 40P01): catch it and RETRY the whole transaction.")
    print("   Lock rows in a consistent order (ORDER BY id FOR UPDATE) to avoid DB deadlocks.")

    print("\nOther race flavours: check-then-create without a UNIQUE constraint (duplicate rows) | double-submit/double-click (idempotency) | cache stampede |")
    print("TOCTOU on files (exists() then open()) | read-your-writes on replicas | async code with an await between check and act.")
