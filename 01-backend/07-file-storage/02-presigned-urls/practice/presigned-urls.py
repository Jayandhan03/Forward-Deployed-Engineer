"""Presigned URLs: let the CLIENT talk to S3 directly, so big files never pass through your API.

Your API (authenticated) signs a short-lived URL that allows ONE operation on ONE key. The browser then PUTs or
GETs straight to S3. Your server saves bandwidth/CPU/memory and only handles tiny JSON requests.

Upload flow:  1) client asks API "I want to upload X"  2) API checks auth/limits, returns {key, url}
              3) client PUTs the file to the url  4) client tells API "done" (or S3 event)  5) API verifies with
              head_object and marks the file as ready. Never trust step 4 without step 5.

Runs on `moto` (fake S3). Moto does not enforce signatures/expiry, so the security rules are shown as the
parameters you would sign plus the checks you do yourself (head_object), not by S3 rejecting a bad request.

Needs: pip install boto3 "moto[s3]" requests      Run:  python presigned-urls.py
"""

import os
import uuid
from urllib.parse import parse_qs, urlparse

import boto3
import requests
from botocore.config import Config
from moto import mock_aws

os.environ.update(AWS_ACCESS_KEY_ID="test", AWS_SECRET_ACCESS_KEY="test", AWS_DEFAULT_REGION="us-east-1")
BUCKET = "my-app-uploads"
ALLOWED = {"image/png": ".png", "image/jpeg": ".jpg", "application/pdf": ".pdf"}
MAX_BYTES = 5 * 1024 * 1024


def create_upload(s3, user_id: int, content_type: str) -> dict:
    """Endpoint 1: authenticated, validated, returns a URL valid for 5 minutes."""
    if content_type not in ALLOWED:
        raise ValueError("type not allowed")
    key = f"users/{user_id}/{uuid.uuid4().hex}{ALLOWED[content_type]}"
    url = s3.generate_presigned_url("put_object", ExpiresIn=300,
                                    Params={"Bucket": BUCKET, "Key": key, "ContentType": content_type})
    return {"key": key, "url": url, "headers": {"Content-Type": content_type}}      # client MUST send this header


def confirm_upload(s3, user_id: int, key: str) -> dict:
    """Endpoint 2: verify what actually landed. Never trust the client's claim."""
    if not key.startswith(f"users/{user_id}/"):
        raise PermissionError("not your key")
    head = s3.head_object(Bucket=BUCKET, Key=key)
    if head["ContentLength"] > MAX_BYTES:
        s3.delete_object(Bucket=BUCKET, Key=key)
        raise ValueError("too large, deleted")
    return {"key": key, "size": head["ContentLength"], "type": head["ContentType"], "status": "ready"}


@mock_aws
def main() -> None:
    s3 = boto3.client("s3", config=Config(signature_version="s3v4"))      # SigV4 -> X-Amz-Expires in the URL
    s3.create_bucket(Bucket=BUCKET)

    print("1. API issues a presigned PUT:")
    grant = create_upload(s3, user_id=42, content_type="image/png")
    q = parse_qs(urlparse(grant["url"]).query)
    print("   key    :", grant["key"])
    print("   url    :", grant["url"].split("?")[0], "+ signed query:", sorted(q)[:4], "...")
    print("   expiry :", q.get("X-Amz-Expires", q.get("Expires", ["?"]))[0], "seconds | signed headers must match")

    print("\n2. client uploads straight to S3 (no bytes through your API):")
    r = requests.put(grant["url"], data=b"\x89PNG fake image bytes", headers=grant["headers"])
    print("   S3 responded", r.status_code)

    print("\n3. client says 'done'; API verifies:")
    print("   ", confirm_upload(s3, 42, grant["key"]))
    try:
        confirm_upload(s3, 99, grant["key"])
    except PermissionError as e:
        print("    other user confirming it ->", e)

    print("\n4. rejected before signing:")
    try:
        create_upload(s3, 42, "application/x-msdownload")
    except ValueError as e:
        print("    .exe upload ->", e)

    print("\n5. presigned GET for private downloads (short expiry; set a download filename):")
    get_url = s3.generate_presigned_url("get_object", ExpiresIn=60, Params={
        "Bucket": BUCKET, "Key": grant["key"], "ResponseContentDisposition": 'attachment; filename="avatar.png"'})
    print("    GET ->", requests.get(get_url).content[:8])

    print("\nSize limits: a presigned PUT can't cap size. Use generate_presigned_post with a 'content-length-range'")
    print("condition (enforced by S3), or verify with head_object and delete (as above).")
    print("Rules: sign for one key + one verb | 5-15 min expiry | server picks the key | validate type/size/owner")
    print("| bucket CORS must allow your frontend origin for PUT | never hand out long-lived or wildcard URLs.")


if __name__ == "__main__":
    main()
