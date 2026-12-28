from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, ClassVar, Literal
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.db import connection, transaction
from django.http import HttpRequest

from audit.writer import tally
from core.schema import Schema
from tenancy.scope import current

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
    # An object the server already holds that a created entry gets as its Supporting Document:
    # the bill a proposal was read from (agents.confirm). Never taken from input.
    attachment_key: str | None = None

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
        keep_writes: bool = False,
    ) -> None:
        super().__init__(detail)
        self.status = status
        self.type_ = type_
        self.detail = detail
        # Field errors ({field, message}) for the problem's `errors` member.
        self.errors = errors
        # The refusal itself is recorded (a failed approve puts its request back with the
        # reason): what execute wrote before raising is saved, then the caller gets the error.
        self.keep_writes = keep_writes


class Held(Exception):
    """The change was stored for Super Admin approval instead of applied (approvals.holds).

    Raised from execute; the request and its audit row are saved and the caller answers 202.
    `change_request_id` is None for a dry run, whose request was rolled back.
    """

    detail = "Sent to Super Admin for approval"

    def __init__(self, change_request_id: UUID | None) -> None:
        super().__init__(self.detail)
        self.change_request_id = change_request_id


READ_ONLY = OperationError(
    403, "impersonation_read_only", "Read-only mode. Request edit access to make changes."
)


class FileIn(Schema):
    """An uploaded file as the browser named and typed it."""

    name: str
    content_type: str
    content: bytes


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
    # Staff other than Super Admin may get 202 instead: the change waits for approval.
    may_hold: ClassVar[bool] = False
    # 201 for an operation whose save creates the thing the caller asked for (access request).
    success_status: ClassVar[int] = 200
    # The input field an optional uploaded file goes to (a `FileIn`). The operation is then
    # mounted as multipart: its other fields as JSON text in `payload`, the file in `file`.
    form_file: ClassVar[str | None] = None
    # An agent may ask a person to save this operation's change (agents.propose).
    agent_proposable: ClassVar[bool] = False
    # An agent may save through this operation itself. Only storing a proposal does;
    # tests/test_agents_tokens.py pins the list.
    agent_may_save: ClassVar[bool] = False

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
    # Super Admin may edit while logged in as a client; other staff need an active grant,
    # judged when the request came in (accounts.principal.resolve).
    if op.allowed_while_impersonating or principal.impersonator_may_write:
        return
    raise READ_ONLY


def _keeps_writes(stop: Exception) -> bool:
    return isinstance(stop, Held) or (isinstance(stop, OperationError) and stop.keep_writes)


def run_operation[In: Schema, Out: Schema](op: Operation[In, Out], ctx: Context, data: In) -> Out:
    # Enforced here, not in HTTP auth, so no caller can get around it (AGENTS.md). The scope
    # counts too: it is what Postgres and the audit trigger see.
    is_agent = ctx.actor.kind == "agent" or current().actor_kind == "agent"
    if is_agent and not ctx.dry_run and not op.agent_may_save:
        raise PermissionDenied("Agents can only preview; a person confirms the change.")
    _refuse_read_only(op, ctx)  # type: ignore[arg-type]
    # Checked before anything is written: after_save would refuse too, but only after commit.
    if op.changes_session() and ctx.request is None and not ctx.dry_run:
        raise PermissionDenied("This operation needs a browser session.")
    stop: Exception | None = None
    with transaction.atomic(), tally() as audited:
        if ctx.dry_run:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT set_config('lock_timeout', %s, true)", [DRY_RUN_LOCK_TIMEOUT]
                )
        op.authorize(ctx, data)
        try:
            result = op.execute(ctx, data)
        except (Held, OperationError) as raised:
            if not _keeps_writes(raised):
                raise
            stop = raised
        if ctx.dry_run:
            transaction.set_rollback(True)
        elif audited.calls == 0:
            raise RuntimeError(f"{op.name} saved without an audit record.")
    if stop is not None:
        raise stop
    if not ctx.dry_run:
        op.after_save(ctx, data, result)
    return result
