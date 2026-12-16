"""Rules the entry writes and reads share: today's period checks, the feature gate, site access,
the review lock, the approval status a save gets, and the JSON shape of a stored payload.

Payload values stay raw as JSON holds them (Decimal for a JSON number, `jsnum.UNDEFINED` for a
key JavaScript would see as missing); the checks follow JavaScript's coercions where today's
code relies on them.
"""

import math
from collections.abc import Mapping
from datetime import date
from decimal import Decimal
from typing import Any, Final
from uuid import UUID

from django.db.models import Q
from django.utils import timezone

from accounts.models import ClientRole, User
from ghg.calc import jsnum
from ghg.calc.jsnum import UNDEFINED
from ghg.models import ApprovalStatus, Entry
from orgs.features import effective_state, org_states
from orgs.models import Organization
from sites.access import reachable_sites
from sites.models import Site, SiteStatus

FULL_MONTH_NAMES: Final = (
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
)
SHORT_MONTHS: Final = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)
# Today's review lock messages (entryReviewLock.ts:21, :36).
IN_REVIEW: Final = (
    "Entries waiting for approval cannot be edited or deleted until an org admin approves or "
    "rejects them."
)
LINKED_IN_REVIEW: Final = (
    "The linked Q4/Q17 entry is waiting for approval. This entry can be edited or deleted after "
    "an org admin decides on it."
)


# JSON payloads


def exact(value: Any) -> Any:
    """A request body as the store keeps it: a float (Ninja parsed a JSON number) becomes the
    Decimal of the text JSON.stringify would have written, so its digits survive; ints stay."""
    if isinstance(value, float):
        return Decimal(jsnum.to_string(value)) if math.isfinite(value) else None
    if isinstance(value, dict):
        return {str(k): exact(v) for k, v in value.items()}
    if isinstance(value, list):
        return [exact(v) for v in value]
    return value


def stored(value: Any) -> Any:
    """Drops keys JavaScript holds as undefined, which JSON.stringify leaves out."""
    if isinstance(value, dict):
        return {k: stored(v) for k, v in value.items() if v is not UNDEFINED}
    if isinstance(value, list):
        return [None if v is UNDEFINED else stored(v) for v in value]
    return value


def wire(value: Any) -> Any:
    """A stored payload as the browser gets it: JSON numbers, as JSON.parse of today's stored
    text gives them. The float carries the same shortest digits the store holds."""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, dict):
        return {k: wire(v) for k, v in value.items()}
    if isinstance(value, list):
        return [wire(v) for v in value]
    return value


def get(payload: Mapping[str, Any], key: str) -> Any:
    return payload.get(key, UNDEFINED)


def same_value(a: Any, b: Any) -> bool:
    """update/route.ts:464 `sameValue`: objects deep-equal, anything else by String(x ?? "")."""
    if isinstance(a, (dict, list)) or isinstance(b, (dict, list)):
        return bool(a == b)
    return _text(a) == _text(b)


def _text(value: Any) -> str:
    if value is None or value is UNDEFINED:
        return ""
    return jsnum.js_string(value)


# Periods (is-future-date.ts)


def month_number(value: Any) -> int | None:
    """parseMonthIndex + 1: an integer 1 to 12, a numeric string, or a full English month name
    in any case; None for anything else (a short name such as `Mar` included)."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, Decimal)):
        return _month_of(jsnum.number(value))
    if isinstance(value, str):
        trimmed = jsnum.trim(value)
        if not trimmed:
            return None
        numeric = jsnum.number(trimmed)
        if not math.isnan(numeric):
            return _month_of(numeric)
        lowered = trimmed.lower()
        return FULL_MONTH_NAMES.index(lowered) + 1 if lowered in FULL_MONTH_NAMES else None
    return None


def _month_of(numeric: float) -> int | None:
    if not math.isfinite(numeric) or numeric != int(numeric):
        return None
    month = int(numeric)
    return month if 1 <= month <= 12 else None


def year_number(value: Any) -> int | None:
    """Number(year) when it is an integer, for a string or a number; None otherwise."""
    if isinstance(value, bool) or not isinstance(value, (int, Decimal, str)):
        return None
    numeric = jsnum.number(value)
    if not math.isfinite(numeric) or numeric != int(numeric):
        return None
    return int(numeric)


def valid_period(month: Any, year: Any) -> bool:
    """isValidDate: a month as above and an integer year from 2015."""
    number = year_number(year)
    return number is not None and number >= 2015 and month_number(month) is not None


def future_period(month: Any, year: Any) -> bool:
    """isFutureDate on Django's clock (settings.TIME_ZONE): a later year, or a later month of
    this year. Called after valid_period, as today."""
    number = year_number(year)
    if number is None:
        return False
    today = timezone.localdate()
    if number > today.year:
        return True
    if number == today.year:
        month = month_number(month)
        return month is not None and month > today.month
    return False


def period_start(month: int, year: int) -> date:
    return date(year, month, 1)


def period_label(month: int, year: int) -> str:
    return f"{SHORT_MONTHS[month - 1]} {year}"


# Who and where


def feature_on(org: Organization | None, key: str | None) -> bool:
    """isFeatureEnabled: the org's effective state, whatever the caller's role."""
    if org is None or key is None:
        return False
    return effective_state(org_states(org), key) == "enabled"


def approval_status(user: User, org: Organization) -> str:
    """Insert, update, skip and bulk alike: in review when someone other than the org admin
    saves with maker-checker on; otherwise approved, since nobody would review it."""
    if user.role != ClientRole.ORG_ADMIN and org.maker_checker_enabled:
        return ApprovalStatus.REVIEW
    return ApprovalStatus.APPROVED


def as_uuid(value: Any) -> UUID | None:
    if isinstance(value, UUID):
        return value
    if not isinstance(value, str):
        return None
    try:
        return UUID(value)
    except ValueError:
        return None


def live_site(org: Organization, site_id: Any) -> Site | None:
    """The site in the caller's org, neither deleted nor locked (today's `is_deleted = 0`)."""
    pk = as_uuid(site_id)
    if pk is None:
        return None
    return Site.objects.filter(pk=pk, org_id=org.pk, status=SiteStatus.LIVE).first()


def reaches(user: User, site_id: UUID) -> bool:
    return reachable_sites(user).filter(pk=site_id).exists()


def review_lock(org: Organization, ids: list[UUID], *, linked: bool = True) -> str | None:
    """entryReviewLockMessage: with maker-checker on, an entry in review, or a live Q4/Q17
    partner of one of them in review, blocks the change. Off, nothing is locked, since nobody
    could decide the entry. GHG Protocol rows have no partners, so their lock is the plain one
    (`linked=False`), as today's check of `ghg_protocol_entries` is."""
    if not org.maker_checker_enabled:
        return None
    entries = Entry.objects.filter(org_id=org.pk)
    if entries.filter(pk__in=ids, approval_status=ApprovalStatus.REVIEW).exists():
        return IN_REVIEW
    if not linked:
        return None
    parents = entries.filter(pk__in=ids).values("parent_id")
    partners = (
        Entry.objects.live()
        .filter(org_id=org.pk, approval_status=ApprovalStatus.REVIEW)
        .filter(Q(parent_id__in=ids) | Q(pk__in=parents))
    )
    return LINKED_IN_REVIEW if partners.exists() else None
