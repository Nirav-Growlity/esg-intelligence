"""Intensity reads (intensity.md O1, O2, O5) and the stored figures the screens edit. Writes are
operations (intensity/operations.py)."""

from calendar import monthrange
from dataclasses import asdict
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.http import HttpRequest
from django.utils import timezone
from ninja import Query, Router
from ninja.errors import HttpError

from accounts.http_auth import SessionAuth
from accounts.models import ClientRole, User
from accounts.principal import Principal
from core.locale import request_locale
from core.problems import Problem
from core.schema import Schema
from ghg import entry_rules as rules
from ghg import labels
from intensity.calculator import (
    DEFAULT_WASTE,
    Intensity,
    Metric,
    calculate,
    is_financial,
    measurement_period,
    org_row,
    scope3_methodology,
)
from intensity.cv_settings import fuel_cv_settings
from intensity.energy_analytics import energy_analytics
from intensity.models import OrgIntensityMetric, SiteOperationalMetric
from intensity.numerators import Period
from intensity.operations import CV_REFUSED, feature_on
from orgs.models import Organization
from sites.access import assigned_site_ids, reaches_all_sites
from sites.models import Site, SiteFuelCvOverride, SiteStatus

router = Router(tags=["intensity"], by_alias=True, auth=SessionAuth())

ERRORS: dict[int, Any] = {400: Problem, 401: Problem, 403: Problem, 404: Problem, 422: Problem}
ORG_ADMIN_ONLY = "Forbidden: Only org_admin can view intensity metrics"


def _client(request: HttpRequest, refusal: str = "Unauthorized") -> tuple[User, Organization]:
    principal: Principal = request.auth  # type: ignore[attr-defined]
    user = principal.user
    if principal.staff is not None or user.org_id is None:
        raise PermissionDenied(refusal)
    org = Organization.objects.filter(pk=user.org_id, is_deleted=False).first()
    if org is None:
        raise PermissionDenied(refusal)
    return user, org


def _org_admin(request: HttpRequest) -> Organization:
    """The gate before the route (feature `ghg.intensity`), then the route's own role check."""
    user, org = _client(request, ORG_ADMIN_ONLY)
    if not feature_on(org, "ghg.intensity"):
        raise HttpError(403, "Feature unavailable")
    if user.role != ClientRole.ORG_ADMIN:
        raise PermissionDenied(ORG_ADMIN_ONLY)
    return org


# The calculated metrics


class IntensityMetricOut(Schema):
    category: str
    metric_name: str
    calculation: str
    value: Decimal | None
    unit: str
    numerator: Decimal | None
    denominator: Decimal | None
    has_data: bool


class IntensitySummaryOut(Schema):
    total_metrics: int
    metrics_with_data: int
    # Unrounded; the org page shows two decimals, the site view a whole percent.
    coverage_percentage: Decimal


class IntensityOut(Schema):
    start_date: date
    end_date: date
    financial_year: bool
    scope3_methodology: str
    waste_methodology: str
    metrics: list[IntensityMetricOut]
    # Only metrics with data, by category in the order of `metrics`.
    grouped_metrics: dict[str, list[IntensityMetricOut]]
    summary: IntensitySummaryOut


def _metric_out(metric: Metric) -> IntensityMetricOut:
    return IntensityMetricOut(
        category=metric.category,
        metric_name=metric.metric_name,
        calculation=metric.calculation,
        value=metric.value,
        unit=metric.unit,
        numerator=metric.numerator,
        denominator=metric.denominator,
        has_data=metric.has_data,
    )


def intensity_out(result: Intensity, financial_year: bool) -> IntensityOut:
    period = result.period
    metrics = [_metric_out(metric) for metric in result.metrics]
    grouped: dict[str, list[IntensityMetricOut]] = {}
    for metric in metrics:
        if metric.has_data:
            grouped.setdefault(metric.category, []).append(metric)
    return IntensityOut(
        start_date=date(period.start_year, period.start_month, 1),
        end_date=date(
            period.end_year,
            period.end_month,
            monthrange(period.end_year, period.end_month)[1],
        ),
        financial_year=financial_year,
        scope3_methodology=result.scope3_methodology,
        waste_methodology=result.waste_methodology,
        metrics=metrics,
        grouped_metrics=grouped,
        summary=IntensitySummaryOut(
            total_metrics=len(metrics),
            metrics_with_data=result.metrics_with_data,
            coverage_percentage=result.coverage_percentage,
        ),
    )


@router.get("/org", response={200: IntensityOut, **ERRORS}, operation_id="intensity_org")
def org_intensity(
    request: HttpRequest,
    year: int | None = None,
    myear: str | None = None,
    waste_methodology: Annotated[str | None, Query(alias="wasteMethodology")] = None,
    scope3: Annotated[str | None, Query(alias="scope3Methodology")] = None,
) -> IntensityOut:
    """The Intensity Metrics page (O2): the whole org for one measurement year."""
    org = _org_admin(request)
    financial = is_financial(org, myear)
    # A financial year is named by the year it ends in, so 2026 is April 2025 to March 2026.
    period = measurement_period(year if year is not None else timezone.localdate().year, financial)
    method = scope3_methodology(org, scope3)
    if method not in ("GHG Protocol", "DEFRA"):
        raise HttpError(400, "Unknown Scope 3 methodology")
    result = calculate(
        org,
        period,
        waste_methodology=waste_methodology or DEFAULT_WASTE,
        scope3=method,
    )
    return intensity_out(result, financial)


def _date(text: str) -> datetime:
    """`new Date(text)` for the forms a client sends: a date (UTC midnight) or an ISO time."""
    try:
        if len(text) == 10:
            return datetime.combine(date.fromisoformat(text), datetime.min.time(), tzinfo=UTC)
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        raise HttpError(400, "Invalid date format. Use YYYY-MM-DD for start and end") from None
    return parsed.astimezone(UTC) if parsed.tzinfo else parsed.replace(tzinfo=UTC)


@router.get(
    "/calculate", response={200: IntensityOut, **ERRORS}, operation_id="intensity_calculate"
)
def calculate_range(
    request: HttpRequest,
    start: str | None = None,
    end: str | None = None,
    waste_methodology: Annotated[str | None, Query(alias="wasteMethodology")] = None,
) -> IntensityOut:
    """O1: the whole org over the months from `start` to `end`, always GHG Protocol for Scope 3.
    Today every refusal is HTTP 500; the messages are kept, the statuses corrected."""
    org = _org_admin(request)
    if not start or not end:
        raise HttpError(400, "Missing required parameters: start, end")
    first, last = _date(start), _date(end)
    if first > last:
        raise HttpError(400, "Start date must be before end date")
    # Read in UTC: today's server takes the month in its own time zone (E22).
    period = Period(first.year, first.month, last.year, last.month)
    result = calculate(org, period, waste_methodology=waste_methodology or DEFAULT_WASTE)
    return intensity_out(result, financial_year=False)


# The organization's operating figures (O5)


class OrgMetricRow(Schema):
    id: UUID
    reporting_year: int
    reporting_month: int
    revenue: Decimal | None
    revenue_currency: str | None
    turnover: Decimal | None
    ppp_adjusted_revenue: Decimal | None
    facility_area_sqm: Decimal | None
    employee_count: int | None
    production_output: Decimal | None
    production_unit: str | None
    updated_at: datetime


class OrgMetricsOut(Schema):
    # None: "Metrics not found for the specified period".
    metric: OrgMetricRow | None


def _org_metric_row(row: OrgIntensityMetric) -> OrgMetricRow:
    return OrgMetricRow.model_validate(row, from_attributes=True)


@router.get(
    "/org-metrics", response={200: OrgMetricsOut, **ERRORS}, operation_id="intensity_org_metrics"
)
def org_metrics(request: HttpRequest, year: int, month: int) -> OrgMetricsOut:
    """The stored row for a period start (month 1 or 4), newest first. Today the Settings page
    loads it for the org admin, owner and manager; only the org admin sees the tab."""
    user, org = _client(request)
    if user.role not in (ClientRole.ORG_ADMIN, ClientRole.OWNER, ClientRole.MANAGER):
        raise PermissionDenied("Unauthorized")
    row = org_row(org, year, month)
    return OrgMetricsOut(metric=_org_metric_row(row) if row else None)


# A site's operating figures


class SiteMetricRow(Schema):
    id: UUID
    site_id: UUID
    reporting_year: int
    reporting_month: int
    revenue: Decimal | None
    revenue_currency: str | None
    turnover: Decimal | None
    ppp_adjusted_revenue: Decimal | None
    employee_count: int | None
    production_output: Decimal | None
    production_unit: str | None
    verified: bool
    verified_by: UUID | None
    verified_at: datetime | None
    updated_at: datetime


class SiteMetricsOut(Schema):
    items: list[SiteMetricRow]


def _reachable_live_site(user: User, org: Organization, site_id: UUID) -> Site:
    site = Site.objects.filter(pk=site_id, org_id=org.pk, status=SiteStatus.LIVE).first()
    reachable = reaches_all_sites(user) or assigned_site_ids(user).filter(site_id=site_id).exists()
    if site is None or not reachable:
        raise HttpError(404, "Site not found")
    return site


@router.get(
    "/site-metrics", response={200: SiteMetricsOut, **ERRORS}, operation_id="intensity_site_metrics"
)
def site_metrics(
    request: HttpRequest,
    site_id: Annotated[UUID, Query(alias="siteId")],
    year: int | None = None,
    month: int | None = None,
) -> SiteMetricsOut:
    """Today's /api/operational-metrics/get: a site's months, newest first; one year's months in
    calendar order; or one month."""
    user, org = _client(request)
    site = _reachable_live_site(user, org, site_id)
    rows = SiteOperationalMetric.objects.filter(site_id=site.pk, deleted_at__isnull=True)
    if year is None:
        rows = rows.order_by("-reporting_year", "-reporting_month")
    elif month is None:
        rows = rows.filter(reporting_year=year).order_by("reporting_month")
    else:
        rows = rows.filter(reporting_year=year, reporting_month=month)
    return SiteMetricsOut(
        items=[SiteMetricRow.model_validate(row, from_attributes=True) for row in rows]
    )


@router.get("/site", response={200: IntensityOut, **ERRORS}, operation_id="intensity_site")
def site_intensity(
    request: HttpRequest,
    site_id: Annotated[UUID, Query(alias="siteId")],
    year: Annotated[int | None, Query(ge=1900, le=2100)] = None,
    year_type: Annotated[Literal["FY", "CY"], Query(alias="yearType")] = "FY",
    from_year: Annotated[int | None, Query(alias="fromYear", ge=1900, le=2100)] = None,
    from_month: Annotated[int | None, Query(alias="fromMonth", ge=1, le=12)] = None,
    to_year: Annotated[int | None, Query(alias="toYear", ge=1900, le=2100)] = None,
    to_month: Annotated[int | None, Query(alias="toMonth", ge=1, le=12)] = None,
    waste_methodology: Annotated[str | None, Query(alias="wasteMethodology")] = None,
) -> IntensityOut:
    """O6, shown on the GHG dashboard for one site (ADR 0019): the site's metrics for the
    financial year starting in April of `year` (today's default) or the calendar year. The
    dashboard's Timeframe view passes its months instead, as `/calculate` takes any range. Scope 3
    is always GHG Protocol, the calculator's default today. Gated like the dashboard."""
    user, org = _client(request)
    if not (feature_on(org, "ghg") and feature_on(org, "dashboards.ghg")):
        raise HttpError(403, "Feature unavailable")
    site = _reachable_live_site(user, org, site_id)
    if from_year and from_month and to_year and to_month:
        period = Period(from_year, from_month, to_year, to_month)
        if (period.start_year, period.start_month) > (period.end_year, period.end_month):
            raise HttpError(400, "Start date must be before end date")
        financial = False
    else:
        target = year if year is not None else timezone.localdate().year
        financial = year_type == "FY"
        # The site form names a financial year by the year it starts in (E18).
        period = measurement_period(target + 1 if financial else target, financial)
    result = calculate(
        org, period, site_id=site.pk, waste_methodology=waste_methodology or DEFAULT_WASTE
    )
    return intensity_out(result, financial)


# A site's fuel calorific values


class FuelCvOverrideRow(Schema):
    fuel_type_key: str
    unit: str
    net_cv_value: Decimal
    gross_cv_value: Decimal | None
    updated_at: datetime


class FuelCvOverridesOut(Schema):
    items: list[FuelCvOverrideRow]


def _cv_site(request: HttpRequest, site_id: UUID) -> Site:
    """verifySiteAccess: GHG and the energy dashboard on, a live site of the org; no role or
    site assignment, as today."""
    _, org = _client(request, CV_REFUSED)
    if not (feature_on(org, "ghg") and feature_on(org, "dashboards.environment.energy")):
        raise PermissionDenied(CV_REFUSED)
    site = Site.objects.filter(pk=site_id, org_id=org.pk, status=SiteStatus.LIVE).first()
    if site is None:
        raise PermissionDenied(CV_REFUSED)
    return site


@router.get(
    "/fuel-cv-overrides",
    response={200: FuelCvOverridesOut, **ERRORS},
    operation_id="intensity_fuel_cv_overrides",
)
def fuel_cv_overrides(
    request: HttpRequest, site_id: Annotated[UUID, Query(alias="siteId")]
) -> FuelCvOverridesOut:
    """getSiteCVOverrides, with today's access rule (verifySiteAccess)."""
    site = _cv_site(request, site_id)
    rows = SiteFuelCvOverride.objects.filter(site_id=site.pk).order_by("fuel_type_key", "unit")
    return FuelCvOverridesOut(
        items=[FuelCvOverrideRow.model_validate(row, from_attributes=True) for row in rows]
    )


class FuelCvSettingOut(Schema):
    fuel_type_key: str
    fuel_name: str
    unit: str
    unit_label: str
    system_net_cv: Decimal
    system_gross_cv: Decimal | None
    custom_net_cv: Decimal | None
    custom_gross_cv: Decimal | None
    is_custom: bool
    entry_count: int


class FuelCvSettingsOut(Schema):
    site_name: str
    items: list[FuelCvSettingOut]


@router.get(
    "/fuel-cv-settings",
    response={200: FuelCvSettingsOut, **ERRORS},
    operation_id="intensity_fuel_cv_settings",
)
def fuel_cv_settings_read(
    request: HttpRequest, site_id: Annotated[UUID, Query(alias="siteId")]
) -> FuelCvSettingsOut:
    """getFuelCVSettingsForSite: the fuels the site's Q1 entries use, with the fuel table's
    values and the site's own (verifySiteAccess)."""
    site = _cv_site(request, site_id)
    return FuelCvSettingsOut(
        site_name=site.name,
        items=[
            FuelCvSettingOut.model_validate(row, from_attributes=True)
            for row in fuel_cv_settings(site.pk)
        ],
    )


# A site's energy for a month


class FuelEnergyOut(Schema):
    fuel_key: str
    fuel_name: str
    # Gaseous, Liquid or Solid fuels, Biofuel, Biomass, Biogas, or Unknown.
    category: str
    renewable: bool
    net: Decimal
    gross: Decimal
    # tCO2e of every entry of the fuel, those without energy included.
    emission: Decimal


class EnergyAnalyticsOut(Schema):
    """GJ to three decimals; net except `total_gross`."""

    site_name: str
    month: int
    year: int
    total_net: Decimal
    total_gross: Decimal
    non_renewable: Decimal
    fuel_combustion: Decimal
    purchased_energy: Decimal
    renewable: Decimal
    renewable_electricity: Decimal
    renewable_fuels: Decimal
    # Whether a fuel the site uses is counted with the site's own calorific value.
    custom_values: bool
    fuels: list[FuelEnergyOut]


@router.get(
    "/energy-analytics",
    response={200: EnergyAnalyticsOut, **ERRORS},
    operation_id="intensity_energy_analytics",
)
def site_energy_analytics(
    request: HttpRequest,
    site_id: Annotated[UUID, Query(alias="siteId")],
    month: Annotated[int, Query(ge=1, le=12)],
    year: Annotated[int, Query(ge=1900, le=2100)],
) -> EnergyAnalyticsOut:
    """The energy page (ADR 0036). Unlike the calorific value settings it checks that the site is
    assigned to the caller, which today's page left out."""
    user, org = _client(request)
    if not (feature_on(org, "ghg") and feature_on(org, "dashboards.environment.energy")):
        raise HttpError(403, "Feature unavailable")
    site = rules.live_site(org, site_id)
    if site is None:
        raise HttpError(404, "Site not found")
    if not rules.reaches(user, site.pk):
        raise HttpError(403, "You do not have access to this site.")
    found = energy_analytics(org, site.pk, month, year)
    names = labels.load(request_locale(request))
    return EnergyAnalyticsOut(
        site_name=site.name,
        month=month,
        year=year,
        total_net=found.total_net,
        total_gross=found.total_gross,
        non_renewable=found.non_renewable,
        fuel_combustion=found.fuel_combustion,
        purchased_energy=found.purchased_energy,
        renewable=found.renewable,
        renewable_electricity=found.renewable_electricity,
        renewable_fuels=found.renewable_fuels,
        custom_values=any(s.is_custom for s in fuel_cv_settings(site.pk)),
        fuels=[
            FuelEnergyOut(**{**asdict(f), "fuel_name": names.get(f.fuel_name, f.fuel_name)})
            for f in found.fuels
        ],
    )
