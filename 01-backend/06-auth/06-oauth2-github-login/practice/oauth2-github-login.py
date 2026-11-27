"""OAuth2 "Login with GitHub": same code flow as Google, but GitHub is plain OAuth2, NOT OpenID Connect.

Differences from Google: no ID token and no `openid` scope, so you call the API (GET /user, GET /user/emails)
with the access token to learn who the user is. The user id (`id`, a number) is the stable key; the email may be
private and must come from /user/emails, picking one that is primary AND verified.
The provider is simulated locally so this runs offline.

Needs: nothing (stdlib)      Run:  python oauth2-github-login.py
Real setup: GitHub -> Settings -> Developer settings -> OAuth Apps (or a GitHub App); secret in env vars.
"""

import secrets
from urllib.parse import parse_qs, urlencode, urlparse

CLIENT_ID, REDIRECT = "Iv1.demo", "https://myapp.com/auth/github/callback"

# ---- simulated GitHub ----
_codes: dict[str, str] = {}
_tokens = {"gho_demo_token": 583231}
_users = {583231: {"id": 583231, "login": "octocat", "name": "The Octocat", "email": None}}     # email hidden
_emails = {583231: [{"email": "noreply@users.example", "primary": False, "verified": True},
                    {"email": "octo@example.com", "primary": True, "verified": True}]}


def github_authorize(url: str) -> str:
    q = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
    code = secrets.token_hex(10)
    _codes[code] = q["state"]
    return f"{REDIRECT}?{urlencode({'code': code, 'state': q['state']})}"


def github_token_endpoint(code: str) -> dict:           # POST https://github.com/login/oauth/access_token
    if _codes.pop(code, None) is None:
        return {"error": "bad_verification_code"}       # GitHub returns 200 with an error body (a quirk)
    return {"access_token": "gho_demo_token", "token_type": "bearer", "scope": "read:user,user:email"}


def github_api(path: str, token: str):                  # GET https://api.github.com/user  (Authorization: Bearer)
    uid = _tokens.get(token)
    if uid is None:
        raise PermissionError("401 bad credentials")
    return _users[uid] if path == "/user" else _emails[uid]


# ---- YOUR APP ----
SESSION: dict = {}


def login_redirect() -> str:
    SESSION["state"] = secrets.token_urlsafe(16)
    return "https://github.com/login/oauth/authorize?" + urlencode({
        "client_id": CLIENT_ID, "redirect_uri": REDIRECT, "scope": "read:user user:email", "state": SESSION["state"]})


def callback(url: str) -> dict:
    q = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
    if not secrets.compare_digest(q.get("state", ""), SESSION.get("state", "x")):
        raise PermissionError("state mismatch (CSRF)")
    tok = github_token_endpoint(q["code"])
    if "error" in tok:
        raise PermissionError(tok["error"])
    profile = github_api("/user", tok["access_token"])
    email = profile["email"]
    if not email:                                        # private email: ask the emails endpoint
        email = next((e["email"] for e in github_api("/user/emails", tok["access_token"]) if e["primary"] and e["verified"]), None)
    return {"provider": "github", "provider_user_id": profile["id"], "login": profile["login"], "email": email}


if __name__ == "__main__":
    url = login_redirect()
    print("1. redirect to:", url[:70] + "...")
    ident = callback(github_authorize(url))
    print("2. identity assembled from 2 API calls:", ident)
    print("   key the account on (provider, provider_user_id), never on email or login (both can change).")

    print("\n3. state check:")
    login_redirect()
    try:
        callback(github_authorize(url).replace("state=", "state=x"))
    except PermissionError as e:
        print("   forged callback ->", e)

    print("\nGoogle vs GitHub:  OIDC ID token (verify JWT)  vs  no ID token (call the API)")
    print("                   email_verified claim         vs  pick primary+verified from /user/emails")
    print("                   PKCE supported                vs  PKCE supported now too; still use state")
    print("Account linking: only auto-link by email if the provider says it is verified, else it is an account takeover.")
    print("Production tip: Authlib or fastapi-sso wrap this flow; or delegate to Auth0/Clerk/Cognito/Supabase Auth.")
