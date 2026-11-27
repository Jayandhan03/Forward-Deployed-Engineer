"""Password hashing: argon2id (preferred) and bcrypt, salts, rehash-on-login, timing-safe compare.

Never store passwords, never use a fast hash (MD5/SHA-256: a GPU tries billions per second). Use a SLOW,
salted, memory/CPU-hard function. The salt is generated for you and stored inside the hash string.

Needs: pip install argon2-cffi bcrypt      Run:  python password-hashing.py
"""

import hashlib
import hmac
import time

import bcrypt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

ph = PasswordHasher()                                   # defaults = argon2id with sane cost parameters


def timed(fn):
    t = time.perf_counter()
    out = fn()
    return out, (time.perf_counter() - t) * 1000


if __name__ == "__main__":
    pw = "correct horse battery staple"

    print("1. why fast hashes are wrong:")
    _, ms = timed(lambda: [hashlib.sha256(pw.encode()).digest() for _ in range(10_000)])
    print(f"   10,000 SHA-256 hashes: {ms:.0f} ms  (attacker speed)")
    h, ms = timed(lambda: ph.hash(pw))
    print(f"   ONE argon2id hash    : {ms:.0f} ms  (slow on purpose)")

    print("\n2. argon2id: salt is random and embedded in the string")
    h1, h2 = ph.hash(pw), ph.hash(pw)
    print("  ", h1[:60] + "...")
    print("   same password, different hashes:", h1 != h2)
    print("   verify right:", ph.verify(h1, pw))
    try:
        ph.verify(h1, "wrong")
    except VerifyMismatchError:
        print("   verify wrong -> VerifyMismatchError")

    print("\n3. bcrypt (older, still fine; 72-byte password limit, so pre-hash very long inputs)")
    b = bcrypt.hashpw(pw.encode(), bcrypt.gensalt(rounds=12))
    print("  ", b.decode()[:30] + "...", "| check:", bcrypt.checkpw(pw.encode(), b), bcrypt.checkpw(b"nope", b))

    print("\n4. rehash on login: when you raise the cost, upgrade hashes as users log in")
    weak = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)
    old = weak.hash(pw)
    print("   needs rehash with current settings:", ph.check_needs_rehash(old))
    if ph.check_needs_rehash(old):
        ph.verify(old, pw)                              # verify first, then store the new hash
        new = ph.hash(pw)
        print("   stored new hash, needs rehash now:", ph.check_needs_rehash(new))

    print("\n5. timing-safe compare for any secret you compare yourself (tokens, API keys):")
    print("  ", hmac.compare_digest("abc123", "abc123"), hmac.compare_digest("abc123", "abc124"))

    print("\nRules: argon2id by default | never roll your own | unique random salt (automatic) | optional pepper")
    print("kept OUTSIDE the DB (env/KMS) | rate-limit login | same error for 'no user' and 'bad password'")
    print("| check against breached-password lists (HIBP k-anonymity API) | never log passwords.")
