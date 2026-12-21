"""Stored files keep their keys across the cut-over (ADR 0026 item 8). The app serves them from
today's bucket, so with no `LEGACY_STORAGE_*` this only checks every key the database names is
there. With it set, entry files and logos are copied from that bucket into the app's, byte for
byte, and each copy is read back and compared."""

import hashlib
from collections.abc import Iterator
from dataclasses import dataclass, field

from django.conf import settings
from django.db import transaction

from files.storage import S3Storage, Storage, store
from ghg.models import Entry
from orgs.models import Organization
from tenancy.scope import Scope, scoped


@dataclass
class Copied:
    copied: int = 0
    present: int = 0
    problems: list[str] = field(default_factory=list)


def source() -> Storage | None:
    """Today's bucket, or None when the app already serves from it."""
    conf = settings.LEGACY_STORAGE
    return S3Storage(conf) if conf["bucket"] else None


def keys() -> Iterator[str]:
    # A scope lives in a transaction; the command runs outside one.
    with transaction.atomic(), scoped(Scope(kind="platform", actor_kind="system")):
        files = Entry.objects.exclude(file_key__isnull=True).exclude(file_key="")
        logos = Organization.objects.exclude(company_image__isnull=True).exclude(company_image="")
        found = set(files.values_list("file_key", flat=True))
        found |= set(logos.values_list("company_image", flat=True))
    # A logo stored as a full https:// URL (kept by the importer, as today) is not a bucket key.
    yield from sorted(k for k in found if k and not k.lower().startswith("https://"))


def _sha(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def copy(dry_run: bool = False) -> Copied:
    out = Copied()
    old, new = source(), store()
    for key in keys():
        there = new.get(key)
        if old is None:
            if there is None:
                out.problems.append(f"{key}: missing")
            else:
                out.present += 1
            continue
        info, body = old.head(key), old.get(key)
        if info is None or body is None:
            out.problems.append(f"{key}: not in today's bucket")
            continue
        if there is not None:
            if _sha(there) == _sha(body):
                out.present += 1
            else:
                out.problems.append(f"{key}: already here with other content; left as it is")
            continue
        if dry_run:
            out.copied += 1
            continue
        new.put(key, body, info.content_type)
        back = new.get(key)
        if back is None or len(back) != len(body) or _sha(back) != _sha(body):
            out.problems.append(f"{key}: the copy reads back different")
            continue
        out.copied += 1
    return out
