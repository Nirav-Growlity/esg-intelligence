"""Report files in object storage (ADR 0020): R2 in production, RustFS locally.

Keys follow today's shapes (`reports.md`, "Storage key shapes"): `reports/temp/...` for reports,
`reports/jobs/<id>.json` and `reports/jobs/<id>/...` for jobs. Links are signed for 3600 s and
download as an attachment with the report's file name.
"""

import json
from datetime import UTC, datetime, timedelta
from functools import cache
from typing import Any, Final
from urllib.parse import quote

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from django.conf import settings

LINK_SECONDS: Final = 3600
REPORT_PREFIXES: Final = ("reports/temp/", "reports/jobs/")


@cache
def _client(public: bool = False) -> Any:
    conf = settings.STORAGE
    return boto3.client(
        "s3",
        endpoint_url=(conf["public_endpoint_url"] if public else conf["endpoint_url"]) or None,
        aws_access_key_id=conf["access_key"] or None,
        aws_secret_access_key=conf["secret_key"] or None,
        region_name=conf["region"] or None,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )


def _bucket() -> str:
    bucket: str = settings.STORAGE["bucket"]
    if not bucket:
        raise RuntimeError("STORAGE_BUCKET is not set.")
    return bucket


def _ensure_bucket() -> None:
    """Local development only: RustFS starts empty."""
    try:
        _client().head_bucket(Bucket=_bucket())
    except ClientError:
        _client().create_bucket(Bucket=_bucket())


def put(key: str, body: bytes, content_type: str) -> None:
    try:
        _client().put_object(Bucket=_bucket(), Key=key, Body=body, ContentType=content_type)
    except ClientError as error:
        if not settings.DEBUG or error.response.get("Error", {}).get("Code") != "NoSuchBucket":
            raise
        _ensure_bucket()
        _client().put_object(Bucket=_bucket(), Key=key, Body=body, ContentType=content_type)


def get(key: str) -> bytes | None:
    try:
        response = _client().get_object(Bucket=_bucket(), Key=key)
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") in ("NoSuchKey", "NoSuchBucket", "404"):
            return None
        raise
    body: bytes = response["Body"].read()
    return body


def put_json(key: str, value: dict[str, Any]) -> None:
    put(key, json.dumps(value).encode(), "application/json")


def get_json(key: str) -> dict[str, Any] | None:
    body = get(key)
    if body is None:
        return None
    value = json.loads(body)
    return value if isinstance(value, dict) else None


def signed_url(key: str, file_name: str, seconds: int = LINK_SECONDS) -> tuple[str, datetime]:
    """A link the browser downloads `file_name` from, and when it stops working."""
    disposition = f"attachment; filename*=UTF-8''{quote(file_name)}"
    url: str = _client(public=True).generate_presigned_url(
        "get_object",
        Params={"Bucket": _bucket(), "Key": key, "ResponseContentDisposition": disposition},
        ExpiresIn=seconds,
    )
    return url, datetime.now(UTC) + timedelta(seconds=seconds)


def delete_older_than(age: timedelta, prefixes: tuple[str, ...] = REPORT_PREFIXES) -> int:
    """Removes report objects last modified more than `age` ago, every page of every prefix
    (today's job read only the first 1,000 keys per prefix; reports.md "Cleanup", FIX)."""
    cutoff = datetime.now(UTC) - age
    paginator = _client().get_paginator("list_objects_v2")
    removed = 0
    for prefix in prefixes:
        for page in paginator.paginate(Bucket=_bucket(), Prefix=prefix):
            old = [
                {"Key": item["Key"]}
                for item in page.get("Contents", [])
                if item["LastModified"] < cutoff
            ]
            for start in range(0, len(old), 1000):
                _client().delete_objects(
                    Bucket=_bucket(), Delete={"Objects": old[start : start + 1000], "Quiet": True}
                )
            removed += len(old)
    return removed
