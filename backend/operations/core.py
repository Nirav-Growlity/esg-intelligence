from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, ClassVar, Literal
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.db import connection, transaction
from django.http import HttpRequest

from audit.writer import tally
from core.schema import Schema

if TYPE_CHECKING:
    from accounts.principal import Principal


@dataclass(frozen=True)
class Actor:
    kind: Literal["user", "agent", "anonymous"]
    user_id: UUID | None = None


ANONYMOUS = Actor(kind="anonymous")


@dataclass(frozen=True)
class Context:
    actor: Actor
    dry_run: bool
    # The signed-in person, None for public operations (accepting an invitation).
    principal: Principal | None = None
    # Ties log lines and audit rows to one request.
    request_id: str | None = None
    # The HTTP request, set only by the HTTP layer. Operations that change the caller's session
    # (password change, login as) read it in `after_save`, never in `execute`.
    request: HttpRequest | None = None

    def signed_in(self) -> Principal:
        if self.principal is None:
            raise PermissionDenied("Sign in to continue.")
        return self.principal

    def http_request(self) -> HttpRequest:
        if self.request is None:
            raise PermissionDenied("This operation needs a browser session.")
        return self.request


class OperationError(Exception):
    """A business rule refused the operation; becomes problem+json with this status."""

    def __init__(
        self,
        status: int,
        type_: str,
        detail: str,
        *,
        errors: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(detail)
        self.status = status
        self.type_ = type_
        self.detail = detail
        # Field errors ({field, message}) for the problem's `errors` member.
        self.errors = errors


READ_ONLY = OperationError(
    403, "impersonation_read_only", "Read-only mode. Request edit access to make changes."
)


class Operation[In: Schema, Out: Schema]:
    """One typed write. Subclasses set name, input and output, and override authorize and execute.

    authorize runs inside the transaction, before execute. Checks that need loaded rows
    raise PermissionDenied or OperationError from execute; the transaction then rolls back.
    A save must write at least one audit record (audit.writer.record).
    """

    name: ClassVar[str]
    input: type[In]
    output: type[Out]
    # session: a signed-in person (accounts.http_auth.SessionAuth); public: anyone, CSRF-checked.
    auth: ClassVar[Literal["session", "public"]] = "session"
    # Login as is read-only; the few writes it allows (stop login as) say so.
    allowed_while_impersonating: ClassVar[bool] = False

    def authorize(self, ctx: Context, data: In) -> None:
        raise PermissionDenied("This operation declares no permission rule.")

    def execute(self, ctx: Context, data: In) -> Out:
        raise NotImplementedError

    def after_save(self, ctx: Context, data: In, result: Out) -> None:
        """Session effects of a save (sign the caller in as someone else, keep the current
        session valid after a password change). Runs only for a save that committed its
        savepoint, never for a dry run, so a refused or previewed change leaves the session as
        it was. An operation that overrides it can only be saved over HTTP (run_operation)."""

    @classmethod
    def changes_session(cls) -> bool:
        return cls.after_save is not Operation.after_save


# A preview must never hold locks long enough to stall a real save.
DRY_RUN_LOCK_TIMEOUT = "2s"


def _refuse_read_only(op: Operation[Schema, Schema], ctx: Context) -> None:
    principal = ctx.principal
    if ctx.dry_run or principal is None or not principal.is_impersonating:
        return
    # Super Admin may edit while logged in as a client; other staff need a grant (M6).
    if op.allowed_while_impersonating or principal.impersonator_is_super_admin:
        return
    raise READ_ONLY


def run_operation[In: Schema, Out: Schema](op: Operation[In, Out], ctx: Context, data: In) -> Out:
    # Enforced here, not in HTTP auth, so no caller can get around it (AGENTS.md).
    if ctx.actor.kind == "agent" and not ctx.dry_run:
        raise PermissionDenied("Agents can only preview; a person confirms the change.")
    _refuse_read_only(op, ctx)  # type: ignore[arg-type]
    # Checked before anything is written: after_save would refuse too, but only after commit.
    if op.changes_session() and ctx.request is None and not ctx.dry_run:
        raise PermissionDenied("This operation needs a browser session.")
    with transaction.atomic(), tally() as audited:
        if ctx.dry_run:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT set_config('lock_timeout', %s, true)", [DRY_RUN_LOCK_TIMEOUT]
                )
        op.authorize(ctx, data)
        result = op.execute(ctx, data)
        if ctx.dry_run:
            transaction.set_rollback(True)
        elif audited.calls == 0:
            raise RuntimeError(f"{op.name} saved without an audit record.")
    if not ctx.dry_run:
        op.after_save(ctx, data, result)
    return result
