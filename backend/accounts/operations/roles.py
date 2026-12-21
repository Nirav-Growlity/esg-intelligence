"""Platform users and their access (permissions.md, "Platform users (role management)").

Rejections answer 400 with the message today's form shows, not a field error, because the
form submits them as one request and shows one toast.
"""

from typing import Any, Literal
from uuid import UUID

from django.conf import settings
from django.utils import timezone
from pydantic import Field

from accounts import mail
from accounts.fields import EMAIL
from accounts.invitations import invite
from accounts.links import revoke_all
from accounts.models import AccountStatus, PlatformRole, User
from accounts.operations.users import deleted_email
from accounts.principal import StaffContext
from accounts.staff import KNOWN, STAFF_PERMISSIONS, clean
from audit.writer import record
from core.schema import Schema
from operations.core import Context, Operation, OperationError
from operations.registry import register
from tenancy.scope import Scope, current, scoped

MANAGE = "role_management.manage"
# The "Growlity staff" criterion, as today (permissions.md DECIDE).
STAFF_EMAIL_MARK = "growlity"
EDITABLE_ACCESS = (PlatformRole.ADMIN, PlatformRole.ADMIN_USER)


def granted_by(staff: StaffContext, submitted: list[str]) -> list[str]:
    """Only Super Admin chooses a new person's access; anyone else's choice is dropped."""
    if not staff.is_super_admin:
        return []
    return [key for key in dict.fromkeys(submitted) if key in KNOWN]


def target_scope(user: User) -> Scope:
    """Writing a user row needs its org's scope; a staff-only row is written in platform scope."""
    return current().acting_in(user.org_id) if user.org_id else current().platform()


def platform_audit(action: str, user: User, verb: str, **snapshots: Any) -> None:
    # Admin log entries carry no org (audit.md, "Admin Logs").
    with scoped(current().platform()):
        record(
            action=action,
            module="platform_users",
            object_type="platform_users",
            object_id=user.pk,
            summary=f"{verb} platform user {user.name}",
            **snapshots,
        )


def snapshot(user: User, role: str | None) -> dict[str, Any]:
    return {"name": user.name, "email": user.email, "role": role}


def admin_user(user_id: UUID, missing: str) -> User:
    """An undeleted Admin User; Admin and Super Admin rows are read-only here. Platform scope."""
    with scoped(current().platform()):
        user = User.objects.filter(
            pk=user_id, is_deleted=False, platform_role=PlatformRole.ADMIN_USER
        ).first()
    if user is None:
        raise OperationError(404, "not_found", missing)
    return user


class PlatformUserRef(Schema):
    user_id: UUID


class Created(Schema):
    # None for a dry run of a create: the row it would create was rolled back.
    user_id: UUID | None
    role_key: str
    # False when the invitation or access mail could not be sent (the change stays saved);
    # None for a dry run.
    mail_sent: bool | None


class PlatformUserIn(Schema):
    name: str = ""
    email: str = ""
    role_key: str = ""
    permissions: list[str] = Field(default_factory=list)


@register
class CreatePlatformUser(Operation[PlatformUserIn, Created]):
    """A new Admin User, invited to set a password (ADR 0010) instead of mailed one."""

    name = "roles.create_user"
    input = PlatformUserIn
    output = Created

    def authorize(self, ctx: Context, data: PlatformUserIn) -> None:
        ctx.signed_in().require_staff(MANAGE)

    def execute(self, ctx: Context, data: PlatformUserIn) -> Created:
        staff = ctx.signed_in().require_staff(MANAGE)
        name = data.name.strip()
        email = data.email.strip().lower()
        if (
            not name
            or len(name) > 50
            or not EMAIL.match(email)
            or data.role_key != PlatformRole.ADMIN_USER
        ):
            raise OperationError(
                400, "invalid", "This form can create Admin User platform accounts only"
            )
        permissions = granted_by(staff, data.permissions)
        with scoped(current().platform()):
            if User.objects.filter(email__iexact=email).exists():
                raise OperationError(
                    409, "email_taken", "Existing platform users are read-only; use a new email"
                )
            user = User(
                name=name,
                email=email,
                platform_role=PlatformRole.ADMIN_USER,
                staff_permissions=permissions,
                staff_permissions_updated_by=ctx.signed_in().user.pk,
                status=AccountStatus.INVITED,
            )
            user.set_unusable_password()
            user.save()
            invitation = invite(user)
        platform_audit(
            "insert",
            user,
            "Added",
            after={**snapshot(user, PlatformRole.ADMIN_USER), "permissions": permissions},
        )
        return Created(
            user_id=None if ctx.dry_run else user.pk,
            role_key=PlatformRole.ADMIN_USER,
            mail_sent=mail.send_now(ctx, invitation),
        )


class AddStaffIn(Schema):
    user_id: UUID
    role_key: str = ""
    permissions: list[str] = Field(default_factory=list)


@register
class AddStaff(Operation[AddStaffIn, Created]):
    """Gives a Growlity employee who already has an account Admin User access; their password
    and any organization login stay as they are."""

    name = "roles.add_staff"
    input = AddStaffIn
    output = Created

    def authorize(self, ctx: Context, data: AddStaffIn) -> None:
        ctx.signed_in().require_staff(MANAGE)

    def execute(self, ctx: Context, data: AddStaffIn) -> Created:
        staff = ctx.signed_in().require_staff(MANAGE)
        if data.role_key != PlatformRole.ADMIN_USER:
            raise OperationError(
                400, "invalid", "Pick a Growlity staff member to add as Admin User"
            )
        with scoped(current().platform()):
            user = User.objects.filter(
                pk=data.user_id,
                email__icontains=STAFF_EMAIL_MARK,
                is_active=True,
                is_deleted=False,
            ).first()
        if user is None:
            raise OperationError(404, "not_found", "Growlity staff member not found")
        if user.platform_role:
            raise OperationError(409, "has_role", "This person already has a Growlity role")
        permissions = granted_by(staff, data.permissions)
        with scoped(target_scope(user)):
            user.platform_role = PlatformRole.ADMIN_USER
            user.staff_permissions = permissions
            user.staff_permissions_updated_by = ctx.signed_in().user.pk
            user.save(
                update_fields=[
                    "platform_role",
                    "staff_permissions",
                    "staff_permissions_updated_by",
                    "updated_at",
                ]
            )
        platform_audit(
            "insert",
            user,
            "Added",
            after={**snapshot(user, PlatformRole.ADMIN_USER), "permissions": permissions},
        )
        access_mail = mail.compose("admin_access", user.email, url=f"{settings.APP_URL}/login")
        return Created(
            user_id=user.pk,
            role_key=PlatformRole.ADMIN_USER,
            mail_sent=mail.send_now(ctx, access_mail),
        )


class RenameIn(Schema):
    user_id: UUID
    name: str = ""


class Done(Schema):
    ok: bool = True


@register
class RenamePlatformUser(Operation[RenameIn, Done]):
    name = "roles.rename"
    input = RenameIn
    output = Done

    def authorize(self, ctx: Context, data: RenameIn) -> None:
        ctx.signed_in().require_staff(MANAGE)

    def execute(self, ctx: Context, data: RenameIn) -> Done:
        user = admin_user(data.user_id, "Only platform Admin User accounts can be edited")
        name = data.name.strip()
        # The column holds 50; today a longer name fails the save with a server error.
        if not name or len(name) > 50:
            raise OperationError(400, "invalid", "A valid name is required")
        before = snapshot(user, user.platform_role)
        with scoped(target_scope(user)):
            user.name = name
            user.save(update_fields=["name", "updated_at"])
        platform_audit(
            "update", user, "Updated", before=before, after=snapshot(user, user.platform_role)
        )
        return Done()


class Removed(Schema):
    # access_removed: the person keeps their organization login; deleted: the account is gone.
    outcome: Literal["access_removed", "deleted"]


@register
class RemovePlatformUser(Operation[PlatformUserRef, Removed]):
    name = "roles.remove"
    input = PlatformUserRef
    output = Removed

    def authorize(self, ctx: Context, data: PlatformUserRef) -> None:
        ctx.signed_in().require_staff(MANAGE)

    def execute(self, ctx: Context, data: PlatformUserRef) -> Removed:
        user = admin_user(data.user_id, "Only platform Admin User accounts can be deleted")
        before = snapshot(user, user.platform_role)
        with scoped(target_scope(user)):
            user.platform_role = ""
            user.staff_permissions = []
            if user.org_id:
                user.save(update_fields=["platform_role", "staff_permissions", "updated_at"])
            else:
                user.email = deleted_email(user.email)
                user.is_deleted = True
                user.is_active = False
                user.deleted_at = timezone.now()
                user.deleted_by = ctx.signed_in().user.pk
                user.save()
                revoke_all(user)
        if user.org_id:
            platform_audit("update", user, "Updated", before=before, after=snapshot(user, None))
            return Removed(outcome="access_removed")
        platform_audit("delete", user, "Removed", before=before)
        return Removed(outcome="deleted")


class PermissionsIn(Schema):
    user_id: UUID
    permissions: Any = None


class PermissionsOut(Schema):
    user_id: UUID
    permissions: list[str]


def _as_keys(permissions: list[str]) -> dict[str, bool]:
    return dict.fromkeys(permissions, True)


@register
class SetPermissions(Operation[PermissionsIn, PermissionsOut]):
    """Replaces an Admin's or Admin User's grants; they apply on that person's next request."""

    name = "roles.set_permissions"
    input = PermissionsIn
    output = PermissionsOut

    def authorize(self, ctx: Context, data: PermissionsIn) -> None:
        ctx.signed_in().require_super_admin("Only Super Admin can change a person's access")

    def execute(self, ctx: Context, data: PermissionsIn) -> PermissionsOut:
        submitted = data.permissions
        if not isinstance(submitted, list) or not all(
            isinstance(key, str) and key in KNOWN for key in submitted
        ):
            raise OperationError(400, "invalid", "Invalid permission list")
        permissions = list(dict.fromkeys(submitted))
        with scoped(current().platform()):
            user = User.objects.filter(
                pk=data.user_id, is_deleted=False, platform_role__in=EDITABLE_ACCESS
            ).first()
        if user is None:
            raise OperationError(404, "not_found", "Only Admin and Admin User access can be edited")
        before = [key for key in STAFF_PERMISSIONS if key in clean(user.staff_permissions)]
        granted = [key for key in permissions if key not in before]
        removed = [key for key in before if key not in permissions]
        with scoped(target_scope(user)):
            user.staff_permissions = permissions
            user.staff_permissions_updated_by = ctx.signed_in().user.pk
            user.save(
                update_fields=["staff_permissions", "staff_permissions_updated_by", "updated_at"]
            )
        parts = [
            f"Granted {', '.join(granted)}" if granted else "",
            f"removed {', '.join(removed)}" if removed else "",
        ]
        # Today an unchanged list reads " for {name}"; nothing is logged for it here (audit O1).
        with scoped(current().platform()):
            record(
                action="update",
                module="roles",
                object_type="admin_user_permissions",
                object_id=user.pk,
                summary=" · ".join(part for part in parts if part) + f" for {user.name}",
                before=_as_keys(before),
                after=_as_keys(permissions),
            )
        return PermissionsOut(user_id=user.pk, permissions=permissions)
