"""Report files in object storage (ADR 0020), through `files.storage`.

Keys follow today's shapes (`reports.md`, "Storage key shapes"): `reports/temp/...` for reports,
`reports/jobs/<id>.json` and `reports/jobs/<id>/...` for jobs. Links are signed for 3600 s and
download as an attachment with the report's file name.
"""

import json
from datetime import UTC, datetime, timedelta
from typing import Any, Final

from files.storage import store

LINK_SECONDS: Final = 3600
REPORT_PREFIXES: Final = ("reports/temp/", "reports/jobs/")


def put(key: str, body: bytes, content_type: str) -> None:
    store().put(key, body, content_type)


def get(key: str) -> bytes | None:
    return store().get(key)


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
    url = store().signed_get(key, file_name, seconds)
    return url, datetime.now(UTC) + timedelta(seconds=seconds)


def delete_older_than(age: timedelta, prefixes: tuple[str, ...] = REPORT_PREFIXES) -> int:
    """Removes report objects last modified more than `age` ago, every page of every prefix
    (today's job read only the first 1,000 keys per prefix; reports.md "Cleanup", FIX)."""
    cutoff = datetime.now(UTC) - age
    removed = 0
    for prefix in prefixes:
        old = list(store().keys_older_than(prefix, cutoff))
        store().delete(old)
        removed += len(old)
    return removed
