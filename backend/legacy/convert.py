"""Old column values to new ones. Pure functions; a value that can't be carried over unchanged
raises `Refused` with the reason, and the importer lists it for the owner."""

import json
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Final
from zoneinfo import ZoneInfo

from geo.catalog import catalog
from ghg.entry_rules import month_number


class Refused(ValueError):
    pass


_DATETIME = re.compile(r"(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2}):(\d{2})(?:\.(\d{1,6}))?")
_DATE = re.compile(r"(\d{4})-(\d{2})-(\d{2})")


def when(value: Any, zone: ZoneInfo) -> datetime | None:
    """MySQL's DATETIME text in the export's zone; the zero date reads as none, as mysql2 does."""
    if value is None or value == "" or str(value).startswith("0000-00-00"):
        return None
    match = _DATETIME.fullmatch(str(value))
    if not match:
        raise Refused(f"date and time {value!r}")
    *parts, fraction = match.groups()
    micro = int((fraction or "0").ljust(6, "0"))
    year, month_, day_, hour, minute, second = map(int, parts)
    return datetime(year, month_, day_, hour, minute, second, micro, tzinfo=zone)


def day(value: Any) -> date | None:
    if value is None or value == "" or str(value).startswith("0000-00-00"):
        return None
    match = _DATE.match(str(value))
    if not match:
        raise Refused(f"date {value!r}")
    return date(*map(int, match.groups()))


def flag(value: Any) -> bool:
    if value in (0, 1, True, False, "0", "1"):
        return bool(int(value))
    raise Refused(f"flag {value!r}")


def number(value: Any) -> Decimal | None:
    """A DECIMAL column (mysql2 gives text) or a JSON number."""
    if value is None:
        return None
    try:
        return Decimal(str(value))
    except InvalidOperation as bad:
        raise Refused(f"number {value!r}") from bad


def legacy_id(value: Any) -> int | None:
    """A reference to another row: today's text and int columns both hold ids; 0, empty and
    negative ids name no row."""
    if value is None or isinstance(value, bool):
        return None
    text = str(value).strip()
    if not text or text == "0":
        return None
    if not text.isdigit():
        raise Refused(f"id {value!r}")
    return int(text)


def json_value(value: Any) -> Any:
    """Today's dual read: a JSON column may come back as text, which every reader parses once
    (`typeof v === "string" ? JSON.parse(v) : v`). Text that isn't JSON stays text."""
    if isinstance(value, str):
        try:
            return json.loads(value, parse_float=Decimal)
        except ValueError:
            return value
    return value


def no_month(value: Any) -> bool:
    """A GHG row whose month is no month (13, 0, 1.5): today's totals never count it, and the
    owner decided (2026-12-18, ADR 0025) it stays behind, listed."""
    return month_number(value) is None


def month(value: Any) -> int:
    found = month_number(value)
    if found is None:
        raise Refused(f"entry month {value!r}")
    return found


def year(value: Any) -> int:
    text = str(value).strip()
    if not text.isdigit() or not 1900 <= int(text) <= 2100:
        raise Refused(f"entry year {value!r}")
    return int(text)


# `entries.emission` is text. These hold no number; the row is imported with no emission and
# reconcile lists it.
NO_NUMBER: Final = ("", "null", "undefined", "NaN")


def emission(value: Any) -> Decimal | None:
    if value is None:
        return None
    text = str(value).strip()
    if text in NO_NUMBER:
        return None
    try:
        found = Decimal(text)
    except InvalidOperation as bad:
        raise Refused(f"emission {value!r}") from bad
    if not found.is_finite():
        raise Refused(f"emission {value!r}")
    return found


def text(value: Any, limit: int, what: str) -> str:
    out = "" if value is None else str(value)
    if len(out) > limit:
        raise Refused(f"{what} is {len(out)} characters, the limit is {limit}")
    return out


CLIENT_ROLES: Final = {
    "org_admin": "org_admin",
    "owner": "owner",
    "manager": "manager",
    "user": "user",
    # Today's role checks are case-sensitive, so these spellings pass no owner or manager check
    # and reach what `user` reaches (featureAccess.test.ts:449, permissions.md).
    "Manager": "user",
    "Owner": "user",
}
RESPELLED: Final = ("Manager", "Owner")
# Staff are created with role `admin` and no org (permissions.md, users table).
STAFF_ROLE: Final = "admin"


def client_role(value: Any) -> str:
    role = str(value or "").strip()
    if role == STAFF_ROLE:
        return ""
    if role not in CLIENT_ROLES:
        raise Refused(f"role {value!r}")
    return CLIENT_ROLES[role]


def _fold(name: str) -> str:
    return " ".join(name.casefold().replace(".", " ").split())


def country_code(value: Any, overrides: dict[str, str]) -> str:
    """ADR 0012: the English name stored today, as its ISO code. A code is kept."""
    name = str(value or "").strip()
    if name in overrides:
        return overrides[name]
    countries = catalog().countries
    if name.upper() in countries:
        return name.upper()
    wanted = _fold(name)
    for country in countries.values():
        if wanted in (_fold(country.name), *(_fold(t) for t in country.translations.values())):
            return country.code
    raise Refused(f"country {name!r}")


def state_code(value: Any, country: str, overrides: dict[str, dict[str, str]]) -> str:
    name = str(value or "").strip()
    if not name:
        return ""
    if name in overrides.get(country, {}):
        return overrides[country][name]
    states = catalog().states.get(country, {})
    if name.upper() in states:
        return name.upper()
    wanted = _fold(name)
    for state in states.values():
        if _fold(state.name) == wanted:
            return state.code
    raise Refused(f"state {name!r} of {country}")
