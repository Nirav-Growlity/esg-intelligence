"""Who may use the assistant, and what its tools run as.

The person needs the `ai_assistant` feature, as today. Staff can't open it, also not while logged
in as a client: conversations are the person's own (ADR 0038). The tools run as an agent principal,
so the operation layer refuses every save but a proposal, and `acting` checks the person again
before each of them, since an answer runs outside any request.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Final
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.db import transaction

from accounts.models import User
from accounts.principal import Principal, live_check, staff_context
from agents.auth import PROPOSE, READ, agents_enabled
from agents.builtin import ASSISTANT_CLIENT, DOCUMENTS_CLIENT
from agents.operations import DOCUMENTS_OFF
from assistant import model
from ghg.entry_rules import feature_on
from operations.core import OperationError
from orgs.models import Organization
from tenancy.scope import Scope, scoped

FEATURE: Final = "ai_assistant"
UNAVAILABLE = OperationError(409, "unavailable", "The assistant is not available.")
FEATURE_OFF = OperationError(403, "forbidden", "Feature unavailable")


class NoAccess(Exception):
    """The feature went off, or the person may no longer act."""


@dataclass(frozen=True)
class Caller:
    """The person an answer is for, with their access as it is at this step."""

    principal: Principal
    org: Organization

    @property
    def user(self) -> User:
        return self.principal.user


def _its_own_person(principal: Principal) -> bool:
    return not (principal.is_agent or principal.is_impersonating or principal.staff is not None)


def may_use(principal: Principal, org: Organization) -> bool:
    return _its_own_person(principal) and feature_on(org, FEATURE) and model.available()


def person(principal: Principal) -> Organization:
    """The org of a person who may use the assistant, or a refusal. Run in their org scope."""
    if not _its_own_person(principal):
        raise PermissionDenied("Only people of an organization can use the assistant.")
    org_id = principal.user.org_id
    org = Organization.objects.filter(pk=org_id).first() if org_id else None
    if org is None or not feature_on(org, FEATURE):
        raise PermissionDenied("Feature unavailable")
    if not model.available():
        raise UNAVAILABLE
    return org


def sheet_person(principal: Principal) -> Organization:
    """The org of a person who may add spreadsheets. Sending a customer's rows to Anthropic needs
    what sending their bills needs."""
    org = person(principal)
    if not feature_on(org, "ghg.bulk_import"):
        raise FEATURE_OFF
    if not agents_enabled(org.pk, DOCUMENTS_CLIENT):
        raise DOCUMENTS_OFF
    return org


@dataclass(frozen=True)
class Identity:
    """Whose answer runs, kept between its steps instead of a session."""

    org_id: UUID
    user_id: UUID
    request_id: str | None

    def scope(self) -> Scope:
        return Scope(
            kind="org",
            org_id=self.org_id,
            user_id=self.user_id,
            actor_kind="agent",
            agent_client_id=ASSISTANT_CLIENT,
            request_id=self.request_id,
            actor_role="agent",
        )


@contextmanager
def own(who: Identity) -> Iterator[None]:
    """A short transaction on the person's own conversations; checks nothing about them."""
    with transaction.atomic(), scoped(who.scope()):
        yield


@contextmanager
def acting(who: Identity) -> Iterator[Caller]:
    """A short transaction as the person's agent, with the checks a session gets per request."""
    with transaction.atomic():
        with scoped(Scope(kind="auth", user_id=who.user_id)):
            user = User.objects.filter(pk=who.user_id).first()
            if (
                user is None
                or user.org_id != who.org_id
                or live_check(user) is not None
                or staff_context(user) is not None
            ):
                raise NoAccess
        with scoped(who.scope()):
            org = Organization.objects.get(pk=who.org_id)
            if not feature_on(org, FEATURE):
                raise NoAccess
            principal = Principal(
                user=user,
                staff=None,
                agent_client_id=ASSISTANT_CLIENT,
                agent_scopes=frozenset({READ, PROPOSE}),
            )
            yield Caller(principal, org)
