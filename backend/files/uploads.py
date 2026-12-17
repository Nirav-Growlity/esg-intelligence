"""Presigned uploads (ADR 0003 B6): `start` signs a link to the object's final key and records it,
the write that uses the file `claim`s it, `discard_stale` removes what nobody claimed.

Today's routes took any file and checked nothing on the server (files.md, "Upload limits exist
only in the browser": FIX). Here the name, the declared size, and at the claim the stored object's
size, type and first bytes are checked against the form's own limits.
"""

import re
import time
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import PurePosixPath
from typing import Any, Final
from uuid import UUID

from django.utils import timezone

from files.models import Upload
from files.storage import SignedPut, store

LINK_SECONDS: Final = 300
CLAIM_WITHIN: Final = timedelta(hours=24)
MAX_NAME: Final = 255
# Today's form default when a file field omits it (FileField.tsx:57).
DEFAULT_MAX_SIZE: Final = 5_242_880

# Content type by extension (today's r2-storage.ts table, the GHG accept list's part of it). A type
# without a signature below is never accepted, so none is listed here.
CONTENT_TYPES: Final = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".xls": "application/vnd.ms-excel",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
# What each kind of file starts with. Office 2007 files are zip archives, older ones OLE2.
_ZIP: Final = (b"PK\x03\x04",)
_OLE: Final = (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",)
SIGNATURES: Final[dict[str, tuple[bytes, ...]]] = {
    ".pdf": (b"%PDF-",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".xlsx": _ZIP,
    ".docx": _ZIP,
    ".xls": _OLE,
    ".doc": _OLE,
}
_HEAD_BYTES: Final = 8
_UNSAFE: Final = re.compile(r"[/\\\x00-\x1f\x7f]")


class UploadRefused(Exception):
    """A file the rules refuse; the message is what the person sees."""


@dataclass(frozen=True)
class Limits:
    """A form's file field: `.pdf,.png,...` and a byte limit with its message."""

    accept: tuple[str, ...]
    max_size: int
    max_size_message: str

    @classmethod
    def of_field(cls, file_conf: Mapping[str, Any] | None) -> Limits:
        conf = file_conf or {}
        accept = tuple(
            part.strip().lower()
            for part in str(conf.get("accept") or "").split(",")
            if part.strip().startswith(".")
        )
        max_size = conf.get("maxSize")
        size = int(max_size) if isinstance(max_size, int | float) and max_size > 0 else None
        size = size or DEFAULT_MAX_SIZE
        message = conf.get("maxSizeMessage")
        return cls(
            accept=accept or tuple(SIGNATURES),
            max_size=size,
            max_size_message=message
            if isinstance(message, str) and message
            else f"File size must not exceed {size // 1_048_576}MB",
        )


@dataclass(frozen=True)
class Started:
    upload: Upload
    link: SignedPut


def _extension(name: str) -> str:
    return PurePosixPath(name).suffix.lower()


def check_name_and_size(file_name: str, size: int, limits: Limits) -> str:
    """The content type the browser must upload with, or the refusal."""
    if len(file_name) > MAX_NAME:
        raise UploadRefused("File name is too long")
    extension = _extension(file_name)
    if extension not in limits.accept or extension not in CONTENT_TYPES:
        raise UploadRefused("File type not allowed")
    if size <= 0:
        raise UploadRefused("File is empty")
    if size > limits.max_size:
        raise UploadRefused(limits.max_size_message)
    return CONTENT_TYPES[extension]


def safe_name(file_name: str) -> str:
    """The browser's name, kept as today except what would leave the key's last segment."""
    return _UNSAFE.sub("_", file_name)


def start(
    *, org_id: UUID, user_id: UUID, folder: str, file_name: str, size: int, limits: Limits
) -> Started:
    """Records the upload and signs a one-time link to `<folder>/<ms timestamp>_<name>`. Signing
    is local in production; locally the first link also sets up the bucket (`S3Storage`)."""
    content_type = check_name_and_size(file_name, size, limits)
    stamp = time.time_ns() // 1_000_000
    # Two uploads of one name in one folder within a millisecond would share today's key.
    while Upload.objects.filter(key=f"{folder}/{stamp}_{safe_name(file_name)}").exists():
        stamp += 1
    key = f"{folder}/{stamp}_{safe_name(file_name)}"
    upload = Upload.objects.create(
        org_id=org_id,
        user_id=user_id,
        key=key,
        file_name=file_name,
        size=size,
        content_type=content_type,
    )
    return Started(upload, store().signed_put(key, content_type, size, LINK_SECONDS))


def claim(upload_id: UUID, *, user_id: UUID, folder: str, limits: Limits) -> str:
    """The key of a checked upload, now claimed. Reads the stored object's head and first bytes
    (reads only; nothing in storage changes), so a dry run may call it too."""
    upload = (
        Upload.objects.select_for_update()
        .filter(pk=upload_id, user_id=user_id, claimed_at__isnull=True)
        .first()
    )
    if upload is None or upload.created_at < timezone.now() - CLAIM_WITHIN:
        raise UploadRefused("Upload not found")
    if not upload.key.startswith(f"{folder}/"):
        raise UploadRefused("The upload belongs to another site or month")
    check_name_and_size(upload.file_name, upload.size, limits)
    info = store().head(upload.key)
    if info is None:
        raise UploadRefused("Upload not found")
    if info.size != upload.size or info.size > limits.max_size:
        raise UploadRefused("The uploaded file does not match its details")
    if info.content_type.split(";")[0].strip().lower() != upload.content_type:
        raise UploadRefused("The uploaded file does not match its details")
    start_bytes = store().read_start(upload.key, _HEAD_BYTES) or b""
    if not start_bytes.startswith(SIGNATURES.get(_extension(upload.file_name), (b"",))):
        raise UploadRefused("The file's content does not match its type")
    upload.claimed_at = timezone.now()
    upload.save(update_fields=["claimed_at"])
    return upload.key


def stale(now: datetime | None = None) -> list[Upload]:
    """Uploads nobody claimed within a day (read in the caller's scope)."""
    cutoff = (now or timezone.now()) - CLAIM_WITHIN
    return list(Upload.objects.filter(claimed_at__isnull=True, created_at__lt=cutoff))
