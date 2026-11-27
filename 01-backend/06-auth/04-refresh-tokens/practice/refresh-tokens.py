"""Refresh tokens: rotation, reuse detection and family revocation.

Access token = short-lived (minutes), stateless. Refresh token = long-lived (days), OPAQUE random string,
stored HASHED server-side so it can be revoked. On every refresh the old token is replaced (rotation). If an
OLD token is ever presented again, it was stolen: revoke the whole family and force a re-login.

Run:  python refresh-tokens.py      (stdlib only; in production the store is Postgres or Redis)
"""

import hashlib
import secrets
import time
from dataclasses import dataclass

REFRESH_TTL = 7 * 24 * 3600


@dataclass
class Row:
    family: str
    user: str
    expires: float
    used: bool = False
    revoked: bool = False


STORE: dict[str, Row] = {}                              # sha256(token) -> row (never store the raw token)


def _h(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()   # fast hash is fine: token is 256 random bits


def issue(user: str, family: str | None = None) -> str:
    token = secrets.token_urlsafe(32)
    STORE[_h(token)] = Row(family or secrets.token_hex(8), user, time.time() + REFRESH_TTL)
    return token


def revoke_family(family: str) -> None:
    for row in STORE.values():
        if row.family == family:
            row.revoked = True


def refresh(token: str) -> tuple[str, str]:
    """Returns (new_access_token_placeholder, new_refresh_token) or raises PermissionError."""
    row = STORE.get(_h(token))
    if row is None or row.expires < time.time():
        raise PermissionError("unknown or expired")
    if row.revoked:
        raise PermissionError("revoked")
    if row.used:                                        # REUSE DETECTED: someone replays an old token
        revoke_family(row.family)
        raise PermissionError("reuse detected: whole family revoked, user must log in again")
    row.used = True
    return f"access-for-{row.user}", issue(row.user, row.family)


def logout_everywhere(user: str) -> None:
    for row in STORE.values():
        if row.user == user:
            row.revoked = True


def attempt(label: str, token: str):
    try:
        access, new = refresh(token)
        print(f"   {label}: ok -> new access token + rotated refresh token")
        return new
    except PermissionError as e:
        print(f"   {label}: DENIED ({e})")


if __name__ == "__main__":
    print("1. normal rotation:")
    r1 = issue("alice")
    r2 = attempt("refresh #1 with r1", r1)
    r3 = attempt("refresh #2 with r2", r2)

    print("\n2. attacker replays the OLD token r1 (stolen earlier):")
    attempt("replay r1          ", r1)
    print("   now even the legitimate newest token is dead:")
    attempt("alice uses r3      ", r3)

    print("\n3. logout everywhere:")
    a = issue("bob"); b = issue("bob")
    logout_everywhere("bob")
    attempt("bob laptop         ", a)
    attempt("bob phone          ", b)

    print("\nStorage: web -> httpOnly + Secure + SameSite cookie scoped to the /auth/refresh path (JS can't read it).")
    print("Mobile -> secure keychain/keystore. Never localStorage. Access token lives in memory only.")
    print("Race: two tabs refreshing at once can trip reuse detection; allow a ~10s grace window or serialize refreshes.")
