"""Accepting an invitation (ADR 0010): the invited person sets a password from the mailed link.

The person is not signed in afterwards; they sign in with the new password.
"""

from pydantic import ValidationInfo, field_validator

from accounts.fields import NewPassword, invalid
from accounts.links import find, revoke_all
from accounts.models import AccountStatus, OneTimeLinkPurpose, User
from audit.writer import actor_scope, record
from core.schema import Schema
from operations.core import Context, Operation, OperationError
from operations.registry import register
from tenancy.scope import current, scoped

LINK_EXPIRED = OperationError(
    400,
    "link_expired",
    "This invitation link has expired or has already been used."
    " Please ask your administrator for a new one.",
)


def invited_user(token: str) -> User | None:
    """The account an unused, unexpired invite link belongs to. Run under the auth scope."""
    link = find(token, OneTimeLinkPurpose.INVITE) if token else None
    if link is None or link.user.is_deleted:
        return None
    return link.user


class AcceptIn(Schema):
    token: str
    password: NewPassword
    confirm_password: str

    @field_validator("confirm_password")
    @classmethod
    def _matches(cls, value: str, info: ValidationInfo) -> str:
        if value == "":
            raise invalid("Please confirm your new password.")
        # When the password itself failed, its own error is the one to show.
        if "password" in info.data and value != info.data["password"]:
            raise invalid("Passwords do not match.")
        return value


class Done(Schema):
    ok: bool = True


@register
class AcceptInvitation(Operation[AcceptIn, Done]):
    name = "accounts.accept_invitation"
    input = AcceptIn
    output = Done
    auth = "public"

    def authorize(self, ctx: Context, data: AcceptIn) -> None:
        """Anyone holding a valid link; the link is checked in execute."""

    def execute(self, ctx: Context, data: AcceptIn) -> Done:
        # Nobody is signed in, so the link and its account are found under the auth scope.
        with scoped(current().for_auth()):
            user = invited_user(data.token)
            if user is None:
                raise LINK_EXPIRED
            user.set_password(data.password)
            user.status = AccountStatus.ACTIVE
            user.save(update_fields=["password", "status", "updated_at"])
            revoke_all(user)
            with scoped(actor_scope(current(), user)):
                record(
                    action="invitation_accepted",
                    module="auth",
                    object_type="users",
                    object_id=user.pk,
                    summary="Accepted the invitation and set a password",
                )
        return Done()
