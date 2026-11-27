"""OAuth2 + OpenID Connect "Login with Google": authorization code flow with PKCE, state, and ID-token checks.

Flow: your app redirects the user to Google -> user consents -> Google redirects back with ?code&state ->
your BACKEND swaps the code for tokens (server-to-server) -> you VERIFY the ID token -> create your own session.
Here the provider is simulated locally (no network, no credentials), but every check is the real one.

Needs: pip install pyjwt cryptography      Run:  python oauth2-google-login.py
Real setup: Google Cloud Console -> OAuth client (Web) -> add redirect URI; keep client_secret in env vars.
"""

import base64
import hashlib
import secrets
import time
from urllib.parse import parse_qs, urlencode, urlparse

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

CLIENT_ID, REDIRECT = "my-app.apps.googleusercontent.com", "https://myapp.com/auth/google/callback"
ISSUER = "https://accounts.google.com"

# ---- simulated Google: signs ID tokens with its private key; apps verify via the public JWKS ----
_google_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
_codes: dict[str, dict] = {}


def google_authorize(url: str) -> str:                  # what the user's browser does after consenting
    q = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
    code = secrets.token_urlsafe(16)
    _codes[code] = {"challenge": q["code_challenge"], "nonce": q["nonce"]}
    return f"{REDIRECT}?{urlencode({'code': code, 'state': q['state']})}"


def google_token_endpoint(code: str, verifier: str) -> dict:   # POST https://oauth2.googleapis.com/token
    rec = _codes.pop(code, None)                              # codes are single use
    if not rec:
        raise PermissionError("invalid_grant")
    if base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode() != rec["challenge"]:
        raise PermissionError("PKCE verifier mismatch")
    now = int(time.time())
    id_token = jwt.encode({"iss": ISSUER, "aud": CLIENT_ID, "sub": "1098765", "email": "ana@example.com",
                           "email_verified": True, "nonce": rec["nonce"], "iat": now, "exp": now + 3600},
                          _google_key, algorithm="RS256")
    return {"access_token": "ya29.demo", "id_token": id_token}


# ---- YOUR APP ----
SESSION: dict = {}                                       # per-browser-session store (cookie-backed in reality)


def login_redirect() -> str:
    SESSION["state"] = secrets.token_urlsafe(16)         # CSRF protection for the callback
    SESSION["nonce"] = secrets.token_urlsafe(16)         # binds the ID token to this login (replay protection)
    SESSION["verifier"] = secrets.token_urlsafe(48)      # PKCE secret, never leaves the server
    challenge = base64.urlsafe_b64encode(hashlib.sha256(SESSION["verifier"].encode()).digest()).rstrip(b"=").decode()
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode({
        "client_id": CLIENT_ID, "redirect_uri": REDIRECT, "response_type": "code",
        "scope": "openid email profile", "state": SESSION["state"], "nonce": SESSION["nonce"],
        "code_challenge": challenge, "code_challenge_method": "S256"})


def callback(url: str) -> dict:
    q = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
    if not secrets.compare_digest(q.get("state", ""), SESSION.get("state", "x")):
        raise PermissionError("state mismatch (CSRF)")
    tokens = google_token_endpoint(q["code"], SESSION["verifier"])
    claims = jwt.decode(tokens["id_token"], _google_key.public_key(), algorithms=["RS256"],
                        audience=CLIENT_ID, issuer=ISSUER)             # verify signature, aud, iss, exp
    if claims["nonce"] != SESSION["nonce"]:
        raise PermissionError("nonce mismatch")
    if not claims.get("email_verified"):
        raise PermissionError("unverified email: do not link accounts on it")
    return claims


if __name__ == "__main__":
    auth_url = login_redirect()
    print("1. redirect user to:", auth_url[:75] + "...")
    print("   params:", sorted(parse_qs(urlparse(auth_url).query)))

    back = google_authorize(auth_url)
    claims = callback(back)
    print("\n2. callback OK. Verified ID token claims:", {k: claims[k] for k in ("sub", "email", "email_verified")})
    print("   Identify the user by `sub` (stable), NOT by email (can change). Then upsert the user and issue YOUR session/JWT.")

    print("\n3. attacks that must fail:")
    login_redirect(); good = google_authorize(login_redirect())
    for label, url in [("forged state (CSRF)", good.split("state=")[0] + "state=evil")]:
        try:
            callback(url)
        except PermissionError as e:
            print(f"   {label:24} -> blocked ({e})")
    url2 = login_redirect(); back2 = google_authorize(url2); callback(back2)
    try:
        google_token_endpoint(parse_qs(urlparse(back2).query)["code"][0], SESSION["verifier"])
    except PermissionError as e:
        print(f"   {'replayed auth code':24} -> blocked ({e})")

    print("\nRules: state + nonce + PKCE | exchange the code on the backend only | verify ID token (sig, iss, aud, exp)")
    print("| exact redirect URI | key users by `sub` | minimal scopes | Google = OIDC (ID token), so no extra profile call.")
