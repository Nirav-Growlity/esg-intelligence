"""Organization writes (organizations.md, "Operations"). Reads are in orgs/api.py.

Staff act on an org they don't belong to: after the permission check, every write runs under
`acting_in(org)`, so row-level security sees the target org and the audit row is filed there.
Updates and deletes by staff other than Super Admin wait for approval (approvals.holds).
"""

import json
import secrets
import string
import uuid
from collections.abc import Callable
from datetime import datetime, time
from typing import Annotated, Any, Final
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import EmailMultiAlternatives
from django.core.validators import URLValidator
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from ninja.errors import ValidationError
from pydantic import AfterValidator, BeforeValidator, ConfigDict, Field, ValidationInfo
from pydantic.alias_generators import to_camel
from pydantic_core import PydanticCustomError

from accounts import mail
from accounts.fields import EMAIL, invalid, length
from accounts.invitations import invite
from accounts.models import AccountStatus, ClientRole, User
from accounts.principal import Principal
from approvals.holds import hold, must_hold
from approvals.maker_checker import set_maker_checker
from audit.writer import record
from core.schema import Schema
from geo.fields import CountryCode, StateCode
from notifications import producers
from operations.core import Context, FileIn, Operation, OperationError
from operations.registry import register
from orgs import classification, features, logo
from orgs.models import MeasurementYear, Organization, Plan, Scope3Method
from sites.models import Site, SiteStatus
from tenancy.scope import current, scoped

NOT_AUTHORIZED = "You are not authorized to update this organization."
NOT_FOUND = OperationError(404, "not_found", "Organization not found.")
EMAIL_TAKEN = OperationError(
    409, "user_already_exists", "A user with this email address already exists."
)
CLASSIFICATION_FIXED: Final = (
    "Your sector, sub-sector and industry already follow the ISIC list and can no longer be "
    "changed here. Contact Growlity to correct them."
)
DEFAULT_LIMITS: dict[str, int] = {"premium": 20, "pro": 10, "basic": 5}
AUDIT_FIELDS = (
    "org_code",
    "company_name",
    "address",
    "country",
    "state",
    "city",
    "zip_code",
    "website",
    "expiry_date",
    "about",
    "company_image",
    "measurement_year",
    "sector",
    "sub_sector",
    "industry",
    "employee",
    "access",
    "subscription",
    "site_limit",
    "user_limit",
    "scope_3_selection",
    "maker_checker_enabled",
)


# Field rules with the form's messages (organizations.md, "Data"; Validation.tsx).


def _required(message: str) -> Callable[[str], str]:
    def check(value: str) -> str:
        if value == "":
            raise invalid(message)
        return value

    return check


def _one_of(choices: list[str], *, required: str, wrong: str) -> Callable[[str], str]:
    def check(value: str) -> str:
        if value == "":
            raise invalid(required)
        if value not in choices:
            raise invalid(wrong)
        return value

    return check


def _website(value: str) -> str:
    if value == "":
        raise invalid("Website is required")
    try:
        URLValidator()(value)
    except DjangoValidationError:
        raise invalid("Invalid website URL") from None
    return value


def _sector(value: str) -> str:
    if value == "":
        raise invalid("Sector is required")
    found = classification.resolve(value).sector
    if found is None:
        raise invalid("Select a supported sector")
    return found.value


def _sub_sector(value: str, info: ValidationInfo) -> str:
    if value == "":
        raise invalid("Sub Sector is required")
    found = classification.resolve(info.data.get("sector", ""), value).sub_sector
    if found is None:
        raise invalid("Select a supported sub sector belonging to the selected sector")
    return found.name


def _blank_is_none(value: Any) -> Any:
    return None if value == "" else value


def _at_least_one(message: str) -> Callable[[int | None], int | None]:
    def check(value: int | None) -> int | None:
        if value is not None and value < 1:
            raise invalid(message)
        return value

    return check


def _expiry(value: Any) -> datetime:
    if value is None or value == "":
        raise invalid("Expiry date is required")
    if isinstance(value, datetime):
        parsed: datetime | None = value
    else:
        text = str(value)
        try:
            parsed = parse_datetime(text)
            if parsed is None and (day := parse_date(text)) is not None:
                parsed = datetime.combine(day, time.min)
        except ValueError:
            parsed = None
    if parsed is None:
        raise invalid("Invalid expiry date")
    return timezone.make_aware(parsed) if timezone.is_naive(parsed) else parsed


def _admin_email(value: str) -> str:
    value = value.strip().lower()
    if value == "":
        raise invalid("Admin email is required")
    if not EMAIL.match(value):
        raise invalid("Invalid email address")
    return value


OrgCode = Annotated[
    str,
    AfterValidator(
        length(
            5,
            25,
            required="Organization code is required",
            too_short="Organization code must be at least 5 characters",
            too_long="Organization code must not exceed 25 characters",
        )
    ),
]
CompanyName = Annotated[
    str,
    AfterValidator(
        length(
            3,
            50,
            required="Company name is required",
            too_short="Company name must be at least 3 characters",
            too_long="Company name must not exceed 50 characters",
        )
    ),
]
Address = Annotated[
    str,
    AfterValidator(
        length(
            10,
            100,
            required="Address is required",
            too_short="Address must be at least 10 characters",
            too_long="Address must not exceed 100 characters",
        )
    ),
]
City = Annotated[
    str,
    AfterValidator(
        length(
            3,
            50,
            required="City is required",
            too_short="City must be at least 3 characters",
            too_long="City must not exceed 50 characters",
        )
    ),
]
Website = Annotated[str, AfterValidator(_website)]
# FIX: one rule for measurement year everywhere (organizations.md, edge case 4).
MeasurementYearField = Annotated[
    str,
    AfterValidator(
        _one_of(
            MeasurementYear.values,
            required="Measurement year is required",
            wrong="Choose Calendar Year or Financial Year",
        )
    ),
]
Scope3 = Annotated[
    str,
    AfterValidator(
        _one_of(
            Scope3Method.values,
            required="Scope 3 selection is required",
            wrong="Please select a valid Scope 3 option",
        )
    ),
]
SiteLimit = Annotated[
    int | None,
    BeforeValidator(_blank_is_none),
    AfterValidator(_at_least_one("Site limit must be at least 1")),
]
UserLimit = Annotated[
    int | None,
    BeforeValidator(_blank_is_none),
    AfterValidator(_at_least_one("User limit must be at least 1")),
]
Expiry = Annotated[datetime, BeforeValidator(_expiry)]
_subscription = _one_of(
    Plan.values, required="Subscription is required", wrong="Subscription is required"
)
_admin_name = length(
    3,
    50,
    required="Admin name is required",
    too_short="Name must be at least 3 characters",
    too_long="Name must not exceed 50 characters",
)
_admin_mobile = length(
    10,
    10,
    required="Admin mobile is required",
    too_short="Mobile number must be 10 digits",
    too_long="Mobile number must be 10 digits",
)
_admin_designation = length(
    3,
    25,
    required="Admin designation is required",
    too_short="Designation must be at least 3 characters",
    too_long="Designation must not exceed 25 characters",
)
Subscription = Annotated[str, AfterValidator(_subscription)]
AdminName = Annotated[str, AfterValidator(_admin_name)]
AdminEmail = Annotated[str, AfterValidator(_admin_email)]
AdminMobile = Annotated[str, AfterValidator(_admin_mobile)]
AdminDesignation = Annotated[str, AfterValidator(_admin_designation)]


class FormSchema(Schema):
    # A field the client leaves out gets the same message as an empty one.
    model_config = ConfigDict(validate_default=True)


class ProfileIn(FormSchema):
    company_name: CompanyName = ""
    address: Address = ""
    # ISO codes (ADR 0012).
    country: CountryCode = ""
    state: StateCode = ""
    city: City = ""
    zip_code: Annotated[str, AfterValidator(_required("Zip Code is required"))] = ""
    website: Website = ""
    # Saved by name; an older name is mapped onto the ISIC list first.
    sector: Annotated[str, AfterValidator(_sector)] = ""
    # Checked against `sector`, so it stays after it.
    sub_sector: Annotated[str, AfterValidator(_sub_sector)] = ""
    industry: Annotated[str, AfterValidator(_required("Industry is required"))] = ""
    employee: Annotated[str, AfterValidator(_required("Employees is required"))] = ""
    about: str = ""
    site_limit: SiteLimit = None
    user_limit: UserLimit = None
    expiry_date: Expiry = ""  # type: ignore[assignment]
    measurement_year: MeasurementYearField = ""
    scope_3_selection: Scope3 = ""
    maker_checker_enabled: bool | None = None
    # A matrix object, or the same as JSON text (the multipart form sends text).
    feature_access: Any = None


class OrgCreateIn(ProfileIn):
    org_code: OrgCode = ""
    logo: FileIn | None = None
    subscription: Subscription = ""
    admin_name: AdminName = ""
    admin_email: AdminEmail = ""
    admin_mobile: AdminMobile = ""
    admin_designation: AdminDesignation = ""


class OrgUpdateIn(ProfileIn):
    id: UUID | None = None
    org_id: UUID | None = None
    # Immutable; when sent it must match the stored code.
    org_code: str | None = None
    # Checked only when admin details are given, as today (Validation.tsx, the update schema).
    subscription: str | None = None
    admin_name: str | None = None
    admin_email: str | None = None
    admin_mobile: str | None = None
    admin_designation: str | None = None
    logo: FileIn | None = None
    remove_company_image: bool = False


class CreatedOut(Schema):
    # None for a dry run: the id would name a row that was rolled back.
    id: UUID | None
    # False when the admin's invitation could not be sent (the organization stays created);
    # None for a dry run.
    mail_sent: bool | None


class Done(Schema):
    ok: bool = True


LOGO_AND_REMOVAL: Final = "Choose either a replacement logo or removal, not both."
FOREIGN_LOGO: Final = (
    "The saved logo does not belong to this organization's storage scope. Please contact support."
)


def logo_error(status: int, code: str, message: str) -> OperationError:
    return OperationError(status, code, message, errors=[{"field": "logo", "message": message}])


def checked_logo(upload: FileIn) -> logo.CheckedLogo:
    try:
        return logo.check(upload.name, upload.content_type, upload.content)
    except logo.LogoRejected as issue:
        raise logo_error(400, issue.code, issue.message) from None


# Shared steps.


def _has_value(value: Any) -> bool:
    return value is not None and value != ""


def _field_errors(checks: list[tuple[str, Callable[[str], str], str | None]]) -> dict[str, str]:
    errors: dict[str, str] = {}
    for field, check, value in checks:
        try:
            check(value or "")
        except PydanticCustomError as error:
            errors[field] = error.message()
    return errors


def _raise_field_errors(errors: dict[str, str]) -> None:
    if errors:
        raise ValidationError(
            [{"loc": ("body", "payload", to_camel(f)), "msg": m} for f, m in errors.items()]
        )


def snapshot(org: Organization) -> dict[str, Any]:
    values = {field: getattr(org, field) for field in AUDIT_FIELDS}
    values["expiry_date"] = org.expiry_date.isoformat() if org.expiry_date else None
    return values


def humanize(field: str) -> str:
    words = field.replace("-", " ").replace("_", " ").strip().lower()
    return words[:1].upper() + words[1:]


def audit_org(
    action: str, org: Organization, before: dict[str, Any] | None, after: dict[str, Any] | None
) -> None:
    verb = {"insert": "Created", "update": "Updated", "delete": "Deleted"}[action]
    summary = f"{verb} organization {org.company_name}"
    if action == "update" and before is not None and after is not None:
        changed = [humanize(f) for f in AUDIT_FIELDS if before.get(f) != after.get(f)]
        summary = " · ".join([summary, ", ".join(changed)]) if changed else summary
    record(
        action=action,
        module="organization",
        object_type="organizations",
        object_id=org.id,
        summary=summary,
        before=before,
        after=after,
    )


def _audit_features(org: Organization, before: dict[str, str], after: dict[str, str]) -> None:
    """The matrix gets its own row, with only the keys that changed: the organization row
    keeps today's fields (audit.md), and a matrix-only save is still a write to audit."""
    changed = sorted(key for key in {*before, *after} if before.get(key) != after.get(key))
    if not changed:
        return
    record(
        action="update",
        module="organization",
        object_type="feature_access",
        object_id=org.id,
        summary=f"Updated organization {org.company_name} · Feature access",
        before={key: before.get(key) for key in changed},
        after={key: after.get(key) for key in changed},
    )


def _email_taken(email: str, *, except_id: UUID | None = None) -> bool:
    with scoped(current().platform(current().org_id)):
        users = User.objects.filter(email__iexact=email)
        if except_id is not None:
            users = users.exclude(pk=except_id)
        return users.exists()


def _invite_org_admin(
    org: Organization, name: str, email: str, mobile: str, designation: str
) -> EmailMultiAlternatives:
    """The org's admin sets their own password from the invite (ADR 0010)."""
    user = User(
        org=org,
        role=ClientRole.ORG_ADMIN,
        status=AccountStatus.INVITED,
        name=name,
        email=email,
        mobile=mobile,
        designation=designation,
    )
    user.set_unusable_password()
    user.save()
    return invite(user)


def may_edit_own_org(user: User) -> bool:
    """An org admin edits their org's profile; an owner or manager may while it has none."""
    if user.org_id is None:
        return False
    return user.role == ClientRole.ORG_ADMIN or (
        user.role in (ClientRole.OWNER, ClientRole.MANAGER) and _org_admin(user.org_id) is None
    )


def _org_admin(org_id: UUID) -> User | None:
    return User.objects.filter(org_id=org_id, role=ClientRole.ORG_ADMIN, is_deleted=False).first()


def _matrix(raw: Any, *, unreadable: str, missing: str) -> dict[str, str]:
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            raise OperationError(422, "invalid_feature_access", unreadable) from None
    # Missing as JavaScript reads it: an empty object is present, and fails validation.
    if raw is None or (not raw and not isinstance(raw, dict | list)):
        raise OperationError(422, "invalid_feature_access", missing)
    try:
        return features.validate(raw)
    except features.FeatureMatrixError as error:
        raise OperationError(422, "invalid_feature_access", str(error)) from None


def _staff_matrix(
    plan: str, scope3: str, raw: Any, *, unreadable: str, missing: str
) -> dict[str, str]:
    if plan == Plan.CUSTOM:
        return _matrix(raw, unreadable=unreadable, missing=missing)
    return features.plan_presets(plan, scope3)


@register
class CreateOrganization(Operation[OrgCreateIn, CreatedOut]):
    """Applies directly for every staff role: create is never held for approval."""

    name = "orgs.create"
    input = OrgCreateIn
    output = CreatedOut
    form_file = "logo"
    max_upload_bytes = logo.MAX_BYTES

    def authorize(self, ctx: Context, data: OrgCreateIn) -> None:
        ctx.signed_in().require_staff("organizations.create")

    def execute(self, ctx: Context, data: OrgCreateIn) -> CreatedOut:
        editor = ctx.signed_in().user
        states = _staff_matrix(
            data.subscription,
            data.scope_3_selection,
            data.feature_access,
            unreadable="Feature access must be an object",
            missing="Feature access must be configured",
        )
        checked = checked_logo(data.logo) if data.logo is not None else None
        if _email_taken(data.admin_email):
            raise EMAIL_TAKEN
        default_limit = DEFAULT_LIMITS.get(data.subscription)
        key = logo.image_key(data.org_code, checked.stored.name) if checked else None
        org_id = uuid.uuid7()
        with scoped(current().acting_in(org_id)):
            org = Organization.objects.create(
                id=org_id,
                org_code=data.org_code,
                company_name=data.company_name,
                address=data.address,
                country=data.country,
                state=data.state,
                city=data.city,
                zip_code=data.zip_code,
                website=data.website,
                sector=data.sector,
                sub_sector=data.sub_sector,
                industry=data.industry,
                employee=data.employee,
                about=data.about,
                company_image=key,
                subscription=data.subscription,
                site_limit=data.site_limit if data.site_limit is not None else default_limit,
                user_limit=data.user_limit if data.user_limit is not None else default_limit,
                expiry_date=data.expiry_date,
                measurement_year=data.measurement_year,
                scope_3_selection=features.scope3_from(states, data.scope_3_selection),
                maker_checker_enabled=bool(data.maker_checker_enabled),
                access="all",
            )
            features.save(org, states, editor.pk)
            audit_org("insert", org, None, snapshot(org))
            if must_hold(ctx):
                producers.organization_created(ctx, org.pk, org.company_name, list(snapshot(org)))
            invitation = _invite_org_admin(
                org, data.admin_name, data.admin_email, data.admin_mobile, data.admin_designation
            )
        if checked is not None:
            logo.save_after_commit(checked.stored, key, previous=None, org=org, robust=True)
        return CreatedOut(
            id=None if ctx.dry_run else org.id, mail_sent=mail.send_now(ctx, invitation)
        )


def _platform_only_fields(data: OrgUpdateIn) -> bool:
    fields = (
        "subscription",
        "site_limit",
        "user_limit",
        "admin_name",
        "admin_email",
        "admin_mobile",
        "admin_designation",
        "maker_checker_enabled",
    )
    changes_logo = data.logo is not None or data.remove_company_image
    return changes_logo or any(_has_value(getattr(data, field)) for field in fields)


def _admin_details_errors(data: OrgUpdateIn) -> dict[str, str]:
    checks: list[tuple[str, Callable[[str], str], str | None]] = [
        ("admin_name", _admin_name, data.admin_name),
        ("admin_email", _admin_email, data.admin_email),
        ("admin_mobile", _admin_mobile, data.admin_mobile),
        ("admin_designation", _admin_designation, data.admin_designation),
        ("subscription", _subscription, data.subscription),
    ]
    return _field_errors(checks)


_UNCHANGED: Final = object()


@register
class UpdateOrganization(Operation[OrgUpdateIn, Done]):
    """Staff edit any org; an org admin (or owner/manager of an org without one) edits the
    profile of their own (organizations.md, "Update organization")."""

    name = "orgs.update"
    input = OrgUpdateIn
    output = Done
    may_hold = True
    form_file = "logo"
    max_upload_bytes = logo.MAX_BYTES

    def authorize(self, ctx: Context, data: OrgUpdateIn) -> None:
        principal = ctx.signed_in()
        # Login as never edits the org, not even for Super Admin.
        if principal.is_impersonating:
            raise PermissionDenied(NOT_AUTHORIZED)
        if principal.staff is not None:
            principal.require_staff("organizations.update")
        if data.logo is not None and data.remove_company_image:
            raise logo_error(400, "invalid_logo", LOGO_AND_REMOVAL)
        if principal.staff is None and "feature_access" in data.model_fields_set:
            raise PermissionDenied("You are not authorized to update organization feature access.")

    def execute(self, ctx: Context, data: OrgUpdateIn) -> Done:
        principal = ctx.signed_in()
        target = self._target(principal, data)
        scope = current().acting_in(target) if principal.staff else current()
        with scoped(scope):
            org = Organization.objects.filter(pk=target, is_deleted=False).first()
            if org is None:
                raise NOT_FOUND
            if data.org_code is not None and data.org_code != org.org_code:
                raise PermissionDenied(
                    "The organization code does not match the selected organization."
                )
            with_admin = bool(data.admin_name) or bool(data.admin_email)
            if with_admin:
                _raise_field_errors(_admin_details_errors(data))
            if principal.staff is not None:
                return self._staff_update(ctx, org, data, with_admin=with_admin)
            return self._own_update(org, data)

    def _target(self, principal: Principal, data: OrgUpdateIn) -> UUID:
        if principal.staff is not None:
            if data.id is None:
                raise OperationError(422, "invalid_org_id", "A valid organization ID is required.")
            if data.org_id is not None and data.org_id != data.id:
                raise PermissionDenied(
                    "The organization context does not match the selected organization."
                )
            return data.id
        own = principal.user.org_id
        if own is None:
            raise PermissionDenied("Invalid organization context.")
        if (data.id is not None and data.id != own) or (
            data.org_id is not None and data.org_id != own
        ):
            raise PermissionDenied(NOT_AUTHORIZED)
        if not may_edit_own_org(principal.user):
            raise PermissionDenied(NOT_AUTHORIZED)
        if _platform_only_fields(data):
            raise PermissionDenied(
                "You are not authorized to update organization administration settings."
            )
        return own

    def _profile(self, data: OrgUpdateIn) -> dict[str, Any]:
        return {
            "company_name": data.company_name,
            "address": data.address,
            "country": data.country,
            "state": data.state,
            "city": data.city,
            "zip_code": data.zip_code,
            "website": data.website,
            "sector": data.sector,
            "sub_sector": data.sub_sector,
            "industry": data.industry,
            "employee": data.employee,
            "about": data.about,
            "measurement_year": data.measurement_year,
            # Legacy column, always "all" (organizations.md, edge case 7).
            "access": "all",
            "updated_at": timezone.now(),
        }

    def _own_update(self, org: Organization, data: OrgUpdateIn) -> Done:
        if data.expiry_date != org.expiry_date:
            raise PermissionDenied("You are not authorized to change the organization expiry date.")
        if data.scope_3_selection != org.scope_3_selection:
            raise PermissionDenied(
                "You are not authorized to change the organization's Scope 3 selection."
            )
        # Staff correct it from here on (organization/update/route.tsx:239-248).
        stored = (org.sector, org.sub_sector, org.industry)
        if classification.follows_isic(*stored) and stored != (
            data.sector,
            data.sub_sector,
            data.industry,
        ):
            raise PermissionDenied(CLASSIFICATION_FIXED)
        before = snapshot(org)
        org = self._save(org, {**self._profile(data), "scope_3_selection": data.scope_3_selection})
        audit_org("update", org, before, snapshot(org))
        return Done()

    def _staff_update(
        self, ctx: Context, org: Organization, data: OrgUpdateIn, *, with_admin: bool
    ) -> Done:
        principal = ctx.signed_in()
        plan = data.subscription or org.subscription
        states = _staff_matrix(
            plan,
            data.scope_3_selection,
            data.feature_access,
            unreadable="Feature access settings are invalid.",
            missing="Feature access must be configured.",
        )
        previous = org.company_image
        changes_logo = data.logo is not None or data.remove_company_image
        if changes_logo and logo.foreign_key(previous, org.org_code):
            raise logo_error(400, "foreign_logo", FOREIGN_LOGO)
        checker = (
            data.maker_checker_enabled
            if data.maker_checker_enabled is not None
            else org.maker_checker_enabled
        )
        turning_on = checker and not org.maker_checker_enabled
        if turning_on and not (data.admin_name and data.admin_email) and _org_admin(org.id) is None:
            raise OperationError(
                400,
                "org_admin_required",
                "Add an org admin before turning on Maker-Checker:"
                " only an org admin can approve entries.",
            )
        checked = checked_logo(data.logo) if data.logo is not None else None
        # After the checks above, as today (organization/update/route.tsx:282).
        hold(
            ctx,
            "organization.update",
            data,
            target_id=org.pk,
            file=data.logo,
            removes_file=data.remove_company_image,
            file_key=logo.pending_key(org.org_code, data.logo.name) if data.logo else None,
        )
        before = snapshot(org)
        states_before = features.org_states(org)
        # The flag and its data effects: approving or deleting entries, or 409 while entries
        # wait for review (approvals.maker_checker). Same transaction as the rest of the save.
        set_maker_checker(org, checker, principal.user.pk)
        values = {
            **self._profile(data),
            "scope_3_selection": features.scope3_from(states, data.scope_3_selection),
            "expiry_date": data.expiry_date,
            "site_limit": data.site_limit,
            "user_limit": data.user_limit,
        }
        if data.subscription:
            values["subscription"] = data.subscription
        key = logo.image_key(org.org_code, checked.stored.name) if checked else None
        if changes_logo:
            values["company_image"] = key
        org = self._save(org, values, logo_was=previous if changes_logo else _UNCHANGED)
        features.save(org, states, principal.user.pk)
        invitation = self._set_admin(org, data) if with_admin else None
        audit_org("update", org, before, snapshot(org))
        _audit_features(org, states_before, features.org_states(org))
        if changes_logo:
            logo.save_after_commit(
                checked.stored if checked else None, key, previous=previous, org=org
            )
        if invitation is not None:
            # Today a failed send here is only logged; the reply stays "updated" (:470-480).
            mail.send_now(ctx, invitation)
        return Done()

    def _save(
        self, org: Organization, values: dict[str, Any], *, logo_was: object = _UNCHANGED
    ) -> Organization:
        rows = Organization.objects.filter(pk=org.pk, org_code=org.org_code, is_deleted=False)
        # Only when the save changes the logo: the one it replaces must still be there.
        if logo_was is not _UNCHANGED:
            rows = rows.filter(company_image=logo_was)
        changed = rows.update(**values)
        if changed == 0:
            raise OperationError(
                409, "conflict", "The organization changed while saving. Reload it and try again."
            )
        return Organization.objects.get(pk=org.pk)

    def _set_admin(self, org: Organization, data: OrgUpdateIn) -> EmailMultiAlternatives | None:
        """The new admin's invitation, for the caller to send last; None when one existed."""
        name, email = data.admin_name or "", _admin_email(data.admin_email or "")
        mobile, designation = data.admin_mobile or "", data.admin_designation or ""
        existing = _org_admin(org.id)
        if _email_taken(email, except_id=existing.pk if existing else None):
            raise EMAIL_TAKEN
        if existing is None:
            return _invite_org_admin(org, name, email, mobile, designation)
        existing.name, existing.email = name, email
        existing.mobile, existing.designation = mobile, designation
        existing.save(update_fields=["name", "email", "mobile", "designation", "updated_at"])
        return None


class ReplaceLogoIn(Schema):
    file_name: str = Field(min_length=1, max_length=255)
    content_type: str = ""
    content: bytes


ONLY_ORG_ADMIN: Final = "Only an org admin can change the organization logo"
LOGO_CHANGED: Final = "The logo was changed meanwhile. Reload the page and try again."


@register
class ReplaceLogo(Operation[ReplaceLogoIn, Done]):
    """An org admin replaces their own org's logo at once, never held; removing one stays with
    staff (api/organization/logo/route.ts)."""

    name = "orgs.replace_logo"
    input = ReplaceLogoIn
    output = Done
    upload = True
    max_upload_bytes = logo.MAX_BYTES

    def authorize(self, ctx: Context, data: ReplaceLogoIn) -> None:
        principal = ctx.signed_in()
        if principal.is_impersonating or principal.user.role != ClientRole.ORG_ADMIN:
            raise PermissionDenied(ONLY_ORG_ADMIN)

    def execute(self, ctx: Context, data: ReplaceLogoIn) -> Done:
        checked = checked_logo(
            FileIn(name=data.file_name, content_type=data.content_type, content=data.content)
        )
        own = ctx.signed_in().user.org_id
        org = Organization.objects.filter(pk=own, is_deleted=False).first() if own else None
        if org is None:
            raise OperationError(404, "not_found", "Organization not found")
        previous = org.company_image
        key = logo.image_key(org.org_code, checked.stored.name)
        # Only if nobody changed the logo since it was read.
        saved = Organization.objects.filter(pk=org.pk, company_image=previous).update(
            company_image=key, updated_at=timezone.now()
        )
        if not saved:
            raise OperationError(409, "conflict", LOGO_CHANGED)
        record(
            action="update",
            module="organization",
            object_type="organizations",
            object_id=org.pk,
            summary=f"Updated organization {org.company_name} · Logo",
            before={"company_image": previous},
            after={"company_image": key},
        )
        logo.save_after_commit(checked.stored, key, previous=previous, org=org)
        return Done()


class DeleteIn(Schema):
    id: UUID
    org_code: str


def _prefixed(email: str) -> str:
    # Frees the address for a new account; not reversible, as today (edge case 6).
    alphabet = string.ascii_lowercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(5)) + email


@register
class DeleteOrganization(Operation[DeleteIn, Done]):
    """FIX: id, org code and a live org must all match, else nothing changes (edge case 5)."""

    name = "orgs.delete"
    input = DeleteIn
    output = Done
    may_hold = True

    def authorize(self, ctx: Context, data: DeleteIn) -> None:
        ctx.signed_in().require_staff("organizations.delete")

    def execute(self, ctx: Context, data: DeleteIn) -> Done:
        # Before anything else, as today (organization/delete/route.tsx:19).
        hold(ctx, "organization.delete", data, target_id=data.id)
        actor = ctx.signed_in().user.pk
        now = timezone.now()
        with scoped(current().acting_in(data.id)):
            org = Organization.objects.filter(
                pk=data.id, org_code=data.org_code, is_deleted=False
            ).first()
            if org is None:
                raise NOT_FOUND
            before = snapshot(org)
            Organization.objects.filter(pk=org.pk).update(
                is_deleted=True, deleted_at=now, deleted_by=actor, updated_at=now
            )
            # Its sites go with it, locked ones too (organizations.md, "Delete").
            Site.objects.filter(org_id=org.pk).exclude(status=SiteStatus.DELETED).update(
                status=SiteStatus.DELETED, deleted_at=now, deleted_by=actor, updated_at=now
            )
            users = list(User.objects.filter(org_id=org.pk))
            for user in users:
                user.email = _prefixed(user.email)
                user.is_deleted, user.deleted_at, user.deleted_by = True, now, actor
                user.is_active = False
                user.save(
                    update_fields=[
                        "email",
                        "is_deleted",
                        "deleted_at",
                        "deleted_by",
                        "is_active",
                        "updated_at",
                    ]
                )
            # Their sessions, and any login as into them, end on their next request: the
            # live checks refuse a deleted user (accounts.principal.resolve).
            audit_org("delete", org, before, None)
        return Done()


class MeasurementYearIn(Schema):
    measurement_year: Annotated[
        str,
        AfterValidator(
            _one_of(
                MeasurementYear.values,
                required="Choose Calendar Year or Financial Year",
                wrong="Choose Calendar Year or Financial Year",
            )
        ),
    ]


class MeasurementYearOut(Schema):
    changed: bool


@register
class ChangeMeasurementYear(Operation[MeasurementYearIn, MeasurementYearOut]):
    name = "orgs.change_measurement_year"
    input = MeasurementYearIn
    output = MeasurementYearOut

    def authorize(self, ctx: Context, data: MeasurementYearIn) -> None:
        user = ctx.signed_in().user
        if user.org_id is None:
            raise PermissionDenied("Unauthorized")
        if user.role != ClientRole.ORG_ADMIN:
            raise PermissionDenied("Only an org admin can change the measurement year")

    def execute(self, ctx: Context, data: MeasurementYearIn) -> MeasurementYearOut:
        org_id = ctx.signed_in().user.org_id
        # FIX: a deleted org is not found (edge case 5).
        org = Organization.objects.filter(pk=org_id, is_deleted=False).first() if org_id else None
        if org is None:
            raise NOT_FOUND
        before = org.measurement_year
        if before == data.measurement_year:
            # Counts as audited: nothing changed, so nothing to record.
            record(
                action="update",
                module="organization",
                object_type="organizations",
                object_id=org.id,
                before={},
                after={},
            )
            return MeasurementYearOut(changed=False)
        org.measurement_year = data.measurement_year
        org.save(update_fields=["measurement_year", "updated_at"])
        record(
            action="update",
            module="organization",
            object_type="organizations",
            object_id=org.id,
            summary=f"Updated organization {org.company_name} · Measurement year",
            before={"measurement_year": before},
            after={"measurement_year": data.measurement_year},
        )
        return MeasurementYearOut(changed=True)
