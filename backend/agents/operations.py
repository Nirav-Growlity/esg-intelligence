"""Pending actions: an agent proposes, the server previews and stores, a person decides.

Nothing an agent sends is saved as the change itself. `agents.propose` is the one operation an
agent may save, and what it saves is the proposal. Confirming runs the real operation again as
the person the agent acted for, against the data as it is then, so every rule of that
operation judges the change afresh.
"""

import hashlib
import json
from collections.abc import Iterable
from dataclasses import replace
from datetime import timedelta
from typing import Any, Self
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models.functions import Now
from django.utils import timezone
from pydantic import Field, ValidationError, model_validator

from accounts.models import ClientRole
from agents.auth import PROPOSE, agents_enabled
from agents.builtin import DOCUMENTS_CLIENT, NAMES
from agents.models import ActionStatus, AgentAccess, PendingAction
from audit.writer import record
from core.schema import Schema
from ghg.models import Entry
from ghg.operations import _lock_with_partner
from operations.core import Actor, Context, Operation, OperationError, run_operation
from operations.registry import OperationClass, register, registered_operations
from orgs.models import Organization
from sites.models import Site
from tenancy.scope import current, scoped

LIFETIME = timedelta(days=7)
MAX_BULK = 200

ALREADY_DECIDED = OperationError(409, "already_decided", "This action was already decided.")
NOT_FOUND = OperationError(404, "not_found", "Action not found.")
EXPIRED = OperationError(409, "expired", "This action has expired.")
CHANGED = OperationError(
    409, "changed", "The record changed after the agent proposed this. Ask the agent again."
)
AGENTS_OFF = OperationError(
    409, "agents_off", "Outside agents are not enabled for this organization."
)
DOCUMENTS_OFF = OperationError(
    409, "agents_off", "Document reading is not enabled for this organization."
)

# Operations whose input names an existing entry: confirm refuses if it changed since.
TARGETS_ENTRY = frozenset({"ghg.update_entry", "ghg.delete_entry"})


def proposable() -> dict[str, OperationClass]:
    return {op.name: op for op in registered_operations() if op.agent_proposable}


def _hash(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


def _org_id() -> UUID:
    org_id = current().org_id
    if org_id is None:
        raise PermissionDenied("No organization.")
    return org_id


def _preview(op_class: OperationClass, ctx: Context, data: Schema) -> dict[str, Any]:
    """The operation's dry run, nested: its rollback ends at its own savepoint."""
    preview = replace(ctx, dry_run=True)
    result = run_operation(op_class(), preview, data)
    dumped: dict[str, Any] = result.model_dump(mode="json", by_alias=True)
    return dumped


def _parse(op_class: OperationClass, raw: dict[str, Any]) -> Schema:
    try:
        data: Schema = op_class.input.model_validate(raw)
    except ValidationError as err:
        raise OperationError(422, "invalid_input", "The proposed input is not valid.") from err
    return data


def _canonical(data: Schema) -> dict[str, Any]:
    """The input as stored: camelCase keys whatever the agent sent (inputs accept both), so
    the description and the changed-since check always find the entry they name."""
    stored: dict[str, Any] = data.model_dump(mode="json", by_alias=True, exclude_unset=True)
    return stored


class _Described(Schema):
    summary: str = ""
    site_id: UUID | None = None
    question_code: str = ""
    year: int | None = None
    month: int | None = None
    target_id: UUID | None = None
    target_updated_at: Any = None


def _int(value: Any) -> int | None:
    try:
        return int(value)
    except TypeError, ValueError:
        return None


def _describe(op_name: str, raw: dict[str, Any]) -> _Described:
    """What the review queue shows about a proposal, read from the data the operation names."""
    entry_id = raw.get("entryId")
    if op_name in TARGETS_ENTRY and entry_id:
        entry = Entry.objects.filter(pk=entry_id, org_id=_org_id()).first()
        if entry is None:
            return _Described()
        site = Site.objects.filter(pk=entry.site_id).first()
        return _Described(
            summary=f"{entry.question_code} · {site.name if site else ''}",
            site_id=entry.site_id,
            question_code=entry.question_code,
            year=entry.year,
            month=entry.month,
            target_id=entry.pk,
            target_updated_at=entry.updated_at,
        )
    site_id, code = raw.get("siteId"), str(raw.get("questionCode") or "").upper()[:4]
    site = Site.objects.filter(pk=site_id).first() if site_id else None
    return _Described(
        summary=f"{code} · {site.name}" if site else code,
        site_id=site.pk if site else None,
        question_code=code,
        year=_int(raw.get("year")),
        month=_int(raw.get("month")),
    )


class ActionOut(Schema):
    id: UUID | None
    operation: str
    status: str
    summary: str
    preview: dict[str, Any] | None
    batch_id: UUID | None
    expires_at: Any = None


def _out(action: PendingAction, *, dry_run: bool = False) -> ActionOut:
    return ActionOut(
        id=None if dry_run else action.pk,
        operation=action.operation,
        status=action.status,
        summary=action.summary,
        preview=action.preview,
        batch_id=action.batch_id,
        expires_at=None if dry_run else action.expires_at,
    )


# Proposing (agents only)


class ProposeIn(Schema):
    operation: str
    input: dict[str, Any]
    # Sent again with the same input, the agent gets the stored action back.
    idempotency_key: str = Field(min_length=1, max_length=200)
    batch_id: UUID | None = None


@register
class Propose(Operation[ProposeIn, ActionOut]):
    name = "agents.propose"
    input = ProposeIn
    output = ActionOut
    agent_may_save = True

    def authorize(self, ctx: Context, data: ProposeIn) -> None:
        principal = ctx.signed_in()
        if not principal.is_agent or PROPOSE not in principal.agent_scopes:
            raise PermissionDenied("Only an agent with the propose permission can propose.")

    def execute(self, ctx: Context, data: ProposeIn) -> ActionOut:
        if _stored(ctx, data) is not None:
            raise IDEMPOTENCY_CONFLICT
        return store_proposal(
            ctx,
            data,
            client_id=ctx.signed_in().agent_client_id or "",
            attachment_key=ctx.attachment_key or "",
        )


def store_proposal(
    ctx: Context, data: ProposeIn, *, client_id: str, attachment_key: str = ""
) -> ActionOut:
    """Previews the change as the caller and stores it for them to confirm. Called by an operation
    that has judged the caller: an agent proposing, or a person completing a line the document
    reader could not (documents.complete_line)."""
    principal = ctx.signed_in()
    op_class = proposable().get(data.operation)
    if op_class is None:
        raise OperationError(422, "not_proposable", "Agents can't propose this operation.")
    parsed = _parse(op_class, data.input)
    # The caller's own preview: refusals (validation, access, locks) reach them now.
    preview = _preview(op_class, ctx, parsed)
    stored = _canonical(parsed)
    described = _describe(data.operation, stored)
    action = PendingAction(
        org_id=_org_id(),
        operation=data.operation,
        input=stored,
        preview=preview,
        on_behalf_of=principal.user,
        agent_client_id=client_id,
        agent_name=_agent_name(client_id),
        batch_id=data.batch_id,
        idempotency_key=data.idempotency_key,
        input_hash=_input_hash(data),
        attachment_key=attachment_key,
        expires_at=timezone.now() + LIFETIME,
        **described.model_dump(),
    )
    try:
        with transaction.atomic():
            action.save()
    except IntegrityError:
        # The same key arrived twice at once; the other request stored it.
        raise OperationError(
            409, "idempotency_conflict", "This proposal is already being stored."
        ) from None
    record(
        action="create",
        module="agents",
        object_type="pending_action",
        object_id=action.pk,
        summary=action.summary,
        after={"operation": action.operation, "input": action.input},
        site_id=action.site_id,
        ques_code=action.question_code,
        source="agent" if principal.is_agent else "web",
    )
    return _out(action, dry_run=ctx.dry_run)


IDEMPOTENCY_CONFLICT = OperationError(
    409, "idempotency_conflict", "This key was used for a different proposal."
)


def _input_hash(data: ProposeIn) -> str:
    return _hash({"operation": data.operation, "input": data.input})


def _stored(ctx: Context, data: ProposeIn) -> PendingAction | None:
    principal = ctx.signed_in()
    return PendingAction.objects.filter(
        agent_client_id=principal.agent_client_id,
        on_behalf_of=principal.user,
        idempotency_key=data.idempotency_key,
    ).first()


def submit(ctx: Context, data: ProposeIn, *, attachment_key: str = "") -> ActionOut:
    """What an agent calls: a proposal sent again with its key returns the stored action (a
    read, so no audit row); a new one goes through agents.propose. `attachment_key` is for the
    server's own document reader; no agent input reaches it."""
    existing = _stored(ctx, data)
    if existing is not None:
        if existing.input_hash != _input_hash(data):
            raise IDEMPOTENCY_CONFLICT
        return _out(existing)
    return run_operation(Propose(), replace(ctx, attachment_key=attachment_key or None), data)


def _agent_name(client_id: str | None) -> str:
    from allauth.idp.oidc.models import Client

    if not client_id:
        return ""
    if client_id in NAMES:
        return NAMES[client_id]
    client = Client.objects.filter(pk=client_id).only("name").first()
    return (client.name if client else "")[:100]


# Deciding (people only)


def _switched_off(actions: Iterable[PendingAction]) -> dict[str, OperationError]:
    """Each agent's own switch: off stops confirming and editing what it proposed."""
    return {
        client_id: DOCUMENTS_OFF if client_id == DOCUMENTS_CLIENT else AGENTS_OFF
        for client_id in {a.agent_client_id for a in actions}
        if not agents_enabled(_org_id(), client_id)
    }


def _person(ctx: Context) -> Any:
    principal = ctx.signed_in()
    if principal.is_agent:
        raise PermissionDenied("A person decides an agent's proposal.")
    return principal


def _locked(ids: list[UUID]) -> list[PendingAction]:
    return list(
        PendingAction.objects.filter(org_id=_org_id(), pk__in=ids)
        .select_for_update()
        .order_by("pk")
    )


class Outcome(Schema):
    id: UUID
    status: str
    # problem type and detail when confirm refused it
    error: dict[str, Any] | None = None
    result: dict[str, Any] | None = None


def _fail(action: PendingAction, err: OperationError | PermissionDenied) -> Outcome:
    if isinstance(err, OperationError):
        error = {"type": err.type_, "detail": err.detail, "errors": err.errors}
    else:
        error = {"type": "forbidden", "detail": str(err) or "Not allowed."}
    action.status = ActionStatus.FAILED
    action.error = error
    action.decided_at = timezone.now()
    action.save(update_fields=["status", "error", "decided_at"])
    record(
        action="update",
        module="agents",
        object_type="pending_action",
        object_id=action.pk,
        summary=action.summary,
        before={"status": ActionStatus.PENDING},
        after={"status": action.status, "error": error},
        site_id=action.site_id,
        ques_code=action.question_code,
    )
    return Outcome(id=action.pk, status=action.status, error=error)


def expire(action: PendingAction) -> None:
    action.status = ActionStatus.EXPIRED
    action.save(update_fields=["status"])
    record(
        action="update",
        module="agents",
        object_type="pending_action",
        object_id=action.pk,
        summary=action.summary,
        before={"status": ActionStatus.PENDING},
        after={"status": action.status},
        site_id=action.site_id,
        ques_code=action.question_code,
    )


def _untouched(outcomes: list[Outcome]) -> None:
    """Nothing was decided (every action already was): answer as for a single double click."""
    if all(o.error is not None and o.error.get("type") == "already_decided" for o in outcomes):
        raise ALREADY_DECIDED


def _expired(action: PendingAction) -> bool:
    return bool(PendingAction.objects.filter(pk=action.pk, expires_at__lte=Now()).exists())


def _confirm_one(ctx: Context, action: PendingAction) -> Outcome:
    """Runs one locked action as the confirming person. Refusals are stored on the action and
    returned, so a batch goes on with the next one."""
    principal = ctx.signed_in()
    if action.status != ActionStatus.PENDING:
        return Outcome(id=action.pk, status=action.status, error=_problem(ALREADY_DECIDED))
    if action.on_behalf_of_id != principal.user.pk:
        raise PermissionDenied("Only the person the agent acted for can confirm.")
    if _expired(action):
        expire(action)
        return Outcome(id=action.pk, status=action.status, error=_problem(EXPIRED))
    if action.target_id is not None:
        # Locked first (with its Q4/Q17 partner, in the order the edit itself locks), so an
        # edit can't land between this check and the change.
        entry = _lock_with_partner(action.org_id, action.target_id)
        if entry is None or entry.updated_at != action.target_updated_at:
            return _fail(action, CHANGED)
    op_class = proposable().get(action.operation)
    if op_class is None:
        return _fail(action, OperationError(422, "not_proposable", "No longer proposable."))
    try:
        data = _parse(op_class, action.input)
        # The change runs as the person, and its audit rows name the agent and this action.
        acting = replace(
            current(), agent_client_id=action.agent_client_id, request_id=str(action.pk)
        )
        person = Context(
            actor=Actor(kind="user", user_id=principal.user.pk),
            dry_run=ctx.dry_run,
            principal=principal,
            request_id=str(action.pk),
            attachment_key=action.attachment_key or None,
        )
        with transaction.atomic(), scoped(acting):
            result = run_operation(op_class(), person, data)
    except (OperationError, PermissionDenied) as err:
        return _fail(action, err)
    dumped = result.model_dump(mode="json", by_alias=True)
    action.status = ActionStatus.CONFIRMED
    action.decided_by = principal.user.pk
    action.decided_at = timezone.now()
    action.result = dumped
    action.save(update_fields=["status", "decided_by", "decided_at", "result"])
    record(
        action="update",
        module="agents",
        object_type="pending_action",
        object_id=action.pk,
        summary=action.summary,
        before={"status": ActionStatus.PENDING},
        after={"status": action.status},
        site_id=action.site_id,
        ques_code=action.question_code,
    )
    return Outcome(id=action.pk, status=action.status, result=dumped)


def _problem(err: OperationError) -> dict[str, Any]:
    return {"type": err.type_, "detail": err.detail}


class ConfirmIn(Schema):
    ids: list[UUID] = Field(min_length=1, max_length=MAX_BULK)


class ConfirmOut(Schema):
    outcomes: list[Outcome]


@register
class Confirm(Operation[ConfirmIn, ConfirmOut]):
    """Confirms one action or many (the queue's bulk confirm). Each runs on its own; a refusal
    marks that action failed and the rest go on."""

    name = "agents.confirm"
    input = ConfirmIn
    output = ConfirmOut

    def authorize(self, ctx: Context, data: ConfirmIn) -> None:
        _person(ctx)

    def execute(self, ctx: Context, data: ConfirmIn) -> ConfirmOut:
        found = {a.pk: a for a in _locked(data.ids)}
        if len(found) != len(set(data.ids)):
            raise NOT_FOUND
        off = _switched_off(found.values())
        if all(a.agent_client_id in off for a in found.values()):
            raise next(iter(off.values()))
        outcomes = [
            Outcome(id=pk, status=found[pk].status, error=_problem(refused))
            if (refused := off.get(found[pk].agent_client_id))
            else _confirm_one(ctx, found[pk])
            for pk in dict.fromkeys(data.ids)
        ]
        _untouched(outcomes)
        return ConfirmOut(outcomes=outcomes)


class EditIn(Schema):
    id: UUID
    input: dict[str, Any]


@register
class Edit(Operation[EditIn, ActionOut]):
    """The person changes what the agent proposed; the preview is made again, as them."""

    name = "agents.edit"
    input = EditIn
    output = ActionOut

    def authorize(self, ctx: Context, data: EditIn) -> None:
        _person(ctx)

    def execute(self, ctx: Context, data: EditIn) -> ActionOut:
        principal = ctx.signed_in()
        action = next(iter(_locked([data.id])), None)
        if action is None:
            raise NOT_FOUND
        for refused in _switched_off([action]).values():
            raise refused
        if action.on_behalf_of_id != principal.user.pk:
            raise PermissionDenied("Only the person the agent acted for can edit this.")
        if action.status != ActionStatus.PENDING:
            raise ALREADY_DECIDED
        if _expired(action):
            raise EXPIRED
        op_class = proposable().get(action.operation)
        if op_class is None:
            raise OperationError(422, "not_proposable", "No longer proposable.")
        before = {"input": action.input}
        parsed = _parse(op_class, data.input)
        action.preview = _preview(op_class, ctx, parsed)
        action.input = _canonical(parsed)
        action.input_hash = _hash({"operation": action.operation, "input": action.input})
        described = _describe(action.operation, action.input)
        for field, value in described.model_dump().items():
            setattr(action, field, value)
        action.save()
        record(
            action="update",
            module="agents",
            object_type="pending_action",
            object_id=action.pk,
            summary=action.summary,
            before=before,
            after={"input": action.input},
            site_id=action.site_id,
            ques_code=action.question_code,
        )
        return _out(action, dry_run=ctx.dry_run)


class RejectIn(Schema):
    ids: list[UUID] = Field(min_length=1, max_length=MAX_BULK)


@register
class Reject(Operation[RejectIn, ConfirmOut]):
    """The person the agent acted for, or an org admin, turns proposals down."""

    name = "agents.reject"
    input = RejectIn
    output = ConfirmOut

    def authorize(self, ctx: Context, data: RejectIn) -> None:
        _person(ctx)

    def execute(self, ctx: Context, data: RejectIn) -> ConfirmOut:
        user = ctx.signed_in().user
        found = {a.pk: a for a in _locked(data.ids)}
        if len(found) != len(set(data.ids)):
            raise NOT_FOUND
        outcomes = []
        for pk in dict.fromkeys(data.ids):
            action = found[pk]
            if action.on_behalf_of_id != user.pk and user.role != ClientRole.ORG_ADMIN:
                raise PermissionDenied("You can't reject this action.")
            if action.status != ActionStatus.PENDING:
                outcomes.append(
                    Outcome(id=pk, status=action.status, error=_problem(ALREADY_DECIDED))
                )
                continue
            action.status = ActionStatus.REJECTED
            action.decided_by = user.pk
            action.decided_at = timezone.now()
            action.save(update_fields=["status", "decided_by", "decided_at"])
            record(
                action="update",
                module="agents",
                object_type="pending_action",
                object_id=pk,
                summary=action.summary,
                before={"status": ActionStatus.PENDING},
                after={"status": action.status},
                site_id=action.site_id,
                ques_code=action.question_code,
            )
            outcomes.append(Outcome(id=pk, status=action.status))
        _untouched(outcomes)
        return ConfirmOut(outcomes=outcomes)


# The per-org switch (Growlity staff)


class AgentAccessIn(Schema):
    org_id: UUID
    # Outside agents, and the built-in document reader; one not sent stays as it is.
    enabled: bool | None = None
    documents_enabled: bool | None = None

    @model_validator(mode="after")
    def _names_a_switch(self) -> Self:
        if self.enabled is None and self.documents_enabled is None:
            raise ValueError("Name a switch.")
        return self


class AgentAccessOut(Schema):
    org_id: UUID
    enabled: bool
    documents_enabled: bool


_SWITCH_NAMES = {"enabled": "Outside agents", "documents_enabled": "Document reading"}


@register
class SetAccess(Operation[AgentAccessIn, AgentAccessOut]):
    name = "agents.set_access"
    input = AgentAccessIn
    output = AgentAccessOut

    def authorize(self, ctx: Context, data: AgentAccessIn) -> None:
        ctx.signed_in().require_staff("organizations.update")

    def execute(self, ctx: Context, data: AgentAccessIn) -> AgentAccessOut:
        with scoped(current().platform()):
            if not Organization.objects.filter(pk=data.org_id, is_deleted=False).exists():
                raise OperationError(404, "not_found", "Organization not found.")
        with scoped(current().acting_in(data.org_id)):
            row = AgentAccess.objects.select_for_update().filter(org_id=data.org_id).first()
            if row is None:
                row = AgentAccess(org_id=data.org_id)
            sent = data.model_dump(include=set(_SWITCH_NAMES), exclude_none=True)
            before = {switch: getattr(row, switch) for switch in sent}
            for switch, on in sent.items():
                setattr(row, switch, on)
            row.changed_by = ctx.signed_in().user.pk
            row.changed_at = timezone.now()
            row.save()
            # Saving the same state still leaves a row, so it isn't before/after.
            changed = before != sent
            record(
                action="update",
                module="agents",
                object_type="agent_access",
                object_id=row.pk,
                summary=", ".join(
                    f"{_SWITCH_NAMES[switch]} {'on' if on else 'off'}"
                    for switch, on in sent.items()
                ),
                before=before if changed else None,
                after=sent if changed else None,
            )
        return AgentAccessOut(
            org_id=data.org_id, enabled=row.enabled, documents_enabled=row.documents_enabled
        )
