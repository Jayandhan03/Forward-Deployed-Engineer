"""CDN and edge caching: cache headers, versioned (immutable) URLs, ETag revalidation, signed URLs.

A CDN (CloudFront, Cloudflare, Fastly) keeps copies of your responses at edge locations near users. Whether
and how long it may cache is decided by YOUR response headers. Here a tiny `edge()` simulates a shared cache so
you can see hits/misses/revalidation without any cloud account.

Needs: pip install fastapi httpx      Run:  python cdn_and_caching.py
"""

import base64
import hashlib
import hmac
import time

from fastapi import FastAPI, Request, Response
from fastapi.testclient import TestClient

app = FastAPI()
ASSET = b"body{color:#222}"
ETAG = '"' + hashlib.md5(ASSET).hexdigest()[:12] + '"'
SECRET = b"demo-signing-secret"


@app.get("/static/app.{ver}.css")
def versioned(ver: str):
    """Hash/version IN the filename: content never changes at this URL, so cache it for a year."""
    return Response(ASSET, media_type="text/css", headers={"Cache-Control": "public, max-age=31536000, immutable"})


@app.get("/avatar.png")
def revalidated(request: Request):
    """Same URL, content may change: allow caching but make the cache ASK (If-None-Match) -> cheap 304."""
    if request.headers.get("if-none-match") == ETAG:
        return Response(status_code=304, headers={"ETag": ETAG})
    return Response(ASSET, media_type="image/png", headers={"Cache-Control": "public, max-age=60", "ETag": ETAG})


@app.get("/api/me")
def private():
    """Per-user data must never sit in a shared cache."""
    return Response('{"name":"Ana"}', media_type="application/json", headers={"Cache-Control": "private, no-store"})


def sign(path: str, expires: int) -> str:
    mac = hmac.new(SECRET, f"{path}:{expires}".encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(mac).decode().rstrip("=")


@app.get("/secure/{name}")
def secure(name: str, expires: int, sig: str):
    """Signed URL (CloudFront signed URLs/cookies work on the same idea): expiring, tamper-proof access."""
    if expires < time.time() or not hmac.compare_digest(sig, sign(f"/secure/{name}", expires)):
        return Response("forbidden", status_code=403)
    return Response(b"private bytes", headers={"Cache-Control": "private, max-age=60"})


class Edge:
    """Minimal shared cache: stores responses whose headers allow it, honours max-age, revalidates with ETag."""

    def __init__(self, origin: TestClient):
        self.origin, self.store, self.stats = origin, {}, {"hit": 0, "miss": 0, "revalidated": 0, "bypass": 0}

    def get(self, url: str):
        entry = self.store.get(url)
        if entry and entry["expires"] > time.time():
            self.stats["hit"] += 1
            return "HIT", entry["resp"]
        headers = {"If-None-Match": entry["etag"]} if entry and entry["etag"] else {}
        r = self.origin.get(url, headers=headers)
        if r.status_code == 304:
            self.stats["revalidated"] += 1
            entry["expires"] = time.time() + 60
            return "REVALIDATED", entry["resp"]
        cc = r.headers.get("cache-control", "")
        if "no-store" in cc or "private" in cc or r.status_code != 200:
            self.stats["bypass"] += 1
            return "BYPASS", r
        max_age = int(cc.split("max-age=")[1].split(",")[0]) if "max-age=" in cc else 0
        self.store[url] = {"resp": r, "expires": time.time() + max_age, "etag": r.headers.get("etag")}
        self.stats["miss"] += 1
        return "MISS", r


if __name__ == "__main__":
    edge = Edge(TestClient(app))

    print("1. versioned asset (immutable, 1 year):")
    print("  ", [edge.get("/static/app.3f9a1c.css")[0] for _ in range(3)])

    print("\n2. private API response is never cached:")
    print("  ", [edge.get("/api/me")[0] for _ in range(2)])

    print("\n3. ETag revalidation (max-age expired -> ask origin, get a tiny 304 instead of the body):")
    print("  ", edge.get("/avatar.png")[0], edge.get("/avatar.png")[0])
    edge.store["/avatar.png"]["expires"] = 0                    # pretend 60s passed
    state, resp = edge.get("/avatar.png")
    print("  ", state, "(body still served from cache:", resp.content == ASSET, ")")

    print("\n4. signed URL:")
    c = TestClient(app)
    exp = int(time.time()) + 300
    good = f"/secure/report.pdf?expires={exp}&sig={sign('/secure/report.pdf', exp)}"
    print("   valid          ->", c.get(good).status_code)
    print("   tampered path  ->", c.get(good.replace("report", "other")).status_code)
    print("   expired        ->", c.get(f"/secure/report.pdf?expires={int(time.time()) - 1}&sig={sign('/secure/report.pdf', int(time.time()) - 1)}").status_code)

    print("\nedge stats:", edge.stats)
    print("\nHeaders cheat sheet: public/private | max-age (browser+CDN) | s-maxage (CDN only) | immutable | no-store |")
    print("ETag/Last-Modified + 304 | Vary (cache key includes that header: use sparingly) | stale-while-revalidate.")
    print("Invalidation is slow/costly (CloudFront /* invalidations): prefer versioned filenames and invalidate only HTML.")
    print("Typical setup: S3 (private) as origin behind CloudFront with Origin Access Control; images/JS/CSS cached long;")
    print("private downloads via signed URLs/cookies; keep query strings and cookies OUT of the cache key unless needed.")
