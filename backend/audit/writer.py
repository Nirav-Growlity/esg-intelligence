"""Writing audit rows (audit.md O1, O2).

`record` runs inside the caller's transaction: if the audit row fails, the business write
fails with it. `record_auth_event` is for sign-in events, whose audit failures never block
signing in or out. The trigger fills actor, actor kind, org, impersonator and request id from
the scope, so neither function takes them.
"""

import json
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, replace
from datetime import date
from typing import Any
from uuid import UUID

import structlog
from django.db import DatabaseError, transaction

from audit.models import AuditLog
from tenancy.scope import Scope, current, scoped

log = structlog.get_logger(__name__)

SNAPSHOT_LIMIT = 256 * 1024
REDACTED = "[REDACTED]"
# Matched against lower-cased keys at any depth. Today's list is exact-match only, which left
# accessToken, new_password and api_secret in full (audit.md edge case 1, decision A42).
_EXACT = {"email", "file_url_signed", "otp", "code"}
_CONTAINS = ("password", "token", "secret", "api_key", "apikey")


def _sensitive(key: str) -> bool:
    lowered = key.lower()
    return lowered in _EXACT or any(part in lowered for part in _CONTAINS)


def redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: REDACTED if _sensitive(str(k)) else redact(v) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value


def _jsonable(value: Any) -> Any:
    return json.loads(json.dumps(value, default=str))


def _changed_fields(before: dict[str, Any], after: dict[str, Any]) -> list[str]:
    keys = [k for k in dict.fromkeys([*before, *after]) if k != "_meta"]
    return [k for k in keys if before.get(k) != after.get(k)]


def _capped(snapshot: dict[str, Any] | None, changed: list[str] | None) -> Any:
    if snapshot is None:
        return None
    text = json.dumps(snapshot, separators=(",", ":"))
    size = len(text.encode())
    if size <= SNAPSHOT_LIMIT:
        return snapshot
    only_changed = {k: snapshot.get(k) for k in changed or []}
    shrunk = {"_truncated": True, "size": size, "changed": only_changed}
    if len(json.dumps(shrunk, separators=(",", ":")).encode()) <= SNAPSHOT_LIMIT:
        return shrunk
    return {"_truncated": True, "size": size}


@dataclass
class _Tally:
    calls: int = 0


_tally: ContextVar[_Tally | None] = ContextVar("audit_tally", default=None)


@contextmanager
def tally() -> Iterator[_Tally]:
    """Counts `record` calls, so the operation runner can refuse a save that wrote no audit."""
    counter = _Tally()
    token = _tally.set(counter)
    try:
        yield counter
    finally:
        _tally.reset(token)


def record(
    *,
    action: str,
    module: str,
    object_type: str,
    object_id: UUID | None = None,
    summary: str | None = None,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
    site_id: UUID | None = None,
    ques_code: str = "",
    period_start: date | None = None,
    source: str = "web",
) -> AuditLog | None:
    if counter := _tally.get():
        counter.calls += 1
    before = _jsonable(before) if before is not None else None
    after = _jsonable(after) if after is not None else None
    changed = _changed_fields(before, after) if before is not None and after is not None else None
    # An update that changed nothing writes nothing (audit.md O1 rule 2).
    if action == "update" and changed == []:
        return None
    scope = current()
    return AuditLog.objects.create(
        action=action,
        module=module,
        object_type=object_type,
        object_id=object_id,
        summary=(summary or "")[:500],
        changed_fields=changed or None,
        old_data=_capped(redact(before) if before is not None else None, changed),
        new_data=_capped(redact(after) if after is not None else None, changed),
        site_id=site_id,
        ques_code=ques_code or "",
        period_start=period_start,
        source=source,
        actor_role=scope.actor_role or "unknown",
        actor_name=(scope.actor_name or "")[:100],
        actor_email=scope.actor_email or "",
        ip_address=(scope.ip_address or "")[:45],
        user_agent=(scope.user_agent or "")[:255],
    )


def actor_scope(scope: Scope, user: Any | None, *, email: str | None = None) -> Scope:
    """The scope an auth event is written under: the account when known, else the typed email."""
    if user is None:
        return replace(
            scope,
            kind="auth",
            user_id=None,
            org_id=None,
            actor_role="unknown",
            actor_name=None,
            actor_email=email,
        )
    return replace(
        scope,
        kind="auth",
        user_id=user.pk,
        org_id=user.org_id,
        actor_role=user.platform_role or user.role or "unknown",
        actor_name=user.name or None,
        actor_email=user.email,
    )


def record_auth_event(user: Any | None, *, email: str | None = None, **entry: Any) -> None:
    try:
        with transaction.atomic(), scoped(actor_scope(current(), user, email=email)):
            record(module="auth", object_type="users", object_id=getattr(user, "pk", None), **entry)
    except DatabaseError:
        log.exception("auth_audit_failed", action=entry.get("action"))
