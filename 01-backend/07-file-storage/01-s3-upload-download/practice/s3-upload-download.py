"""S3 object storage with boto3: buckets, keys, metadata, upload/download, listing, multipart, deletes.

S3 is a flat key-value store for files ("objects"). Key = "uploads/2026/abc.png" (the slashes are just part of
the name, "folders" are a UI illusion). Objects are immutable: you replace, not edit. Cheap, durable, huge.
Never store file BYTES in Postgres; store the S3 key (and metadata) in the DB.

This runs against `moto` (an in-memory fake S3), so no AWS account is needed. Real S3 / MinIO: drop the
`mock_aws` wrapper and (for MinIO) pass endpoint_url="http://localhost:9000" plus its access keys.

Needs: pip install boto3 "moto[s3]"      Run:  python s3-upload-download.py
"""

import io
import os
import uuid

import boto3
from botocore.exceptions import ClientError
from boto3.s3.transfer import TransferConfig
from moto import mock_aws

os.environ.update(AWS_ACCESS_KEY_ID="test", AWS_SECRET_ACCESS_KEY="test", AWS_DEFAULT_REGION="us-east-1")
BUCKET = "my-app-uploads"


def new_key(filename: str) -> str:
    ext = os.path.splitext(filename)[1].lower()
    return f"uploads/{uuid.uuid4().hex}{ext}"           # never trust the user's filename as the key


@mock_aws
def main() -> None:
    s3 = boto3.client("s3")                              # create ONCE and reuse (thread-safe)
    s3.create_bucket(Bucket=BUCKET)                      # buckets are private by default: keep it that way
    s3.put_public_access_block(Bucket=BUCKET, PublicAccessBlockConfiguration={
        "BlockPublicAcls": True, "IgnorePublicAcls": True, "BlockPublicPolicy": True, "RestrictPublicBuckets": True})

    print("1. put_object (small files, one request):")
    key = new_key("Report Q3.PDF")
    s3.put_object(Bucket=BUCKET, Key=key, Body=b"%PDF-1.7 fake", ContentType="application/pdf",
                  Metadata={"uploaded-by": "user-42", "original-name": "Report Q3.PDF"})
    print("   key:", key)

    print("\n2. head_object (metadata only, no download) and get_object:")
    head = s3.head_object(Bucket=BUCKET, Key=key)
    print("   size:", head["ContentLength"], "| type:", head["ContentType"], "| custom:", head["Metadata"])
    body = s3.get_object(Bucket=BUCKET, Key=key)["Body"]        # a streaming body, read lazily
    print("   downloaded:", body.read())

    print("\n3. missing key -> ClientError, check the code:")
    try:
        s3.get_object(Bucket=BUCKET, Key="nope")
    except ClientError as e:
        print("   ", e.response["Error"]["Code"])

    print("\n4. list_objects_v2 returns max 1000 per call: use a paginator and a Prefix:")
    for i in range(5):
        s3.put_object(Bucket=BUCKET, Key=f"exports/2026-11/file{i}.csv", Body=b"a,b\n1,2\n")
    pages = s3.get_paginator("list_objects_v2").paginate(Bucket=BUCKET, Prefix="exports/2026-11/")
    print("   ", [o["Key"].rsplit("/", 1)[1] for p in pages for o in p.get("Contents", [])])

    print("\n5. managed transfer: upload_fileobj switches to MULTIPART automatically above the threshold")
    cfg = TransferConfig(multipart_threshold=5 * 1024 * 1024, multipart_chunksize=5 * 1024 * 1024, max_concurrency=4)
    big = io.BytesIO(os.urandom(12 * 1024 * 1024))
    s3.upload_fileobj(big, BUCKET, "big/video.bin", Config=cfg)
    print("    12 MB stored, size:", s3.head_object(Bucket=BUCKET, Key="big/video.bin")["ContentLength"])
    print("    (parts upload in parallel and retry individually; abort stale ones with a lifecycle rule)")

    print("\n6. copy and delete (a 'move' = copy + delete):")
    s3.copy_object(Bucket=BUCKET, Key="archive/report.pdf", CopySource={"Bucket": BUCKET, "Key": key})
    s3.delete_object(Bucket=BUCKET, Key=key)
    s3.delete_objects(Bucket=BUCKET, Delete={"Objects": [{"Key": f"exports/2026-11/file{i}.csv"} for i in range(5)]})
    left = [o["Key"] for o in s3.list_objects_v2(Bucket=BUCKET).get("Contents", [])]
    print("    remaining:", left)

    print("\nRules: private bucket + block public access | random keys, original name in metadata | store the key in")
    print("your DB | boto3 client once, paginate lists | IAM role not hard-coded keys | enable versioning for")
    print("undo | lifecycle rules (expire temp files, abort incomplete uploads, move to cheaper tiers).")
    print("Async code: use aioboto3 (or run boto3 in a thread) so uploads don't block the event loop.")


if __name__ == "__main__":
    main()
