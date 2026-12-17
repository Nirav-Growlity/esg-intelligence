"""Object storage (ADR 0005 D9): Cloudflare R2 in production, RustFS locally, through the S3 API.

`store()` is the configured adapter; everything else in the app reads and writes objects through
it. Tests swap in `MemoryStorage` with `use(...)`.
"""

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol
from urllib.parse import quote

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from django.conf import settings

_MISSING = ("NoSuchKey", "NoSuchBucket", "404", "NotFound")


@dataclass(frozen=True)
class SignedPut:
    """A one-time upload link and the headers the browser must send with it."""

    url: str
    headers: dict[str, str]


def _put_headers(content_type: str) -> dict[str, str]:
    return {"Content-Type": content_type, "If-None-Match": "*"}


@dataclass(frozen=True)
class ObjectInfo:
    size: int
    content_type: str
    last_modified: datetime


class Storage(Protocol):
    def put(self, key: str, body: bytes, content_type: str) -> None: ...
    def get(self, key: str) -> bytes | None: ...
    def head(self, key: str) -> ObjectInfo | None: ...
    def read_start(self, key: str, length: int) -> bytes | None: ...
    def delete(self, keys: Iterable[str]) -> None: ...
    def signed_get(
        self, key: str, file_name: str, seconds: int, *, inline: bool = False
    ) -> str: ...
    def signed_put(self, key: str, content_type: str, size: int, seconds: int) -> SignedPut: ...
    def keys_older_than(self, prefix: str, cutoff: datetime) -> Iterator[str]: ...


def disposition(file_name: str, *, inline: bool = False) -> str:
    return f"{'inline' if inline else 'attachment'}; filename*=UTF-8''{quote(file_name)}"


class S3Storage:
    def __init__(
        self, conf: Mapping[str, str], *, create_bucket: bool = False, browser_origin: str = ""
    ) -> None:
        self._conf = conf
        self._bucket = conf["bucket"]
        self._client = self._make(conf["endpoint_url"])
        self._public = self._make(conf["public_endpoint_url"] or conf["endpoint_url"])
        # RustFS starts empty; R2 buckets and their CORS rule are made by the operator.
        self._create_bucket = create_bucket
        self._browser_origin = browser_origin
        self._browser_ready = False

    def _make(self, endpoint: str) -> Any:
        conf = self._conf
        return boto3.client(
            "s3",
            endpoint_url=endpoint or None,
            aws_access_key_id=conf["access_key"] or None,
            aws_secret_access_key=conf["secret_key"] or None,
            region_name=conf["region"] or None,
            # A claim reads storage while it holds entry row locks; a stalled bucket fails fast.
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
                connect_timeout=5,
                read_timeout=10,
                retries={"max_attempts": 2},
            ),
        )

    def _ensure_bucket(self) -> None:
        try:
            self._client.head_bucket(Bucket=self._bucket)
        except ClientError:
            self._client.create_bucket(Bucket=self._bucket)

    def _ready_for_browser(self) -> None:
        """The browser PUTs from the app's origin, which RustFS refuses without a CORS rule."""
        if self._browser_ready or not self._create_bucket:
            return
        self._ensure_bucket()
        if self._browser_origin:
            rule = {
                "AllowedOrigins": [self._browser_origin],
                "AllowedMethods": ["PUT"],
                "AllowedHeaders": ["content-type", "if-none-match"],
                "MaxAgeSeconds": 3000,
            }
            self._client.put_bucket_cors(
                Bucket=self._bucket, CORSConfiguration={"CORSRules": [rule]}
            )
        self._browser_ready = True

    def put(self, key: str, body: bytes, content_type: str) -> None:
        try:
            self._client.put_object(
                Bucket=self._bucket, Key=key, Body=body, ContentType=content_type
            )
        except ClientError as error:
            if not self._create_bucket or _code(error) != "NoSuchBucket":
                raise
            self._ensure_bucket()
            self._client.put_object(
                Bucket=self._bucket, Key=key, Body=body, ContentType=content_type
            )

    def get(self, key: str) -> bytes | None:
        try:
            response = self._client.get_object(Bucket=self._bucket, Key=key)
        except ClientError as error:
            if _code(error) in _MISSING:
                return None
            raise
        body: bytes = response["Body"].read()
        return body

    def head(self, key: str) -> ObjectInfo | None:
        try:
            response = self._client.head_object(Bucket=self._bucket, Key=key)
        except ClientError as error:
            if _code(error) in _MISSING:
                return None
            raise
        return ObjectInfo(
            size=int(response["ContentLength"]),
            content_type=str(response.get("ContentType") or ""),
            last_modified=response["LastModified"],
        )

    def read_start(self, key: str, length: int) -> bytes | None:
        try:
            response = self._client.get_object(
                Bucket=self._bucket, Key=key, Range=f"bytes=0-{length - 1}"
            )
        except ClientError as error:
            if _code(error) in _MISSING:
                return None
            raise
        body: bytes = response["Body"].read()
        return body

    def delete(self, keys: Iterable[str]) -> None:
        batch = [{"Key": key} for key in keys]
        for start in range(0, len(batch), 1000):
            try:
                self._client.delete_objects(
                    Bucket=self._bucket,
                    Delete={"Objects": batch[start : start + 1000], "Quiet": True},
                )
            except ClientError as error:
                if _code(error) != "NoSuchBucket":
                    raise

    def signed_get(self, key: str, file_name: str, seconds: int, *, inline: bool = False) -> str:
        url: str = self._public.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": self._bucket,
                "Key": key,
                "ResponseContentDisposition": disposition(file_name, inline=inline),
            },
            ExpiresIn=seconds,
        )
        return url

    def signed_put(self, key: str, content_type: str, size: int, seconds: int) -> SignedPut:
        """Signs the length and `If-None-Match: *`: storage takes exactly `size` bytes, once, so
        the object a claim checked can't be replaced through the same link."""
        self._ready_for_browser()
        url: str = self._public.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": self._bucket,
                "Key": key,
                "ContentType": content_type,
                "ContentLength": size,
                "IfNoneMatch": "*",
            },
            ExpiresIn=seconds,
        )
        return SignedPut(url, _put_headers(content_type))

    def keys_older_than(self, prefix: str, cutoff: datetime) -> Iterator[str]:
        paginator = self._client.get_paginator("list_objects_v2")
        try:
            for page in paginator.paginate(Bucket=self._bucket, Prefix=prefix):
                for item in page.get("Contents", []):
                    if item["LastModified"] < cutoff:
                        yield item["Key"]
        except ClientError as error:
            if _code(error) != "NoSuchBucket":
                raise


def _code(error: ClientError) -> str:
    return str(error.response.get("Error", {}).get("Code", ""))


class MemoryStorage:
    """The in-memory adapter for tests. Signed links are fake URLs naming the key."""

    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, str, datetime]] = {}

    def put(self, key: str, body: bytes, content_type: str) -> None:
        self.objects[key] = (body, content_type, datetime.now(UTC))

    def get(self, key: str) -> bytes | None:
        found = self.objects.get(key)
        return None if found is None else found[0]

    def head(self, key: str) -> ObjectInfo | None:
        found = self.objects.get(key)
        if found is None:
            return None
        return ObjectInfo(size=len(found[0]), content_type=found[1], last_modified=found[2])

    def read_start(self, key: str, length: int) -> bytes | None:
        body = self.get(key)
        return None if body is None else body[:length]

    def delete(self, keys: Iterable[str]) -> None:
        for key in keys:
            self.objects.pop(key, None)

    def signed_get(self, key: str, file_name: str, seconds: int, *, inline: bool = False) -> str:
        return f"https://memory.invalid/get/{quote(key)}?name={quote(file_name)}&inline={inline}&s={seconds}"

    def signed_put(self, key: str, content_type: str, size: int, seconds: int) -> SignedPut:
        url = f"https://memory.invalid/put/{quote(key)}?type={quote(content_type)}&n={size}&s={seconds}"
        return SignedPut(url, _put_headers(content_type))

    def keys_older_than(self, prefix: str, cutoff: datetime) -> Iterator[str]:
        for key, (_, _, modified) in list(self.objects.items()):
            if key.startswith(prefix) and modified < cutoff:
                yield key


_store: Storage | None = None


def store() -> Storage:
    global _store
    if _store is None:
        conf = settings.STORAGE
        if not conf["bucket"]:
            raise RuntimeError("STORAGE_BUCKET is not set.")
        _store = S3Storage(conf, create_bucket=settings.DEBUG, browser_origin=settings.APP_URL)
    return _store


def use(storage: Storage | None) -> None:
    """Replaces the configured adapter (tests); `None` goes back to the configured one."""
    global _store
    _store = storage
