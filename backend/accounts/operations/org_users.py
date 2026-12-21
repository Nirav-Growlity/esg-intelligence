"""The org admin's own users screen (permissions.md, "Org users"; build-plan M2).

Only the org admin adds, edits and removes users of their org, and only managers and owners.
Each user needs at least one site, and today's routes never check that the sites belong to
the org (permissions.md FIX); here they must. New users are invited (ADR 0010).
Removing a user goes through today's shared delete route, which any org member could call
(permissions.md FIX, security finding S7); here only the org admin may.
"""

import re
from typing import Annotated
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.utils import timezone
from pydantic import AfterValidator, ConfigDict

from accounts import mail
from accounts.fields import invalid
from accounts.invitations import invite
from accounts.models import AccountStatus, ClientRole, User
from accounts.operations.users import ROLE_LABELS, USER_NOT_FOUND, at_user_limit, deleted_email
from audit.writer import record
from core.schema import Schema
from operations.core import Context, Operation, OperationError
from operations.registry import register
from orgs.models import Organization
from sites.models import Site, SiteAssignment, SiteStatus
from tenancy.scope import current, scoped

UNAUTHORIZED = "Unauthorized"
NEEDS_A_SITE = "At least one site must be assigned to the user."
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MOBILE = re.compile(r"^[0-9]{10}$")
ORG_USER_ROLES = (ClientRole.MANAGER, ClientRole.OWNER)


# The org user form's rules and messages (src/components/org-users/Validation.tsx); today's
# server checks none of them.
def _name(value: str) -> str:
    if value == "":
        raise invalid("Required")
    if len(value) < 2:
        raise invalid("Name is too short!")
    if len(value) > 50:
        raise invalid("Name is too long!")
    return value


def _email(value: str) -> str:
    value = value.strip().lower()
    if value == "":
        raise invalid("Required")
    if not EMAIL.match(value):
        raise invalid("Invalid email")
    return value


def _mobile(value: str) -> str:
    if value == "":
        raise invalid("Required")
    if not MOBILE.match(value):
        raise invalid("Mobile number must be 10 digits")
    return value


def _designation(value: str) -> str:
    if value == "":
        raise invalid("Required")
    # The column's length; the form's hint says 3 to 50 characters.
    if len(value) > 50:
        raise invalid("Designation must not exceed 50 characters")
    return value


def _role(value: str) -> str:
    if value not in ORG_USER_ROLES:
        raise invalid("Invalid role specified.")
    return value


def _sites(value: list[UUID] | None) -> list[UUID] | None:
    if value is not None and not value:
        raise invalid(NEEDS_A_SITE)
    return None if value is None else list(dict.fromkeys(value))


Sites = Annotated[list[UUID] | None, AfterValidator(_sites)]


EMAIL_TAKEN = OperationError(409, "email_taken", "A user with this email address already exists.")


def org_admin_org(ctx: Context) -> UUID:
    user = ctx.signed_in().user
    if user.role != ClientRole.ORG_ADMIN or user.org_id is None:
        raise PermissionDenied(UNAUTHORIZED)
    return user.org_id


def org_sites(org_id: UUID, site_ids: list[UUID]) -> list[Site]:
    """The org's own live or locked sites, in the order given; anything else is refused."""
    found = {
        site.pk: site
        for site in Site.objects.filter(
            org_id=org_id, pk__in=site_ids, status__in=(SiteStatus.LIVE, SiteStatus.LOCKED)
        )
    }
    if len(found) != len(site_ids):
        raise OperationError(422, "invalid_sites", "Select sites of your organization.")
    return [found[pk] for pk in site_ids]


def assign(user: User, sites: list[Site]) -> None:
    SiteAssignment.objects.bulk_create(
        SiteAssignment(org_id=user.org_id, user=user, site=site) for site in sites
    )


def assigned(user: User) -> list[str]:
    return sorted(
        str(pk)
        for pk in SiteAssignment.objects.filter(user_id=user.pk).values_list("site_id", flat=True)
    )


def email_taken(email: str) -> bool:
    # Users of other orgs are invisible in the org's scope; this narrow check needs them.
    with scoped(current().platform(current().org_id)):
        return User.objects.filter(email__iexact=email).exists()


def org_user(org_id: UUID, user_id: UUID) -> User:
    user = User.objects.filter(pk=user_id, org_id=org_id, is_deleted=False).first()
    if user is None:
        raise USER_NOT_FOUND
    return user


class OrgUserCreateIn(Schema):
    model_config = ConfigDict(validate_default=True)

    name: Annotated[str, AfterValidator(_name)] = ""
    email: Annotated[str, AfterValidator(_email)] = ""
    mobile: Annotated[str, AfterValidator(_mobile)] = ""
    designation: Annotated[str, AfterValidator(_designation)] = ""
    role: Annotated[str, AfterValidator(_role)] = ""
    site_ids: Sites = []  # noqa: RUF012


class NewUser(Schema):
    # None for a dry run: the row it would create was rolled back.
    id: UUID | None
    # False when the invitation could not be sent, None for a dry run; the user stays created.
    mail_sent: bool | None


class Done(Schema):
    ok: bool = True


@register
class CreateOrgUser(Operation[OrgUserCreateIn, NewUser]):
    """Today an existing email answers success and creates nothing, a reply that says the
    user was added when nothing was saved; here it is refused with 409, like the staff form
    (permissions.md DECIDE; AGENTS.md exception 2)."""

    name = "org_users.create"
    input = OrgUserCreateIn
    output = NewUser

    def authorize(self, ctx: Context, data: OrgUserCreateIn) -> None:
        self.org_id = org_admin_org(ctx)

    def execute(self, ctx: Context, data: OrgUserCreateIn) -> NewUser:
        if email_taken(data.email):
            raise EMAIL_TAKEN
        # Locked until the save ends, so two adds can't both pass the user limit.
        org = Organization.objects.select_for_update(no_key=True).get(pk=self.org_id)
        if at_user_limit(org):
            raise OperationError(400, "user_limit", "Please upgrade to add more.")
        sites = org_sites(org.pk, data.site_ids or [])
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
        try:
            # A savepoint, so an add racing another for the same email answers 409, not 500.
            with transaction.atomic():
                user.save()
        except IntegrityError as error:
            if "user_email_unique_ci" not in str(error):
                raise
            raise EMAIL_TAKEN from error
        assign(user, sites)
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
                "site_ids": assigned(user),
            },
        )
        invitation = invite(user)
        return NewUser(
            id=None if ctx.dry_run else user.pk, mail_sent=mail.send_now(ctx, invitation)
        )


class OrgUserUpdateIn(Schema):
    id: UUID
    is_active: bool
    # Left out: the sites stay as they are.
    site_ids: Sites = None


@register
class UpdateOrgUser(Operation[OrgUserUpdateIn, Done]):
    """Status and sites; never the role, never the org admin (permissions.md)."""

    name = "org_users.update"
    input = OrgUserUpdateIn
    output = Done

    def authorize(self, ctx: Context, data: OrgUserUpdateIn) -> None:
        self.org_id = org_admin_org(ctx)

    def execute(self, ctx: Context, data: OrgUserUpdateIn) -> Done:
        user = org_user(self.org_id, data.id)
        if user.role == ClientRole.ORG_ADMIN:
            raise OperationError(
                403, "org_admin_target", "Organization Admin details cannot be modified here."
            )
        before = {"is_active": user.is_active, "site_ids": assigned(user)}
        user.is_active = data.is_active
        user.save(update_fields=["is_active", "updated_at"])
        if data.site_ids is not None:
            sites = org_sites(self.org_id, data.site_ids)
            SiteAssignment.objects.filter(user_id=user.pk).delete()
            assign(user, sites)
        record(
            action="update",
            module="org_users",
            object_type="users",
            object_id=user.pk,
            summary=f"Updated user {user.name}",
            before=before,
            after={"is_active": user.is_active, "site_ids": assigned(user)},
        )
        return Done()


class OrgUserRef(Schema):
    id: UUID


@register
class DeleteOrgUser(Operation[OrgUserRef, Done]):
    """Soft delete, as the shared delete does today: the email is freed with five random
    characters in front and the user can no longer sign in."""

    name = "org_users.delete"
    input = OrgUserRef
    output = Done

    def authorize(self, ctx: Context, data: OrgUserRef) -> None:
        self.org_id = org_admin_org(ctx)

    def execute(self, ctx: Context, data: OrgUserRef) -> Done:
        user = org_user(self.org_id, data.id)
        if user.role == ClientRole.ORG_ADMIN:
            raise OperationError(
                409,
                "org_admin_delete",
                "Organization Admin cannot be deleted. Make another user org admin first.",
            )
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
