"""Reads for the review queue and the staff switch. Session sign-in only: agents read their own
proposals through the MCP endpoint."""

from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from django.http import HttpRequest
from ninja import Query, Router
from ninja.errors import HttpError

from accounts.http_auth import SessionAuth
from accounts.models import ClientRole, User
from accounts.principal import Principal
from agents.auth import agents_enabled
from agents.builtin import DOCUMENTS_CLIENT
from agents.idp import consent_details
from agents.models import ActionStatus, AgentAccess, PendingAction
from agents.operations import AgentAccessOut
from core.problems import Problem
from core.schema import Schema
from sites.models import Site
from tenancy.scope import current, scoped

router = Router(tags=["agents"], by_alias=True, auth=SessionAuth())

ERRORS: dict[int, Any] = {401: Problem, 403: Problem, 404: Problem}


class ActionRow(Schema):
    id: UUID
    operation: str
    status: str
    summary: str
    site_id: UUID | None
    site_name: str | None
    question_code: str
    year: int | None
    month: int | None
    agent_name: str
    on_behalf_of: str
    # Only the person the agent acted for can confirm or edit; an org admin can also reject.
    mine: bool
    batch_id: UUID | None
    input: dict[str, Any]
    preview: dict[str, Any] | None
    error: dict[str, Any] | None
    created_at: datetime
    expires_at: datetime
    decided_at: datetime | None


class ActionsOut(Schema):
    items: list[ActionRow]
    enabled: bool


@router.get("/actions", response={200: ActionsOut, **ERRORS}, operation_id="agents_actions")
def actions(request: HttpRequest, status: str = ActionStatus.PENDING) -> ActionsOut:
    principal: Principal = request.auth  # type: ignore[attr-defined]
    user = principal.user
    if user.org_id is None:
        raise HttpError(404, "Organization not found.")
    rows = PendingAction.objects.filter(org_id=user.org_id)
    if status:
        rows = rows.filter(status=status)
    if user.role != ClientRole.ORG_ADMIN:
        rows = rows.filter(on_behalf_of=user)
    found = list(rows.order_by("-created_at", "-pk")[:500])
    sites = dict(
        Site.objects.filter(pk__in={a.site_id for a in found if a.site_id}).values_list(
            "pk", "name"
        )
    )
    people = dict(
        User.objects.filter(pk__in={a.on_behalf_of_id for a in found}).values_list("pk", "name")
    )
    return ActionsOut(
        enabled=agents_enabled(user.org_id) or agents_enabled(user.org_id, DOCUMENTS_CLIENT),
        items=[
            ActionRow(
                id=a.pk,
                operation=a.operation,
                status=a.status,
                summary=a.summary,
                site_id=a.site_id,
                site_name=sites.get(a.site_id) if a.site_id else None,
                question_code=a.question_code,
                year=a.year,
                month=a.month,
                agent_name=a.agent_name,
                on_behalf_of=people.get(a.on_behalf_of_id) or "",
                mine=a.on_behalf_of_id == user.pk,
                batch_id=a.batch_id,
                input=a.input,
                preview=a.preview,
                error=a.error,
                created_at=a.created_at,
                expires_at=a.expires_at,
                decided_at=a.decided_at,
            )
            for a in found
        ],
    )


@router.get(
    "/access/{org_id}", response={200: AgentAccessOut, **ERRORS}, operation_id="agents_access_of"
)
def access_of(request: HttpRequest, org_id: UUID) -> AgentAccessOut:
    principal: Principal = request.auth  # type: ignore[attr-defined]
    principal.require_staff("organizations.view")
    with scoped(current().platform()):
        row = AgentAccess.objects.filter(org_id=org_id).first() or AgentAccess()
    return AgentAccessOut(
        org_id=org_id, enabled=row.enabled, documents_enabled=row.documents_enabled
    )


class ConsentOut(Schema):
    client: str
    client_id: str
    scopes: list[str]


@router.get("/consent", response={200: ConsentOut, **ERRORS}, operation_id="agents_consent")
def consent(request: HttpRequest, signed: Annotated[str, Query(alias="request")]) -> ConsentOut:
    """What the consent screen names: read from the IdP's signed request, so a link can't
    show one agent's name over another agent's request."""
    found = consent_details(signed)
    if found is None:
        raise HttpError(404, "This link is incomplete. Start again from the agent.")
    client, scopes = found
    return ConsentOut(client=client.name or client.id, client_id=client.id, scopes=scopes)
