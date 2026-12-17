"""Client users, managed by platform staff (permissions.md, "Client users").

Today any signed-in org user could call these routes and submit any role (permissions.md FIX,
security finding S7); here only staff with the users.* grant may, and the role list is closed.
Creates, updates and deletes by Admin and Admin User wait for Super Admin approval
(approvals.holds), each held after the checks today's route runs first. Resending an invite
applies directly for anyone holding users.update (ADR 0019). New users are invited (ADR 0010),
never mailed a password.
"""

import secrets
import string
from typing import Annotated
from uuid import UUID

from django.utils import timezone
from pydantic import AfterValidator

from accounts import mail
from accounts.fields import Designation, Email, Mobile, UserName, invalid
from accounts.invitations import invite
from accounts.models import AccountStatus, ClientRole, User
from accounts.principal import StaffContext
from approvals.holds import hold
from audit.writer import record
from core.schema import Schema
from operations.core import Context, Operation, OperationError
from operations.registry import register
from orgs.models import Organization, Plan
from tenancy.scope import current, scoped

ORG_NOT_FOUND = OperationError(404, "not_found", "Organization not found")
USER_NOT_FOUND = OperationError(404, "not_found", "User not found.")
PLAN_USER_LIMIT: dict[str, int] = {Plan.PREMIUM: 20, Plan.PRO: 10, Plan.BASIC: 5}
# Offered by the staff user form (permissions.md, "Data").
STAFF_FORM_ROLES = (ClientRole.ORG_ADMIN, ClientRole.OWNER, ClientRole.MANAGER)
ROLE_LABELS = dict(ClientRole.choices)


def _role(value: str) -> str:
    if value == "":
        raise invalid("Role is required.")
    if value not in STAFF_FORM_ROLES:
        raise invalid("Invalid role specified.")
    return value


Role = Annotated[str, AfterValidator(_role)]


def staff_writer(ctx: Context, grant: str) -> StaffContext:
    return ctx.signed_in().require_staff(grant)


def user_limit(org: Organization) -> int | None:
    """The org's own limit when set (0 included), else the plan's; None or 0 means no limit."""
    if org.user_limit is not None:
        return org.user_limit
    return PLAN_USER_LIMIT.get(org.subscription)


def at_user_limit(org: Organization) -> bool:
    limit = user_limit(org)
    if not limit:
        return False
    return User.objects.filter(org_id=org.pk, is_deleted=False).count() >= limit


def deleted_email(email: str) -> str:
    """Frees the address for a new account, as today: five random characters in front."""
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(5)) + email


def client_user(user_id: UUID) -> User:
    """An undeleted client user of any org. Run in platform scope."""
    user = User.objects.filter(pk=user_id, is_deleted=False, org__isnull=False).first()
    if user is None:
        raise USER_NOT_FOUND
    return user


class UserRef(Schema):
    id: UUID


class NewUser(Schema):
    # None for a dry run: the row it would create was rolled back.
    id: UUID | None
    # False when the invitation could not be sent, None for a dry run; the user stays created.
    mail_sent: bool | None


class Done(Schema):
    ok: bool = True


class UserCreateIn(Schema):
    org_id: UUID
    name: UserName
    email: Email
    mobile: Mobile
    designation: Designation
    role: Role


@register
class CreateUser(Operation[UserCreateIn, NewUser]):
    name = "users.create"
    input = UserCreateIn
    output = NewUser
    may_hold = True

    def authorize(self, ctx: Context, data: UserCreateIn) -> None:
        staff_writer(ctx, "users.create")

    def execute(self, ctx: Context, data: UserCreateIn) -> NewUser:
        with scoped(current().platform()):
            org = Organization.objects.filter(pk=data.org_id, is_deleted=False).first()
            if org is None:
                raise ORG_NOT_FOUND
            if User.objects.filter(email__iexact=data.email).exists():
                raise OperationError(
                    409, "email_taken", "A user with this email address already exists."
                )
        with scoped(current().acting_in(org.pk)):
            # Locked until the save ends, like the org admin's add, so the two can't both pass
            # the user limit. (Row security lets only the acting scope lock the row.)
            org = Organization.objects.select_for_update(no_key=True).get(pk=org.pk)
            if (
                data.role == ClientRole.ORG_ADMIN
                and User.objects.filter(
                    org_id=org.pk, role=ClientRole.ORG_ADMIN, is_deleted=False
                ).exists()
            ):
                raise OperationError(
                    409,
                    "org_admin_exists",
                    "An organization admin already exists for this organization.",
                )
            if at_user_limit(org):
                raise OperationError(400, "user_limit", "Please upgrade to add more.")
            # After the email, org admin and limit checks, as today (user/insert/route.tsx:102).
            hold(ctx, "user.insert", data, org_id=org.pk)
            user = User(
                org=org,
                name=data.name,
                email=data.email,
                mobile=data.mobile,
                designation=data.designation,
                role=data.role,
                status=AccountStatus.INVITED,
            )
            user.set_unusable_password()
            user.save()
            record(
                action="create",
                module="org_users",
                object_type="users",
                object_id=user.pk,
                summary=f"Added user {user.name} ({ROLE_LABELS[user.role]})",
                after={
                    "name": user.name,
                    "email": user.email,
                    "role": user.role,
                    "designation": user.designation,
                    "mobile": user.mobile,
                    "is_active": True,
                },
            )
            invitation = invite(user)
        return NewUser(
            id=None if ctx.dry_run else user.pk, mail_sent=mail.send_now(ctx, invitation)
        )


class UserUpdateIn(Schema):
    id: UUID
    is_active: bool
    role: Role


@register
class UpdateUser(Operation[UserUpdateIn, Done]):
    """Status and role. An org always keeps one active org admin; making someone else org
    admin turns the current one into a manager in the same save (permissions.md KEEP)."""

    name = "users.update"
    input = UserUpdateIn
    output = Done
    may_hold = True

    def authorize(self, ctx: Context, data: UserUpdateIn) -> None:
        staff_writer(ctx, "users.update")

    def execute(self, ctx: Context, data: UserUpdateIn) -> Done:
        with scoped(current().platform()):
            user = client_user(data.id)
        was_org_admin = user.role == ClientRole.ORG_ADMIN
        if was_org_admin and (data.role != ClientRole.ORG_ADMIN or not data.is_active):
            raise OperationError(
                409,
                "only_org_admin",
                "This user is the organization's only org admin."
                " Make another user org admin first.",
            )
        if data.role == ClientRole.ORG_ADMIN and not data.is_active:
            raise OperationError(409, "org_admin_inactive", "An org admin must be active.")
        # After the org admin checks, as today (user/update/route.tsx:62).
        hold(ctx, "user.update", data, target_id=user.pk)
        with scoped(current().acting_in(user.org_id)):
            previous = (
                User.objects.filter(
                    org_id=user.org_id, role=ClientRole.ORG_ADMIN, is_deleted=False
                ).first()
                if data.role == ClientRole.ORG_ADMIN and not was_org_admin
                else None
            )
            before = {"role": user.role, "is_active": user.is_active}
            user.role = data.role
            user.is_active = data.is_active
            user.save(update_fields=["role", "is_active", "updated_at"])
            record(
                action="update",
                module="org_users",
                object_type="users",
                object_id=user.pk,
                summary=f"Updated user {user.name}",
                before=before,
                after={"role": user.role, "is_active": user.is_active},
            )
            if previous is not None:
                previous.role = ClientRole.MANAGER
                previous.save(update_fields=["role", "updated_at"])
                record(
                    action="update",
                    module="org_users",
                    object_type="users",
                    object_id=previous.pk,
                    summary=f"{previous.name} handed org admin to {user.name}",
                    before={"role": ClientRole.ORG_ADMIN, "is_active": previous.is_active},
                    after={"role": ClientRole.MANAGER, "is_active": previous.is_active},
                )
        return Done()


@register
class DeleteUser(Operation[UserRef, Done]):
    name = "users.delete"
    input = UserRef
    output = Done
    may_hold = True

    def authorize(self, ctx: Context, data: UserRef) -> None:
        staff_writer(ctx, "users.delete")

    def execute(self, ctx: Context, data: UserRef) -> Done:
        with scoped(current().platform()):
            user = client_user(data.id)
        if user.role == ClientRole.ORG_ADMIN:
            raise OperationError(
                409,
                "org_admin_delete",
                "Organization Admin cannot be deleted. Make another user org admin first.",
            )
        # After the org admin refusal, as today (user/delete/route.tsx:48).
        hold(ctx, "user.delete", data, target_id=user.pk)
        with scoped(current().acting_in(user.org_id)):
            before = {"name": user.name, "email": user.email, "role": user.role}
            user.email = deleted_email(user.email)
            user.is_deleted = True
            user.is_active = False
            user.deleted_at = timezone.now()
            user.deleted_by = ctx.signed_in().user.pk
            user.save(
                update_fields=[
                    "email",
                    "is_deleted",
                    "is_active",
                    "deleted_at",
                    "deleted_by",
                    "updated_at",
                ]
            )
            record(
                action="delete",
                module="org_users",
                object_type="users",
                object_id=user.pk,
                summary=f"Removed user {user.name}",
                before=before,
            )
        return Done()


@register
class ResendInvite(Operation[UserRef, Done]):
    """A new 72-hour link for an account that has not set its password (ADR 0010, rule 4).
    Never held: anyone holding users.update resends directly (ADR 0019)."""

    name = "accounts.resend_invite"
    input = UserRef
    output = Done

    def authorize(self, ctx: Context, data: UserRef) -> None:
        staff_writer(ctx, "users.update")

    def execute(self, ctx: Context, data: UserRef) -> Done:
        with scoped(current().platform()):
            user = User.objects.filter(pk=data.id, is_deleted=False).first()
        if user is None:
            raise USER_NOT_FOUND
        if user.status != AccountStatus.INVITED:
            raise OperationError(409, "already_active", "This user has already set a password.")
        # A staff-only account has no org; its entry goes to the admin log.
        scope = current().acting_in(user.org_id) if user.org_id else current().platform()
        with scoped(scope):
            invitation = invite(user)
            record(
                action="invite_resent",
                module="org_users" if user.org_id else "platform_users",
                object_type="users",
                object_id=user.pk,
                summary=f"Resent the invitation to {user.name}",
            )
        # Sending is all a resend does, so a failure undoes it and the earlier link still works.
        if mail.send_now(ctx, invitation) is False:
            raise OperationError(502, "mail_failed", "Failed to send the invitation email.")
        return Done()
