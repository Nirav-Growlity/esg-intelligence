"""The signed-in person's own name and password (accounts.md, "Change own name",
"Change password")."""

from typing import Annotated

from django.contrib.auth import update_session_auth_hash
from pydantic import AfterValidator

from accounts.fields import NewPassword, OwnName, length
from accounts.models import User
from audit.writer import record
from core.schema import Schema
from operations.core import Context, Operation, OperationError
from operations.registry import register
from tenancy.scope import Scope, current, scoped

WRONG_PASSWORD = "The current password you entered is incorrect."  # noqa: S105 (a message)

CurrentPassword = Annotated[
    str,
    AfterValidator(
        length(
            1,
            50,
            required="Current password is required.",
            too_short="Current password is required.",
            too_long="Password cannot exceed the maximum allowed length.",
        )
    ),
]


class Done(Schema):
    ok: bool = True


def own_row(ctx: Context) -> User:
    return User.objects.get(pk=ctx.signed_in().user.pk)


def audit_scope() -> Scope:
    """Staff-only accounts have no org; their entries go to the admin log (platform scope)."""
    scope = current()
    return scope if scope.org_id is not None else scope.platform()


class NameIn(Schema):
    name: OwnName


@register
class ChangeName(Operation[NameIn, Done]):
    name = "accounts.change_name"
    input = NameIn
    output = Done

    def authorize(self, ctx: Context, data: NameIn) -> None:
        ctx.signed_in()

    def execute(self, ctx: Context, data: NameIn) -> Done:
        principal = ctx.signed_in()
        user = own_row(ctx)
        before = user.name
        user.name = data.name
        user.save(update_fields=["name", "updated_at"])
        with scoped(audit_scope()):
            record(
                action="update",
                module="platform_users" if principal.staff else "org_users",
                object_type="users",
                object_id=user.pk,
                summary=f"Changed own name to {data.name}",
                before={"name": before},
                after={"name": data.name},
            )
        return Done()


class PasswordIn(Schema):
    current_password: CurrentPassword
    new_password: NewPassword


@register
class ChangePassword(Operation[PasswordIn, Done]):
    """Own password only. Today the raw `admin` role could reset anyone's password here
    (accounts.md FIX); staff send a reset link instead."""

    name = "accounts.change_password"
    input = PasswordIn
    output = Done
    changed: User

    def authorize(self, ctx: Context, data: PasswordIn) -> None:
        ctx.signed_in()

    def execute(self, ctx: Context, data: PasswordIn) -> Done:
        user = own_row(ctx)
        if not user.check_password(data.current_password):
            raise OperationError(400, "wrong_password", WRONG_PASSWORD)
        user.set_password(data.new_password)
        user.save(update_fields=["password", "updated_at"])
        with scoped(audit_scope()):
            record(
                action="password_change",
                module="auth",
                object_type="users",
                object_id=user.pk,
                summary="Changed own password",
                after={"by_admin": False},
            )
        self.changed = user
        return Done()

    def after_save(self, ctx: Context, data: PasswordIn, result: Done) -> None:
        # The new password changes the session hash, which ends every other session of this
        # user (ADR 0010); this one gets the new hash and stays signed in.
        update_session_auth_hash(ctx.http_request(), self.changed)
