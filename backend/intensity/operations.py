"""Intensity writes: the organization's operating figures (intensity.md O3, O4), a site's monthly
operating figures and their verification (today's `/api/operational-metrics`) and a site's fuel
calorific values (today's energy CV settings, cv-settings-actions.ts). Reads are in
intensity/api.py.

Only verifying has a role check today (org admin); the rest have none, and none is changed here
(E13, kept): any client user of the org may save. Staff act in no org, so they are refused, as
today's org match refuses them.
"""

from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Annotated, Any, Final, Literal
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.utils import timezone
from pydantic import BeforeValidator

from accounts.fields import invalid
from accounts.models import ClientRole, User
from audit.writer import record
from core.schema import Schema
from intensity.models import OrgIntensityMetric, SiteOperationalMetric
from operations.core import Context, Operation, OperationError
from operations.registry import register
from orgs.features import effective_state, org_states
from orgs.models import Organization
from sites.access import assigned_site_ids, reaches_all_sites
from sites.models import Site, SiteFuelCvOverride, SiteStatus

UNAUTHORIZED: Final = "Unauthorized"
FEATURE_OFF: Final = OperationError(403, "feature_unavailable", "Feature unavailable")
INVALID_DATA: Final = "Invalid operational data"
MONTHS: Final = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def feature_on(org: Organization, key: str) -> bool:
    return effective_state(org_states(org), key) == "enabled"


def client_org(ctx: Context, refusal: str = UNAUTHORIZED) -> tuple[User, Organization]:
    """The signed-in client and their org (an impersonated session acts as the client)."""
    principal = ctx.signed_in()
    user = principal.user
    if principal.staff is not None or user.org_id is None:
        raise PermissionDenied(refusal)
    org = Organization.objects.filter(pk=user.org_id, is_deleted=False).first()
    if org is None:
        raise PermissionDenied(refusal)
    return user, org


def period_label(year: int, month: int) -> str:
    return f"{MONTHS[month - 1]} {year}"


# Field checks. Today's create schema takes JSON numbers only, refuses null where a field may be
# left out, and answers "Invalid operational data" for any failure (O3 rule 2).


def _number(value: Any, message: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise invalid(message)
    try:
        number = Decimal(repr(value)) if isinstance(value, float) else Decimal(value)
    except InvalidOperation:
        raise invalid(message) from None
    if not number.is_finite():
        raise invalid(message)
    return number


def _amount(*, integer_digits: int, nonnegative: bool, nullable: bool, message: str) -> Any:
    """A number the column can hold (`integer_digits` before the point); the database rounds
    the decimals, as today's does."""
    limit = Decimal(10) ** integer_digits

    def check(value: Any) -> Decimal | None:
        if value is None:
            if nullable:
                return None
            raise invalid(message)
        number = _number(value, message)
        if (nonnegative and number < 0) or abs(number) >= limit:
            raise invalid(message)
        return number

    return BeforeValidator(check)


def _count(*, nonnegative: bool, nullable: bool, message: str) -> Any:
    def check(value: Any) -> int | None:
        if value is None:
            if nullable:
                return None
            raise invalid(message)
        number = _number(value, message)
        if number != number.to_integral_value() or (nonnegative and number < 0):
            raise invalid(message)
        if abs(number) >= 2**31:
            raise invalid(message)
        return int(number)

    return BeforeValidator(check)


def _text(*, maximum: int, nullable: bool, message: str) -> Any:
    def check(value: Any) -> str | None:
        if value is None:
            if nullable:
                return None
            raise invalid(message)
        if not isinstance(value, str) or len(value) > maximum:
            raise invalid(message)
        return value

    return BeforeValidator(check)


def _year(value: Any) -> int:
    number = _number(value, INVALID_DATA)
    if number != number.to_integral_value() or not 2000 <= number <= 2100:
        raise invalid(INVALID_DATA)
    return int(number)


def _month(value: Any) -> int:
    number = _number(value, INVALID_DATA)
    if number not in (1, 4):
        raise invalid(INVALID_DATA)
    return int(number)


# Organization operating figures (O3, O4)

ORG_FIELDS: Final = (
    "revenue",
    "revenue_currency",
    "turnover",
    "ppp_adjusted_revenue",
    "facility_area_sqm",
    "employee_count",
    "production_output",
    "production_unit",
)

# decimal(20,4): sixteen digits before the point.
_CreateAmount = Annotated[
    Decimal | None,
    _amount(integer_digits=16, nonnegative=True, nullable=False, message=INVALID_DATA),
]
_UpdateAmount = Annotated[
    Decimal | None,
    _amount(integer_digits=16, nonnegative=False, nullable=True, message=INVALID_DATA),
]


class OrgMetricsCreateIn(Schema):
    """A field left out is not written; null is refused (today's schema)."""

    org_id: UUID
    reporting_year: Annotated[int, BeforeValidator(_year)]
    # 1 for a calendar year, 4 for a financial year: the period's start month.
    reporting_month: Annotated[Literal[1, 4], BeforeValidator(_month)]
    revenue: _CreateAmount = None
    revenue_currency: Annotated[
        str | None, _text(maximum=10, nullable=False, message=INVALID_DATA)
    ] = None
    turnover: _CreateAmount = None
    ppp_adjusted_revenue: _CreateAmount = None
    facility_area_sqm: _CreateAmount = None
    employee_count: Annotated[
        int | None, _count(nonnegative=True, nullable=False, message=INVALID_DATA)
    ] = None
    production_output: _CreateAmount = None
    production_unit: Annotated[
        str | None, _text(maximum=50, nullable=False, message=INVALID_DATA)
    ] = None


class OrgMetricsUpdateIn(Schema):
    """A field left out keeps its value; null clears it. Today's update checks no range, so a
    negative number is kept (O4 rule 4)."""

    id: UUID | None = None
    revenue: _UpdateAmount = None
    revenue_currency: Annotated[
        str | None, _text(maximum=10, nullable=True, message=INVALID_DATA)
    ] = None
    turnover: _UpdateAmount = None
    ppp_adjusted_revenue: _UpdateAmount = None
    facility_area_sqm: _UpdateAmount = None
    employee_count: Annotated[
        int | None, _count(nonnegative=False, nullable=True, message=INVALID_DATA)
    ] = None
    production_output: _UpdateAmount = None
    production_unit: Annotated[
        str | None, _text(maximum=50, nullable=True, message=INVALID_DATA)
    ] = None


class OrgMetricsSaved(Schema):
    # None for a dry run that would have created the row.
    id: UUID | None
    # True when an existing row for the period was changed ("Metrics updated successfully").
    updated: bool


def _org_values(row: OrgIntensityMetric) -> dict[str, Any]:
    return {field: getattr(row, field) for field in ORG_FIELDS}


def _given(data: Schema, fields: tuple[str, ...]) -> dict[str, Any]:
    return {field: getattr(data, field) for field in fields if field in data.model_fields_set}


def _audit_org(action: str, row: OrgIntensityMetric, **changes: Any) -> None:
    verb = "Created" if action == "create" else "Updated"
    record(
        action=action,
        module="operational_metrics",
        object_type="org_intensity_metrics",
        object_id=row.pk,
        period_start=date(row.reporting_year, row.reporting_month, 1),
        summary=(
            f"{verb} organization operational metrics · "
            f"{period_label(row.reporting_year, row.reporting_month)}"
        ),
        **changes,
    )


def _intensity_caller(ctx: Context) -> tuple[User, Organization]:
    user, org = client_org(ctx)
    if not feature_on(org, "ghg.intensity"):
        raise FEATURE_OFF
    return user, org


@register
class CreateOrgMetrics(Operation[OrgMetricsCreateIn, OrgMetricsSaved]):
    """O3: one row per org and period start. A second save for the period updates the row with
    the fields given, as today's model does."""

    name = "intensity.create_org_metrics"
    input = OrgMetricsCreateIn
    output = OrgMetricsSaved

    def authorize(self, ctx: Context, data: OrgMetricsCreateIn) -> None:
        _, self.org = _intensity_caller(ctx)
        if data.org_id != self.org.pk:
            raise PermissionDenied(UNAUTHORIZED)

    def execute(self, ctx: Context, data: OrgMetricsCreateIn) -> OrgMetricsSaved:
        # Locks the org so two first saves of a period can't both insert (E12).
        Organization.objects.select_for_update(no_key=True).filter(pk=self.org.pk).first()
        fields = _given(data, ORG_FIELDS)
        existing = (
            OrgIntensityMetric.objects.filter(
                org_id=self.org.pk,
                reporting_year=data.reporting_year,
                reporting_month=data.reporting_month,
            )
            .order_by("-updated_at", "-id")
            .first()
        )
        if existing is not None:
            before = _org_values(existing)
            for field, value in fields.items():
                setattr(existing, field, value)
            existing.save()
            existing.refresh_from_db()
            _audit_org("update", existing, before=before, after=_org_values(existing))
            return OrgMetricsSaved(id=existing.pk, updated=True)
        row = OrgIntensityMetric.objects.create(
            org=self.org,
            reporting_year=data.reporting_year,
            reporting_month=data.reporting_month,
            **fields,
        )
        row.refresh_from_db()
        _audit_org("create", row, after=_org_values(row))
        return OrgMetricsSaved(id=None if ctx.dry_run else row.pk, updated=False)


@register
class UpdateOrgMetrics(Operation[OrgMetricsUpdateIn, OrgMetricsSaved]):
    """O4. A row of another org reads as not found, and both answer "Unauthorized" as today."""

    name = "intensity.update_org_metrics"
    input = OrgMetricsUpdateIn
    output = OrgMetricsSaved

    def authorize(self, ctx: Context, data: OrgMetricsUpdateIn) -> None:
        _, self.org = _intensity_caller(ctx)

    def execute(self, ctx: Context, data: OrgMetricsUpdateIn) -> OrgMetricsSaved:
        if data.id is None:
            raise OperationError(400, "missing_id", "ID is required")
        row = (
            OrgIntensityMetric.objects.select_for_update()
            .filter(pk=data.id, org_id=self.org.pk)
            .first()
        )
        if row is None:
            raise PermissionDenied(UNAUTHORIZED)
        fields = _given(data, ORG_FIELDS)
        before = _org_values(row)
        for field, value in fields.items():
            setattr(row, field, value)
        row.save()
        row.refresh_from_db()
        _audit_org("update", row, before=before, after=_org_values(row))
        return OrgMetricsSaved(id=row.pk, updated=True)


# Site operating figures (today's /api/operational-metrics create, update and delete)

SITE_FIELDS: Final = (
    "revenue",
    "revenue_currency",
    "turnover",
    "ppp_adjusted_revenue",
    "employee_count",
    "production_output",
    "production_unit",
)
SITE_INVALID: Final = "Invalid operational metrics"
MISSING_PERIOD: Final = OperationError(
    400, "invalid_period", "Missing or invalid site_id, reporting_year or reporting_month"
)
NO_SITE_ACCESS: Final = "You do not have access to this site."
SITE_NOT_FOUND: Final = OperationError(404, "not_found", "Site not found")
METRIC_NOT_FOUND: Final = OperationError(404, "not_found", "Operational metrics not found")
# Today's column default (migrations/2025_03_create_site_operational_metrics.sql).
DEFAULT_CURRENCY: Final = "USD"


def _site_amount(integer_digits: int) -> Any:
    return _amount(
        integer_digits=integer_digits, nonnegative=False, nullable=True, message=SITE_INVALID
    )


# Today's column sizes: revenue decimal(15,2), production decimal(15,3), the rest (20,4).
_SiteRevenue = Annotated[Decimal | None, _site_amount(13)]
_SiteAmount = Annotated[Decimal | None, _site_amount(16)]
_SiteOutput = Annotated[Decimal | None, _site_amount(12)]


class SiteMetricFields(Schema):
    """Today's request may set any of these; a field left out is not written, null clears it."""

    revenue: _SiteRevenue = None
    revenue_currency: Annotated[
        str | None, _text(maximum=10, nullable=True, message=SITE_INVALID)
    ] = None
    turnover: _SiteAmount = None
    ppp_adjusted_revenue: _SiteAmount = None
    employee_count: Annotated[
        int | None, _count(nonnegative=False, nullable=True, message=SITE_INVALID)
    ] = None
    production_output: _SiteOutput = None
    production_unit: Annotated[
        str | None, _text(maximum=50, nullable=True, message=SITE_INVALID)
    ] = None


class SiteMetricsCreateIn(SiteMetricFields):
    site_id: UUID | None = None
    reporting_year: int | None = None
    reporting_month: int | None = None


class SiteMetricsUpdateIn(SiteMetricFields):
    id: UUID | None = None


class SiteMetricsDeleteIn(Schema):
    id: UUID | None = None


class SiteMetricsSaved(Schema):
    # None for a dry run that would have created the row.
    id: UUID | None


def _check_reach(user: User, site_id: UUID) -> None:
    """userHasSiteAccess: the org admin reaches every site, others their assigned ones."""
    if not reaches_all_sites(user) and not assigned_site_ids(user).filter(site_id=site_id).exists():
        raise PermissionDenied(NO_SITE_ACCESS)


def _site_values(row: SiteOperationalMetric) -> dict[str, Any]:
    return {field: getattr(row, field) for field in SITE_FIELDS}


def _audit_site(
    action: str, row: SiteOperationalMetric, site: Site, summary: str, **kw: Any
) -> None:
    record(
        action=action,
        module="operational_metrics",
        object_type="site_operational_metrics",
        object_id=row.pk,
        site_id=site.pk,
        period_start=date(row.reporting_year, row.reporting_month, 1),
        summary=summary,
        **kw,
    )


def _owned_metric(metric_id: UUID) -> SiteOperationalMetric | None:
    """getOwnedMetric: a live row of the org; a locked site's rows are hidden, as today."""
    return (
        SiteOperationalMetric.objects.select_for_update()
        .select_related("site")
        .filter(pk=metric_id, deleted_at__isnull=True)
        .exclude(site__status=SiteStatus.LOCKED)
        .first()
    )


@register
class CreateSiteMetrics(Operation[SiteMetricsCreateIn, SiteMetricsSaved]):
    name = "intensity.create_site_metrics"
    input = SiteMetricsCreateIn
    output = SiteMetricsSaved

    def authorize(self, ctx: Context, data: SiteMetricsCreateIn) -> None:
        self.user, self.org = client_org(ctx)

    def execute(self, ctx: Context, data: SiteMetricsCreateIn) -> SiteMetricsSaved:
        year, month = data.reporting_year, data.reporting_month
        if data.site_id is None or not year or month is None or not 1 <= month <= 12:
            raise MISSING_PERIOD
        _check_reach(self.user, data.site_id)
        site = (
            Site.objects.select_for_update(no_key=True)
            .filter(pk=data.site_id, org_id=self.org.pk, status=SiteStatus.LIVE)
            .first()
        )
        if site is None:
            raise SITE_NOT_FOUND
        live = SiteOperationalMetric.objects.filter(
            site_id=site.pk, reporting_year=year, reporting_month=month, deleted_at__isnull=True
        )
        if live.exists():
            raise OperationError(
                409,
                "already_exists",
                f"Operational metrics already exist for this site for {year}-{month}",
            )
        fields = _given(data, SITE_FIELDS)
        fields.setdefault("revenue_currency", DEFAULT_CURRENCY)
        row = SiteOperationalMetric.objects.create(
            org=self.org,
            site=site,
            reporting_year=year,
            reporting_month=month,
            created_by=self.user.pk,
            **fields,
        )
        row.refresh_from_db()
        _audit_site(
            "create",
            row,
            site,
            f"Created operational metrics · {site.name} · {period_label(year, month)}",
            after={"reporting_year": year, "reporting_month": month, **_given(data, SITE_FIELDS)},
        )
        return SiteMetricsSaved(id=None if ctx.dry_run else row.pk)


@register
class UpdateSiteMetrics(Operation[SiteMetricsUpdateIn, SiteMetricsSaved]):
    name = "intensity.update_site_metrics"
    input = SiteMetricsUpdateIn
    output = SiteMetricsSaved

    def authorize(self, ctx: Context, data: SiteMetricsUpdateIn) -> None:
        self.user, self.org = client_org(ctx)

    def execute(self, ctx: Context, data: SiteMetricsUpdateIn) -> SiteMetricsSaved:
        if data.id is None:
            raise OperationError(400, "missing_id", "Missing required field: id")
        row = _owned_metric(data.id)
        if row is None:
            raise METRIC_NOT_FOUND
        _check_reach(self.user, row.site_id)
        before = _site_values(row)
        for field, value in _given(data, SITE_FIELDS).items():
            setattr(row, field, value)
        row.updated_by = self.user.pk
        row.save()
        row.refresh_from_db()
        after = _site_values(row)
        changed = sum(1 for field in SITE_FIELDS if before[field] != after[field])
        label = period_label(row.reporting_year, row.reporting_month)
        _audit_site(
            "update",
            row,
            row.site,
            f"Updated operational metrics · {row.site.name} · {label} · "
            f"{changed} field{'' if changed == 1 else 's'}",
            before=before,
            after=after,
        )
        return SiteMetricsSaved(id=row.pk)


@register
class DeleteSiteMetrics(Operation[SiteMetricsDeleteIn, SiteMetricsSaved]):
    """A soft delete: the row stays for history."""

    name = "intensity.delete_site_metrics"
    input = SiteMetricsDeleteIn
    output = SiteMetricsSaved

    def authorize(self, ctx: Context, data: SiteMetricsDeleteIn) -> None:
        self.user, self.org = client_org(ctx)

    def execute(self, ctx: Context, data: SiteMetricsDeleteIn) -> SiteMetricsSaved:
        if data.id is None:
            raise OperationError(400, "missing_id", "Missing required parameter: id")
        row = _owned_metric(data.id)
        if row is None:
            raise METRIC_NOT_FOUND
        _check_reach(self.user, row.site_id)
        before = {
            "reporting_year": row.reporting_year,
            "reporting_month": row.reporting_month,
            **_site_values(row),
        }
        SiteOperationalMetric.objects.filter(pk=row.pk).update(
            deleted_at=timezone.now(), deleted_by=self.user.pk, updated_by=self.user.pk
        )
        label = period_label(row.reporting_year, row.reporting_month)
        _audit_site(
            "delete",
            row,
            row.site,
            f"Deleted operational metrics · {row.site.name} · {label}",
            before=before,
        )
        return SiteMetricsSaved(id=row.pk)


class SiteMetricsVerifyIn(Schema):
    id: UUID | None = None


VERIFY_ADMIN_ONLY: Final = "Only an org admin can verify operational metrics."


@register
class VerifySiteMetrics(Operation[SiteMetricsVerifyIn, SiteMetricsSaved]):
    """Today's PATCH /api/operational-metrics/update: the org admin marks a month's figures as
    checked, like approving data under maker-checker. Verifying again records again."""

    name = "intensity.verify_site_metrics"
    input = SiteMetricsVerifyIn
    output = SiteMetricsSaved

    def authorize(self, ctx: Context, data: SiteMetricsVerifyIn) -> None:
        self.user, self.org = client_org(ctx)
        if self.user.role != ClientRole.ORG_ADMIN:
            raise PermissionDenied(VERIFY_ADMIN_ONLY)

    def execute(self, ctx: Context, data: SiteMetricsVerifyIn) -> SiteMetricsSaved:
        if data.id is None:
            raise OperationError(400, "missing_id", "Missing required field: id")
        row = _owned_metric(data.id)
        if row is None:
            raise METRIC_NOT_FOUND
        _check_reach(self.user, row.site_id)
        before = {
            "verified": row.verified,
            "verified_by": row.verified_by,
            "verified_at": row.verified_at,
        }
        row.verified = True
        row.verified_by = self.user.pk
        row.verified_at = timezone.now()
        row.updated_by = self.user.pk
        row.save(
            update_fields=["verified", "verified_by", "verified_at", "updated_by", "updated_at"]
        )
        label = period_label(row.reporting_year, row.reporting_month)
        _audit_site(
            "verify",
            row,
            row.site,
            f"Verified operational metrics · {row.site.name} · {label}",
            before=before,
            after={"verified": True, "verified_by": self.user.pk},
        )
        return SiteMetricsSaved(id=row.pk)


# Site fuel calorific values (cv-settings-actions.ts)

CV_REFUSED: Final = "Unauthorized access to site"
SAVE_FAILED: Final = "Failed to save"
BATCH_FAILED: Final = "Failed to save settings"


def _cv_amount(message: str, *, nullable: bool) -> Any:
    # decimal(12,6): six digits before the point.
    return _amount(integer_digits=6, nonnegative=False, nullable=nullable, message=message)


def _cv_text(maximum: int, message: str) -> Any:
    return _text(maximum=maximum, nullable=False, message=message)


class FuelCvOverrideIn(Schema):
    site_id: UUID
    fuel_type_key: Annotated[str, _cv_text(100, SAVE_FAILED)]
    unit: Annotated[str, _cv_text(50, SAVE_FAILED)]
    net_cv_value: Annotated[Decimal, _cv_amount(SAVE_FAILED, nullable=False)]
    gross_cv_value: Annotated[Decimal | None, _cv_amount(SAVE_FAILED, nullable=True)] = None


class FuelCvOverrideKey(Schema):
    site_id: UUID
    fuel_type_key: str
    unit: str


class FuelCvChange(Schema):
    """One row of the settings screen: `save` sets the values, `delete` goes back to the fuel
    table's (the values are then ignored, as today)."""

    fuel_type_key: Annotated[str, _cv_text(100, BATCH_FAILED)]
    unit: Annotated[str, _cv_text(50, BATCH_FAILED)]
    net_cv_value: Annotated[Decimal | None, _cv_amount(BATCH_FAILED, nullable=True)] = None
    gross_cv_value: Annotated[Decimal | None, _cv_amount(BATCH_FAILED, nullable=True)] = None
    action: Literal["save", "delete"]


class FuelCvSettingsIn(Schema):
    site_id: UUID
    updates: list[FuelCvChange]


class FuelCvOverrideDone(Schema):
    ok: bool = True


def cv_site(ctx: Context, site_id: UUID) -> tuple[User, Site]:
    """verifySiteAccess: a client of the org with GHG and the energy dashboard on, and a live
    site of that org. No role or site assignment is checked, as today."""
    user, org = client_org(ctx, CV_REFUSED)
    if not (feature_on(org, "ghg") and feature_on(org, "dashboards.environment.energy")):
        raise PermissionDenied(CV_REFUSED)
    site = Site.objects.filter(pk=site_id, org_id=org.pk, status=SiteStatus.LIVE).first()
    if site is None:
        raise PermissionDenied(CV_REFUSED)
    return user, site


def _cv_values(row: SiteFuelCvOverride) -> dict[str, Any]:
    return {
        "fuel_type_key": row.fuel_type_key,
        "unit": row.unit,
        "net_cv_value": row.net_cv_value,
        "gross_cv_value": row.gross_cv_value,
    }


def _audit_cv(action: str, row: SiteFuelCvOverride, site: Site, **changes: Any) -> None:
    verb = {"create": "Set", "update": "Changed", "delete": "Removed"}[action]
    record(
        action=action,
        module="ghg",
        object_type="site_fuel_cv_overrides",
        object_id=row.pk,
        site_id=site.pk,
        summary=f"{verb} calorific value · {site.name} · {row.fuel_type_key} ({row.unit})",
        **changes,
    )


def _nothing_changed(site: Site, fuel_type_key: str, unit: str) -> None:
    """Today's delete of a missing value succeeds without a trace. An update whose before and
    after match counts as the save's audit and writes no row (audit.writer)."""
    key = {"fuel_type_key": fuel_type_key, "unit": unit}
    record(
        action="update",
        module="ghg",
        object_type="site_fuel_cv_overrides",
        site_id=site.pk,
        before=key,
        after=key,
    )


def _save_cv(
    user: User, site: Site, fuel_type_key: str, unit: str, net: Decimal, gross: Decimal | None
) -> None:
    """saveCVOverride: insert or replace the site's value for the fuel and unit."""
    row = (
        SiteFuelCvOverride.objects.select_for_update()
        .filter(site_id=site.pk, fuel_type_key=fuel_type_key, unit=unit)
        .first()
    )
    if row is None:
        row = SiteFuelCvOverride.objects.create(
            org_id=site.org_id,
            site=site,
            fuel_type_key=fuel_type_key,
            unit=unit,
            net_cv_value=net,
            gross_cv_value=gross,
            created_by=user.pk,
            updated_by=user.pk,
        )
        row.refresh_from_db()
        _audit_cv("create", row, site, after=_cv_values(row))
        return
    before = _cv_values(row)
    row.net_cv_value = net
    row.gross_cv_value = gross
    row.updated_by = user.pk
    row.save()
    row.refresh_from_db()
    _audit_cv("update", row, site, before=before, after=_cv_values(row))


def _clear_cv(site: Site, fuel_type_key: str, unit: str) -> None:
    """deleteCVOverride: the site goes back to the fuel table's values."""
    row = (
        SiteFuelCvOverride.objects.select_for_update()
        .filter(site_id=site.pk, fuel_type_key=fuel_type_key, unit=unit)
        .first()
    )
    if row is None:
        _nothing_changed(site, fuel_type_key, unit)
        return
    _audit_cv("delete", row, site, before=_cv_values(row))
    row.delete()


@register
class SetFuelCvOverride(Operation[FuelCvOverrideIn, FuelCvOverrideDone]):
    """saveFuelCVOverride. Entries already saved keep their energy until they are saved again,
    as today."""

    name = "intensity.set_fuel_cv_override"
    input = FuelCvOverrideIn
    output = FuelCvOverrideDone

    def authorize(self, ctx: Context, data: FuelCvOverrideIn) -> None:
        self.user, self.site = cv_site(ctx, data.site_id)

    def execute(self, ctx: Context, data: FuelCvOverrideIn) -> FuelCvOverrideDone:
        _save_cv(
            self.user,
            self.site,
            data.fuel_type_key,
            data.unit,
            data.net_cv_value,
            data.gross_cv_value,
        )
        return FuelCvOverrideDone()


@register
class ClearFuelCvOverride(Operation[FuelCvOverrideKey, FuelCvOverrideDone]):
    """removeFuelCVOverride. A value that isn't there is a silent success, as today."""

    name = "intensity.clear_fuel_cv_override"
    input = FuelCvOverrideKey
    output = FuelCvOverrideDone

    def authorize(self, ctx: Context, data: FuelCvOverrideKey) -> None:
        self.user, self.site = cv_site(ctx, data.site_id)

    def execute(self, ctx: Context, data: FuelCvOverrideKey) -> FuelCvOverrideDone:
        _clear_cv(self.site, data.fuel_type_key, data.unit)
        return FuelCvOverrideDone()


@register
class SaveFuelCvSettings(Operation[FuelCvSettingsIn, FuelCvOverrideDone]):
    """saveAndRecalculate, the settings screen's one Save: each change in order. Despite today's
    name nothing is recalculated (cv-settings-actions.ts:140-181 only saves and deletes, its cache
    invalidation is disabled): saved entries keep their stored energy until saved again.

    Each change commits on its own, as today: a failure part way keeps the earlier ones. The
    actor is the session's user, never a user id sent by the client."""

    name = "intensity.save_fuel_cv_settings"
    input = FuelCvSettingsIn
    output = FuelCvOverrideDone

    def authorize(self, ctx: Context, data: FuelCvSettingsIn) -> None:
        self.user, self.site = cv_site(ctx, data.site_id)

    def execute(self, ctx: Context, data: FuelCvSettingsIn) -> FuelCvOverrideDone:
        if not data.updates:
            _nothing_changed(self.site, "", "")
        for done, change in enumerate(data.updates):
            if change.action == "delete":
                _clear_cv(self.site, change.fuel_type_key, change.unit)
                continue
            # Today a save without a net value fails at the NOT NULL column.
            # Every change before it recorded its audit, so those are kept.
            if change.net_cv_value is None:
                raise OperationError(400, "save_failed", BATCH_FAILED, keep_writes=done > 0)
            _save_cv(
                self.user,
                self.site,
                change.fuel_type_key,
                change.unit,
                change.net_cv_value,
                change.gross_cv_value,
            )
        return FuelCvOverrideDone()
