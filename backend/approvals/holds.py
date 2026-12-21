"""Holding staff changes for Super Admin approval (approvals.md, "Admin change requests";
ChangeRequests.ts holdForApproval, changeTypes.ts).

Admin and Admin User change organizations, sites and users through the same operations as
Super Admin. Each operation calls `hold` at the point where today's route calls
holdForApproval, so the checks before that point still refuse a held change, and the checks
after it run when a Super Admin approves (approvals.operations.changes). Org users and login
as never hold: they have no staff context.
"""

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Final
from uuid import UUID

import structlog
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from accounts.models import ClientRole, User
from approvals.models import WAITING, ChangeRequest, ChangeStatus
from audit.writer import record
from core.schema import Schema
from files.storage import store
from ghg.calc import jsnum
from notifications import producers
from operations.core import Context, FileIn, Held, OperationError
from orgs import features
from orgs.models import Organization
from sites.models import Site, SiteStatus
from tenancy.scope import current, scoped

log = structlog.get_logger(__name__)


@dataclass(frozen=True)
class ChangeType:
    label: str
    # organizations, sites or users; "" for a create, which has no record yet.
    target_type: str
    # The one operation an approve runs, fixed per type, so a stored request can never make
    # approval run anything else (changeTypes.ts:9).
    operation: str


# Today's keys. "organization.insert" is not here: an organization create is never held
# (organizations.md, "Create").
CHANGE_TYPES: Final[dict[str, ChangeType]] = {
    "organization.update": ChangeType("Update organization", "organizations", "orgs.update"),
    "organization.delete": ChangeType("Delete organization", "organizations", "orgs.delete"),
    "site.insert": ChangeType("Add site", "", "sites.create"),
    "site.update": ChangeType("Update site", "sites", "sites.update"),
    "site.delete": ChangeType("Delete site", "sites", "sites.delete"),
    "site.lock": ChangeType("Lock site", "sites", "sites.lock"),
    "site.unlock": ChangeType("Unlock site", "sites", "sites.unlock"),
    "user.insert": ChangeType("Add user", "", "users.create"),
    "user.update": ChangeType("Update user", "users", "users.update"),
    "user.delete": ChangeType("Delete user", "users", "users.delete"),
}
# These change a record's state, not its form fields, so there is nothing to diff.
STATE_CHANGES: Final = frozenset(
    {"organization.delete", "site.delete", "user.delete", "site.lock", "site.unlock"}
)

_ORG_COLUMNS: Final = (
    "org_code",
    "company_name",
    "address",
    "country",
    "state",
    "city",
    "zip_code",
    "website",
    "expiry_date",
    "about",
    "measurement_year",
    "sector",
    "sub_sector",
    "industry",
    "employee",
    "subscription",
    "site_limit",
    "user_limit",
    "scope_3_selection",
    "maker_checker_enabled",
)
_ADMIN_FIELDS: Final = ("admin_name", "admin_email", "admin_mobile", "admin_designation")
_SITE_COLUMNS: Final = {
    "site_code": "site_code",
    "site_name": "name",
    "address": "address",
    "landmark": "landmark",
    "country": "country",
    "state": "state",
    "city": "city",
    "zip_code": "zip_code",
    "type": "type",
    "about": "about",
    "facility_area_sqm": "facility_area_sqm",
}
_USER_COLUMNS: Final = ("name", "email", "mobile", "role", "designation", "is_active")
# The form fields compared per record, named as the operations' inputs name them.
FIELDS: Final[dict[str, tuple[str, ...]]] = {
    "organizations": (*_ORG_COLUMNS, *_ADMIN_FIELDS, "feature_access"),
    "sites": tuple(_SITE_COLUMNS),
    "users": _USER_COLUMNS,
}
# What the detail shows as "after" for a create.
CREATE_FIELDS: Final[dict[str, tuple[str, ...]]] = {
    "site.insert": FIELDS["sites"],
    "user.insert": ("name", "email", "mobile", "role", "designation"),
}

NOT_FOUND = OperationError(404, "not_found", "Record not found")
NOTHING_CHANGED = OperationError(400, "nothing_changed", "Nothing was changed.")
ALREADY_WAITING = OperationError(
    409, "change_waiting", "This record already has a change waiting for Super Admin approval."
)

Values = dict[str, Any]


def _json_value(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, UUID):
        return str(value)
    return value


def current_values(target_type: str, target_id: UUID) -> tuple[UUID | None, Values] | None:
    """The record as the forms send it (changeTypes.ts loadCurrentValues), with its org.
    Run in platform scope."""
    if target_type == "organizations":
        org = Organization.objects.filter(pk=target_id, is_deleted=False).first()
        if org is None:
            return None
        admin = User.objects.filter(
            org_id=org.pk, role=ClientRole.ORG_ADMIN, is_deleted=False
        ).first()
        values = {field: _json_value(getattr(org, field)) for field in _ORG_COLUMNS}
        values.update(
            admin_name=admin.name if admin else None,
            admin_email=admin.email if admin else None,
            admin_mobile=admin.mobile if admin else None,
            admin_designation=admin.designation if admin else None,
            # What the form posts; rows left from removed catalog keys would fail on approve.
            feature_access=features.editable_states(
                org, org.subscription, org.scope_3_selection or "both"
            ),
        )
        return org.pk, values
    if target_type == "sites":
        # Locked too: an unlock targets a locked site.
        site = (
            Site.objects.filter(pk=target_id)
            .filter(status__in=(SiteStatus.LIVE, SiteStatus.LOCKED))
            .first()
        )
        if site is None:
            return None
        return site.org_id, {
            field: _json_value(getattr(site, column)) for field, column in _SITE_COLUMNS.items()
        }
    user = User.objects.filter(pk=target_id, is_deleted=False).first()
    if user is None:
        return None
    return user.org_id, {field: _json_value(getattr(user, field)) for field in _USER_COLUMNS}


# Comparing form values with stored ones (ChangeRequests.ts comparable): the forms send text
# ("5", "true", "2027-03-31") where the record holds numbers, booleans and dates.

_ISO_DATETIME = re.compile(r"^\d{4}-\d{2}-\d{2}T")


def _stable(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _local_date(value: datetime) -> str:
    if timezone.is_aware(value):
        value = timezone.localtime(value)
    return value.date().isoformat()


def comparable(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return _local_date(value)
    if isinstance(value, date):
        return value.isoformat()
    if value is True or value == "true":
        return "1"
    if value is False or value == "false":
        return "0"
    if isinstance(value, dict | list):
        return _stable(value)
    text = jsnum.js_string(value)
    if text[:1] in ("[", "{"):
        try:
            return _stable(json.loads(text))
        except ValueError:
            return text
    if _ISO_DATETIME.match(text):
        parsed = parse_datetime(text)
        if parsed is not None:
            return _local_date(parsed)
    number = jsnum.number(text)
    if text.strip() != "" and not jsnum.is_nan(number):
        return jsnum.to_string(number)
    return text


def _matrix(value: Any) -> Values:
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return {}
    return value if isinstance(value, dict) else {}


def diff(before: Values, proposed: Values, fields: tuple[str, ...]) -> tuple[Values, Values]:
    """Only the fields that differ; feature access per feature, so one toggle stores one key."""
    changes: Values = {}
    old: Values = {}
    for field in fields:
        if field not in proposed:
            continue
        if field == "feature_access":
            following, previous = _matrix(proposed[field]), _matrix(before.get(field))
            keys = [k for k in following if comparable(following[k]) != comparable(previous.get(k))]
            if keys:
                changes[field] = {k: following[k] for k in keys}
                old[field] = {k: previous[k] for k in keys if k in previous}
        elif comparable(proposed[field]) != comparable(before.get(field)):
            changes[field] = proposed[field]
            old[field] = before.get(field)
    return changes, old


def changed_since(before: Values, now: Values) -> bool:
    for field, value in before.items():
        if field != "feature_access":
            if comparable(value) != comparable(now.get(field)):
                return True
            continue
        current_matrix = _matrix(now.get(field))
        if any(
            comparable(v) != comparable(current_matrix.get(k)) for k, v in _matrix(value).items()
        ):
            return True
    return False


def full_form(now: Values, changes: Values) -> Values:
    """The operations expect the whole form, so approved changes go over the record as it is."""
    form = {field: value for field, value in now.items() if value is not None}
    if changes.get("feature_access") is not None:
        matrix = {**_matrix(now.get("feature_access")), **_matrix(changes["feature_access"])}
        return {**form, **changes, "feature_access": matrix}
    return {**form, **changes}


def _record_name(payload: Mapping[str, Any], before: Mapping[str, Any] | None) -> str:
    # JavaScript `??`: an empty name still counts.
    candidates = [payload.get("company_name"), payload.get("site_name"), payload.get("name")]
    if before is not None:
        candidates += [
            before.get("company_name"),
            before.get("site_name"),
            before.get("name"),
            before.get("email"),
        ]
    value = next((c for c in candidates if c is not None), None)
    return str(value) if value else ""


def must_hold(ctx: Context) -> bool:
    """Admin and Admin User changes wait for approval; Super Admin's apply directly."""
    staff = ctx.signed_in().staff
    return staff is not None and not staff.is_super_admin


def hold(
    ctx: Context,
    change_type: str,
    data: Schema,
    *,
    target_id: UUID | None = None,
    org_id: UUID | None = None,
    file: FileIn | None = None,
    removes_file: bool = False,
    file_key: str | None = None,
) -> None:
    """Returns when the change applies directly. Otherwise stores it as a change request and
    raises Held (202), or refuses it: 404 "Record not found", 400 "Nothing was changed.",
    409 when the record already has an open request.

    A held logo (`file`) is kept as uploaded at `file_key` once the request commits; removing
    one (`removes_file`) is stored as `remove_company_image` (ChangeRequests.ts:140-154)."""
    if not must_hold(ctx):
        return
    kind = CHANGE_TYPES[change_type]
    files = {name for name in type(data).model_fields if isinstance(getattr(data, name), FileIn)}
    sent = data.model_dump(mode="json", exclude=files)
    # Fields the caller left out are not part of the change (today's `field in payload`).
    proposed = {field: value for field, value in sent.items() if field in data.model_fields_set}
    payload: Values = sent
    before: Values | None = None
    summary = f"{kind.label} {_record_name(sent, None)}".strip()
    with scoped(current().platform()):
        if kind.target_type:
            if target_id is None:
                raise NOT_FOUND
            found = current_values(kind.target_type, target_id)
            if found is None:
                raise NOT_FOUND
            org_id, before = found
            summary = f"{kind.label} {_record_name(sent, before)}".strip()
            if change_type not in STATE_CHANGES:
                changes, old = diff(before, proposed, FIELDS[kind.target_type])
                if not changes and file is None and not removes_file:
                    raise NOTHING_CHANGED
                removal = {"remove_company_image": True} if removes_file else {}
                payload, before = {"id": str(target_id), **removal, **changes}, old
            waiting = ChangeRequest.objects.filter(
                target_type=kind.target_type, target_id=target_id, status__in=WAITING
            )
            if waiting.exists():
                raise ALREADY_WAITING
        held = (
            {"key": file_key, "name": file.name, "type": file.content_type}
            if file is not None and file_key is not None
            else None
        )
        try:
            # A request sent at the same moment loses on the one-open index, not on the check.
            with transaction.atomic():
                request = ChangeRequest.objects.create(
                    requester_id=ctx.signed_in().user.pk,
                    change_type=change_type,
                    target_type=kind.target_type,
                    target_id=target_id if kind.target_type else None,
                    org_id=org_id,
                    summary=summary[:500],
                    payload=payload,
                    before=before,
                    file=held,
                )
        except IntegrityError:
            raise ALREADY_WAITING from None
        if file is not None and file_key is not None:
            _keep_after_commit(file_key, file, request.pk)
        # An admin-console event, kept off the organization's own log.
        record(
            action="change_request",
            module="admin",
            object_type="admin_change_requests",
            object_id=request.pk,
            summary=f"Asked for approval: {summary}",
            after={
                "change_type": change_type,
                "target_id": str(target_id) if target_id else None,
                "org_id": str(org_id) if org_id else None,
            },
        )
        producers.change_requested(ctx, request.pk, summary, org_id)
    raise Held(None if ctx.dry_run else request.pk)


def _keep_after_commit(key: str, file: FileIn, request_id: UUID) -> None:
    """Today uploads the file before saving the request, so a failed upload leaves no request;
    here the put runs after commit and a failure cancels the request it belongs to."""
    content, content_type = file.content, file.content_type or "application/octet-stream"
    scope = current().platform()

    def put() -> None:
        try:
            store().put(key, content, content_type)
        except Exception:
            with transaction.atomic(), scoped(scope):
                cancelled = ChangeRequest.objects.filter(
                    pk=request_id, status=ChangeStatus.PENDING
                ).update(status=ChangeStatus.CANCELLED, updated_at=timezone.now())
                if cancelled:
                    record(
                        action="change_cancel",
                        module="admin",
                        object_type="admin_change_requests",
                        object_id=request_id,
                        summary="Cancelled: the logo could not be stored",
                    )
            raise

    transaction.on_commit(put)


def held_file(request: ChangeRequest) -> dict[str, Any] | None:
    """The held logo's input for the operation an approve runs, read back from storage."""
    file = request.file
    if not isinstance(file, dict) or not file.get("key"):
        return None
    try:
        content = store().get(str(file["key"]))
    except Exception:
        log.exception("held_file_unreadable", change_request_id=str(request.pk))
        return None
    if content is None:
        return None
    return {
        "name": file.get("name") or "",
        "content_type": file.get("type") or "",
        "content": content,
    }


def discard_held_file(request: ChangeRequest) -> None:
    file = request.file
    if not isinstance(file, dict) or not file.get("key"):
        return
    key = str(file["key"])

    def delete() -> None:
        store().delete([key])

    transaction.on_commit(delete, robust=True)


def waiting_target_ids(target_type: str) -> list[UUID]:
    """Records with a change waiting: the staff lists mark them and disable delete and lock
    (sites.md, "Settings-mode list"). Run in platform scope."""
    rows = ChangeRequest.objects.filter(
        target_type=target_type, status__in=WAITING, target_id__isnull=False
    ).values_list("target_id", flat=True)
    return [row for row in rows if row is not None]
