"""Who a database transaction acts for and in which org: what RLS and the audit trigger read.

A scope lives in two places that must agree: a context variable that Python code reads
(managers, the audit writer) and transaction-local Postgres settings that policies read.
`scoped()` sets both and restores the previous scope on exit.
"""

from collections.abc import Iterator
from contextlib import contextmanager, suppress
from contextvars import ContextVar
from dataclasses import dataclass, replace
from typing import Literal
from uuid import UUID

from django.db import DatabaseError, connection

# none: sees nothing. org: one org's rows. platform: every org's rows, read-only (staff, after
# their permission check). auth: the sign-in path, which must find a user by email before any
# org is known; it may read and update users and read organizations, nothing else.
# import: the legacy import (ADR 0026), run as the schema owner. Policies see only the org it
# names; the audit trigger keeps an imported row's own actor and time only in this scope and
# only for the table's owner, so the app role gains nothing from it.
# archive: `archive_audit_log`, run as the schema owner. Only there, and only for the owner, may
# rows of a registered year move from `audit_log` to `audit_log_archived`.
ScopeKind = Literal["none", "org", "platform", "auth", "import", "archive"]
ActorKind = Literal["user", "agent", "system", "anonymous"]


@dataclass(frozen=True)
class Scope:
    kind: ScopeKind = "none"
    org_id: UUID | None = None
    user_id: UUID | None = None
    actor_kind: ActorKind = "anonymous"
    impersonator_id: UUID | None = None
    request_id: str | None = None
    # The OAuth client an agent acts through; kept when a person confirms that agent's
    # pending action, so its audit rows name both (agents/AGENTS.md).
    agent_client_id: str | None = None
    # Copied into audit rows; not read by policies.
    actor_role: str | None = None
    actor_name: str | None = None
    actor_email: str | None = None
    ip_address: str | None = None
    user_agent: str | None = None

    def acting_in(self, org_id: UUID | None) -> Scope:
        return replace(self, kind="org", org_id=org_id)

    def platform(self, org_id: UUID | None = None) -> Scope:
        return replace(self, kind="platform", org_id=org_id)

    def for_auth(self) -> Scope:
        return replace(self, kind="auth")


# Scope is frozen, so sharing the default instance is safe.
_current: ContextVar[Scope] = ContextVar("tenancy_scope", default=Scope())  # noqa: B039


def current() -> Scope:
    return _current.get()


def _text(value: object) -> str:
    return "" if value is None else str(value)


def _apply(scope: Scope) -> None:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT set_config('app.scope', %s, true), set_config('app.org_id', %s, true),"
            " set_config('app.user_id', %s, true), set_config('app.actor_kind', %s, true),"
            " set_config('app.impersonator_id', %s, true), set_config('app.request_id', %s, true),"
            " set_config('app.agent_client_id', %s, true)",
            [
                scope.kind,
                _text(scope.org_id),
                _text(scope.user_id),
                scope.actor_kind,
                _text(scope.impersonator_id),
                _text(scope.request_id),
                _text(scope.agent_client_id),
            ],
        )


def activate(scope: Scope) -> None:
    """Sets the scope for the rest of the current transaction (under ATOMIC_REQUESTS, the
    request's)."""
    if not connection.in_atomic_block:
        raise RuntimeError("A scope is transaction-local; open a transaction first.")
    _current.set(scope)
    _apply(scope)


def reset() -> None:
    """Forgets the scope at the end of a request.

    The Postgres side normally ends with the request's transaction. When an outer transaction
    is still open (a test, or a caller that wrapped the request), clear it there too, so the
    two sides never disagree.
    """
    _current.set(Scope())
    if connection.in_atomic_block and not connection.needs_rollback:
        # A failed transaction rolls back, taking the settings with it.
        with suppress(DatabaseError):
            _apply(Scope())


@contextmanager
def scoped(scope: Scope) -> Iterator[Scope]:
    if not connection.in_atomic_block:
        raise RuntimeError("A scope is transaction-local; open a transaction first.")
    previous = _current.get()
    token = _current.set(scope)
    _apply(scope)
    try:
        yield scope
    finally:
        _current.reset(token)
        # A failed transaction rolls back, taking the settings with it.
        with suppress(DatabaseError):
            _apply(previous)
