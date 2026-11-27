"""JWT access tokens with PyJWT: structure, claims, HS256 vs RS256, verifying correctly, classic attacks.

A JWT = base64url(header).base64url(payload).signature. It is SIGNED, not encrypted: anyone can read the
payload, nobody can change it without breaking the signature. Keep access tokens short-lived (5-15 min).

Needs: pip install pyjwt cryptography      Run:  python jwt-access-tokens.py
"""

import base64
import json
import time

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

SECRET = "demo-only-32+ chars-use-a-secret-manager"
ISS, AUD = "https://api.example.com", "example-web"


def make_token(sub: str, minutes: int = 15, key=SECRET, alg="HS256", **extra) -> str:
    now = int(time.time())
    claims = {"sub": sub, "iss": ISS, "aud": AUD, "iat": now, "exp": now + minutes * 60, **extra}
    return jwt.encode(claims, key, algorithm=alg)


def verify(token: str, key=SECRET, algs=("HS256",)) -> dict:
    # ALWAYS pin algorithms, and check exp/aud/iss. Never trust the alg in the token header.
    return jwt.decode(token, key, algorithms=list(algs), audience=AUD, issuer=ISS,
                      options={"require": ["exp", "sub", "iss", "aud"]})


def b64json(part: str) -> dict:
    return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))


if __name__ == "__main__":
    t = make_token("user-42", role="admin")
    h, p, s = t.split(".")
    print("1. structure:", f"{len(h)}+{len(p)}+{len(s)} chars")
    print("   header :", b64json(h))
    print("   payload:", b64json(p), "<- readable by anyone: no secrets in here")

    print("\n2. verify ok ->", verify(t)["sub"])

    print("\n3. failures you must handle:")
    for label, tok, kw in [
        ("expired", make_token("u", minutes=-1), {}),
        ("tampered payload", h + "." + base64.urlsafe_b64encode(b'{"sub":"admin"}').decode().rstrip("=") + "." + s, {}),
        ("wrong secret", make_token("u", key="another-secret-another-secret-123"), {}),
    ]:
        try:
            verify(tok, **kw)
        except jwt.PyJWTError as e:
            print(f"   {label:18} -> {type(e).__name__}")

    print("\n4. 'alg: none' attack: attacker strips the signature and says no algorithm")
    none_tok = jwt.encode({"sub": "admin", "iss": ISS, "aud": AUD, "exp": int(time.time()) + 60}, None, algorithm="none")
    try:
        verify(none_tok)
    except jwt.PyJWTError as e:
        print("   rejected because we pinned algorithms ->", type(e).__name__)

    print("\n5. RS256 (asymmetric): sign with the private key, anyone verifies with the public key")
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    rt = make_token("user-42", key=priv, alg="RS256")
    print("   verified with PUBLIC key only:", verify(rt, key=priv.public_key(), algs=("RS256",))["sub"])
    print("   use RS256/EdDSA when other services verify tokens (publish keys at a JWKS URL, add a `kid`);")
    print("   HS256 when one service signs and verifies with a shared secret.")

    print("\nRules: short exp | pin algorithms | validate iss+aud+exp | no sensitive data in payload | keep secrets")
    print("out of git | JWTs can't be revoked before exp, so keep them short and pair with refresh tokens.")
