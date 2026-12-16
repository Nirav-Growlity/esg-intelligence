"""ICU messages from the shared folder that the frontend also reads (ADR 0004, C1)."""

import json
from functools import cache
from pathlib import Path
from typing import Any

from django.conf import settings
from icu_messageformat import IcuMessageFormat


@cache
def _catalog(locale: str, namespace: str) -> dict[str, Any]:
    path = Path(settings.MESSAGES_DIR) / locale / f"{namespace}.json"
    return json.loads(path.read_text(encoding="utf-8"))  # type: ignore[no-any-return]


def message(key: str, values: dict[str, Any] | None = None, *, locale: str = "en") -> str:
    """`key` is "<namespace>.<path>", e.g. "mail.invite.subject" in messages/<locale>/mail.json."""
    parts = key.split(".")
    node: Any = _catalog(locale, parts[0])
    # Files the frontend shares hold their keys bare (it nests each file under its namespace);
    # backend-only files such as mail.json repeat the namespace at the top.
    if parts[0] not in node:
        parts = parts[1:]
    for part in parts:
        node = node[part]
    return str(IcuMessageFormat(node, locale=locale).format(values or {}))
