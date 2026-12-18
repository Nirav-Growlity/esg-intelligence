"""ICU messages from the shared folder that the frontend also reads (ADR 0004, C1).

A locale's file wins; a key or a whole file missing from it is read from English (today a missing
namespace fell back to the English file and a missing key printed the key: M9 build notes)."""

import json
from functools import cache
from pathlib import Path
from typing import Any

from django.conf import settings
from icu_messageformat import IcuMessageFormat

from core.locale import DEFAULT_LOCALE, SUPPORTED_LOCALES


@cache
def _catalog(root: str, locale: str, namespace: str) -> dict[str, Any] | None:
    path = Path(root) / locale / f"{namespace}.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))  # type: ignore[no-any-return]


def _find(key: str, locale: str) -> Any:
    """The node at `key` in `locale`'s own files, or None. Only the fourteen locales are read,
    so a locale from a request never reaches the file system."""
    if locale not in SUPPORTED_LOCALES:
        return None
    parts = key.split(".")
    node: Any = _catalog(str(settings.MESSAGES_DIR), locale, parts[0])
    if node is None:
        return None
    # Files the frontend shares hold their keys bare (it nests each file under its namespace);
    # backend-only files such as mail.json repeat the namespace at the top.
    if parts[0] not in node:
        parts = parts[1:]
    for part in parts:
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


def has(key: str, locale: str) -> bool:
    """Whether `locale`'s own files hold the text, without English behind them."""
    return isinstance(_find(key, locale), str)


def message(key: str, values: dict[str, Any] | None = None, *, locale: str = DEFAULT_LOCALE) -> str:
    """`key` is "<namespace>.<path>", e.g. "mail.invite.subject" in messages/<locale>/mail.json.
    A key English lacks too is a KeyError."""
    if locale not in SUPPORTED_LOCALES:
        locale = DEFAULT_LOCALE
    text = _find(key, locale)
    if not isinstance(text, str):
        text = _find(key, DEFAULT_LOCALE)
    if not isinstance(text, str):
        raise KeyError(key)
    return str(IcuMessageFormat(text, locale=locale).format(values or {}))
