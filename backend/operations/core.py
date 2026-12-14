from dataclasses import dataclass
from typing import ClassVar, Literal
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.db import connection, transaction

from core.schema import Schema


@dataclass(frozen=True)
class Actor:
    kind: Literal["user", "agent", "anonymous"]
    user_id: UUID | None = None


ANONYMOUS = Actor(kind="anonymous")


@dataclass(frozen=True)
class Context:
    actor: Actor
    dry_run: bool
    # The org this request acts in: a fact about the request, since a user can belong to several.
    org_id: UUID | None = None
    # Ties log lines and, later, audit rows to one request.
    request_id: str | None = None


class OperationError(Exception):
    """A business rule refused the operation; becomes problem+json with this status."""

    def __init__(self, status: int, type_: str, detail: str) -> None:
        super().__init__(detail)
        self.status = status
        self.type_ = type_
        self.detail = detail


class Operation[In: Schema, Out: Schema]:
    """One typed write. Subclasses set name, input and output, and override authorize and execute.

    authorize runs inside the transaction, before execute. Checks that need loaded rows
    raise PermissionDenied or OperationError from execute; the transaction then rolls back.
    """

    name: ClassVar[str]
    input: type[In]
    output: type[Out]

    def authorize(self, ctx: Context, data: In) -> None:
        raise PermissionDenied("This operation declares no permission rule.")

    def execute(self, ctx: Context, data: In) -> Out:
        raise NotImplementedError


# A preview must never hold locks long enough to stall a real save.
DRY_RUN_LOCK_TIMEOUT = "2s"


def run_operation[In: Schema, Out: Schema](op: Operation[In, Out], ctx: Context, data: In) -> Out:
    # Enforced here, not in HTTP auth, so no caller can get around it (AGENTS.md).
    if ctx.actor.kind == "agent" and not ctx.dry_run:
        raise PermissionDenied("Agents can only preview; a person confirms the change.")
    with transaction.atomic():
        if ctx.dry_run:
            # Transaction-scoped settings go through set_config with parameters; the org and
            # actor for RLS and audit will be set the same way.
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT set_config('lock_timeout', %s, true)", [DRY_RUN_LOCK_TIMEOUT]
                )
        op.authorize(ctx, data)
        result = op.execute(ctx, data)
        if ctx.dry_run:
            transaction.set_rollback(True)
    return result
