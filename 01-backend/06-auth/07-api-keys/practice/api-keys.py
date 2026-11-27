"""API keys: machine-to-machine auth. Generate, show once, store only a hash, verify in constant time.

Format: <prefix>_<public_id>_<secret>. The prefix makes leaked keys greppable (secret scanning), the public id
is the DB lookup, the secret is random and never stored, only its hash. Show the full key ONCE at creation.

Run:  python api-keys.py      (stdlib only)
"""

import hashlib
import hmac
import secrets
import time

DB: dict[str, dict] = {}                                # public_id -> record


def create_key(owner: str, scopes: list[str], days: int | None = 90) -> str:
    public_id = secrets.token_hex(4)
    secret = secrets.token_urlsafe(32)
    DB[public_id] = {
        "owner": owner,
        "hash": hashlib.sha256(secret.encode()).hexdigest(),   # SHA-256 is fine: secret has 256 random bits
        "scopes": scopes,
        "expires": time.time() + days * 86400 if days else None,
        "revoked": False,
        "last_used": None,
    }
    return f"sk_live_{public_id}_{secret}"


def verify_key(presented: str, needed_scope: str) -> dict:
    try:
        _, _, public_id, secret = presented.split("_", 3)
    except ValueError:
        raise PermissionError("malformed key")
    rec = DB.get(public_id)
    candidate = hashlib.sha256(secret.encode()).hexdigest()
    expected = rec["hash"] if rec else "0" * 64              # always compare, so timing doesn't reveal the id exists
    if not hmac.compare_digest(candidate, expected) or rec is None:
        raise PermissionError("invalid key")
    if rec["revoked"]:
        raise PermissionError("revoked")
    if rec["expires"] and rec["expires"] < time.time():
        raise PermissionError("expired")
    if needed_scope not in rec["scopes"]:
        raise PermissionError(f"missing scope {needed_scope!r}")
    rec["last_used"] = time.time()
    return rec


def check(label: str, key: str, scope: str):
    try:
        rec = verify_key(key, scope)
        print(f"   {label:24} -> OK ({rec['owner']})")
    except PermissionError as e:
        print(f"   {label:24} -> DENIED ({e})")


if __name__ == "__main__":
    key = create_key("acme-corp", ["read:orders"])
    pid = key.split("_")[2]
    print("1. created (shown once):", key[:22] + "...")
    print("   stored in DB         :", {k: (v[:12] + "..." if k == "hash" else v) for k, v in DB[pid].items() if k in ("hash", "scopes")})

    print("\n2. verifying:")
    check("right key + scope", key, "read:orders")
    check("right key, wrong scope", key, "write:orders")
    check("tampered secret", key[:-3] + "xxx", "read:orders")
    check("garbage", "hello", "read:orders")
    DB[pid]["revoked"] = True
    check("after revoke", key, "read:orders")

    print("\nRules: prefix + random secret | store hash only | scopes (least privilege) | expiry + rotation with overlap")
    print("| revoke instantly | per-key rate limits | log last_used | send via 'Authorization: Bearer' or 'X-API-Key'")
    print("header, never in the URL. Use for server-to-server; use OAuth/JWT for end users.")
