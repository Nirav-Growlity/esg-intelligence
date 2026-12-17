"""The Supporting Document of a GHG entry (files.md, files-and-storage.md): where its object goes,
the form's limits for it, and the name it downloads as."""

import re
from collections.abc import Mapping
from typing import Any, Final
from uuid import UUID

from files.uploads import Limits
from orgs.models import Organization
from sites.models import Site

_LEADING_STAMPS: Final = re.compile(r"^(?:\d+_)+")


def file_field(config: Mapping[str, Any]) -> Mapping[str, Any] | None:
    for f in config.get("fields") or []:
        if isinstance(f, Mapping) and f.get("type") == "file":
            return f
    return None


def limits(config: Mapping[str, Any]) -> Limits:
    field = file_field(config)
    conf = field.get("file") if field is not None else None
    return Limits.of_field(conf if isinstance(conf, Mapping) else None)


def folder(org: Organization, site: Site, year: int, month: int) -> str:
    """`attachments/{org_code}/{site_code}/assessment_{year}_{month}` (r2-storage.ts:188)."""
    return f"attachments/{org.org_code}/{site.site_code}/assessment_{year}_{month}"


def upload_id(value: Any) -> UUID | None:
    """A file field's value names a fresh upload when it is an upload id."""
    if not isinstance(value, str):
        return None
    try:
        return UUID(value)
    except ValueError:
        return None


def download_name(key: str) -> str:
    """The last key segment without every leading `digits_` group (document/download:57, KEEP:
    digits that began the person's own file name go too)."""
    return _LEADING_STAMPS.sub("", key.rsplit("/", 1)[-1])
