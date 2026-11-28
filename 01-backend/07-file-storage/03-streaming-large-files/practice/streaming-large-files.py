"""Streaming large files: constant memory, size caps, range requests, resumable downloads.

Never `await file.read()` or `response.content` on something big: memory = file size x concurrent users.
Stream in chunks instead, so memory stays flat (~chunk size) whatever the file size.

Needs: pip install fastapi httpx      Run:  python streaming-large-files.py
"""

import hashlib
import os
import tempfile

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from fastapi.testclient import TestClient

CHUNK = 64 * 1024
MAX_UPLOAD = 20 * 1024 * 1024
STORE = tempfile.mkdtemp()
app = FastAPI()


@app.put("/files/{name}")
async def upload(name: str, request: Request):
    """Raw-body upload streamed to disk (or S3 multipart) with a hard size cap and a running checksum."""
    path = os.path.join(STORE, os.path.basename(name))        # basename: blocks ../ path traversal
    size, sha = 0, hashlib.sha256()
    with open(path, "wb") as f:
        async for chunk in request.stream():
            size += len(chunk)
            if size > MAX_UPLOAD:
                f.close(); os.remove(path)
                raise HTTPException(413, "file too large")
            sha.update(chunk)
            f.write(chunk)
    return {"bytes": size, "sha256": sha.hexdigest()[:16]}


def iter_file(path: str, start: int = 0, end: int | None = None):
    with open(path, "rb") as f:
        f.seek(start)
        remaining = None if end is None else end - start + 1
        while True:
            n = CHUNK if remaining is None else min(CHUNK, remaining)
            data = f.read(n) if n else b""
            if not data:
                break
            yield data
            if remaining is not None:
                remaining -= len(data)


@app.get("/files/{name}")
def download(name: str, request: Request):
    """Streams the file; honours `Range: bytes=a-b` so clients can resume or seek (video, big downloads)."""
    path = os.path.join(STORE, os.path.basename(name))
    if not os.path.exists(path):
        raise HTTPException(404)
    total = os.path.getsize(path)
    rng = request.headers.get("range")
    headers = {"Accept-Ranges": "bytes"}
    if rng and rng.startswith("bytes="):
        a, _, b = rng[6:].partition("-")
        start, end = int(a or 0), min(int(b) if b else total - 1, total - 1)
        if start > end or start >= total:
            return Response(status_code=416, headers={"Content-Range": f"bytes */{total}"})
        headers |= {"Content-Range": f"bytes {start}-{end}/{total}", "Content-Length": str(end - start + 1)}
        return StreamingResponse(iter_file(path, start, end), status_code=206, headers=headers,
                                 media_type="application/octet-stream")
    headers["Content-Length"] = str(total)
    return StreamingResponse(iter_file(path), headers=headers, media_type="application/octet-stream")


if __name__ == "__main__":
    c = TestClient(app)
    payload = os.urandom(8 * 1024 * 1024)

    print("1. streamed upload of 8 MB (chunks, running checksum):")
    r = c.put("/files/video.bin", content=(payload[i:i + CHUNK] for i in range(0, len(payload), CHUNK)))
    print("  ", r.json(), "| sha matches:", hashlib.sha256(payload).hexdigest()[:16] == r.json()["sha256"])

    print("\n2. size cap enforced mid-stream (no need to buffer the whole body first):")
    r = c.put("/files/huge.bin", content=(b"x" * CHUNK for _ in range(400)))
    print("   25 MB attempt ->", r.status_code, r.json()["detail"], "| partial file removed:", not os.path.exists(os.path.join(STORE, "huge.bin")))

    print("\n3. range requests (resume a download that died at byte 1,000,000):")
    r = c.get("/files/video.bin", headers={"Range": "bytes=1000000-1000009"})
    print("   status", r.status_code, "|", r.headers["content-range"], "| got", len(r.content), "bytes",
          "| correct:", r.content == payload[1000000:1000010])
    r = c.get("/files/video.bin", headers={"Range": "bytes=99999999-"})
    print("   range past end ->", r.status_code)

    print("\n4. full download streams with Content-Length:", len(c.get("/files/video.bin").content) == len(payload))

    print("\nWith S3: upload_fileobj streams + multipart automatically; download with get_object()['Body'].iter_chunks()")
    print("or a presigned URL (S3 supports Range natively). Resumable uploads: S3 multipart (track part numbers) or tus.")
    print("Rules: never read whole files into memory | cap size while streaming | basename() user filenames |")
    print("checksum for integrity | proxy timeouts/limits (nginx client_max_body_size) must match.")
