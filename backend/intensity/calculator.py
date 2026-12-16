"""calculateIntensityMetrics (intensity-calculator/index.ts:503-893): 26 metrics for an
organization, or one site, over a period.

value = numerator / denominator; None when either is missing or the denominator is 0. No
rounding: the screens show two decimals.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from typing import Final, Literal
from uuid import UUID

from intensity.models import OrgIntensityMetric, SiteOperationalMetric
from intensity.numerators import Numerators, Period, numerators
from orgs.models import MeasurementYear, Organization, Scope3Method

Category = Literal["GHG", "Energy", "Water", "Waste"]
Scope3Methodology = Literal["GHG Protocol", "DEFRA"]
DEFAULT_WASTE: Final = "waste_type_specific_method"
DEFAULT_SCOPE3: Final[Scope3Methodology] = "GHG Protocol"


@dataclass(frozen=True)
class Denominators:
    revenue: Decimal | None
    turnover: Decimal | None
    ppp_adjusted_revenue: Decimal | None
    revenue_currency: str | None
    employee_count: Decimal | None
    production_output: Decimal | None
    production_unit: str | None
    facility_area_sqm: Decimal | None


@dataclass(frozen=True)
class Metric:
    category: Category
    metric_name: str
    calculation: str
    value: Decimal | None
    unit: str
    numerator: Decimal | None
    denominator: Decimal | None

    @property
    def has_data(self) -> bool:
        return self.value is not None


@dataclass(frozen=True)
class Intensity:
    period: Period
    numerators: Numerators
    denominators: Denominators | None
    scope3_methodology: str
    waste_methodology: str
    metrics: list[Metric]

    @property
    def metrics_with_data(self) -> int:
        return sum(1 for metric in self.metrics if metric.has_data)

    @property
    def coverage_percentage(self) -> Decimal:
        if not self.metrics:
            return Decimal(0)
        return Decimal(self.metrics_with_data) / len(self.metrics) * 100


def measurement_period(year: int, financial: bool) -> Period:
    """getMeasurementPeriodRange: a financial year `year` runs April `year - 1` to March `year`
    (the "2025-26" option has value 2026); a calendar year January to December."""
    if financial:
        return Period(year - 1, 4, year, 3)
    return Period(year, 1, year, 12)


def is_financial(org: Organization, myear: str | None) -> bool:
    """`myear` cy or fy wins; otherwise the org's measurement year (O2 rule 3)."""
    if myear == "cy":
        return False
    if myear == "fy":
        return True
    return org.measurement_year == MeasurementYear.FINANCIAL


def scope3_methodology(org: Organization, asked: str | None) -> str:
    """An org set to one method always gets it; "both" takes the asked one (O2 rule 6)."""
    if org.scope_3_selection == Scope3Method.DEFRA:
        return "DEFRA"
    if org.scope_3_selection == Scope3Method.GHG_PROTOCOL:
        return "GHG Protocol"
    return asked or DEFAULT_SCOPE3


@dataclass(frozen=True)
class _DenominatorRow:
    revenue: Decimal | None
    turnover: Decimal | None
    ppp_adjusted_revenue: Decimal | None
    revenue_currency: str | None
    employee_count: int | None
    production_output: Decimal | None
    production_unit: str | None
    facility_area_sqm: Decimal | None


def _positive(total: Decimal) -> Decimal | None:
    return total if total > 0 else None


def aggregate(rows: Iterable[_DenominatorRow]) -> Denominators | None:
    """getOperationalMetricsAggregate (index.ts:365-424): money and output summed (None unless
    above 0), employees and area averaged over the rows that have them, currency and unit from the
    first row that has one. None when there are no rows."""
    listed = list(rows)
    if not listed:
        return None
    sums = {"revenue": Decimal(0), "turnover": Decimal(0), "ppp": Decimal(0), "output": Decimal(0)}
    employees: list[Decimal] = []
    areas: list[Decimal] = []
    currency: str | None = None
    unit: str | None = None
    for row in listed:
        for key, value in (
            ("revenue", row.revenue),
            ("turnover", row.turnover),
            ("ppp", row.ppp_adjusted_revenue),
            ("output", row.production_output),
        ):
            if value is not None:
                sums[key] += value
        if row.employee_count is not None:
            employees.append(Decimal(row.employee_count))
        if row.facility_area_sqm is not None:
            areas.append(row.facility_area_sqm)
        currency = currency or row.revenue_currency or None
        unit = unit or row.production_unit or None
    return Denominators(
        revenue=_positive(sums["revenue"]),
        turnover=_positive(sums["turnover"]),
        ppp_adjusted_revenue=_positive(sums["ppp"]),
        revenue_currency=currency,
        employee_count=sum(employees, Decimal(0)) / len(employees) if employees else None,
        production_output=_positive(sums["output"]),
        production_unit=unit,
        facility_area_sqm=sum(areas, Decimal(0)) / len(areas) if areas else None,
    )


def org_row(org: Organization, year: int, month: int) -> OrgIntensityMetric | None:
    """getOrgIntensityMetric: the row for the period start, newest `updated_at` first (E12)."""
    return (
        OrgIntensityMetric.objects.filter(org_id=org.pk, reporting_year=year, reporting_month=month)
        .order_by("-updated_at", "-id")
        .first()
    )


def _org_denominators(org: Organization, period: Period) -> Denominators | None:
    row = org_row(org, period.start_year, period.start_month)
    if row is None:
        return None
    return aggregate(
        [
            _DenominatorRow(
                revenue=row.revenue,
                turnover=row.turnover,
                ppp_adjusted_revenue=row.ppp_adjusted_revenue,
                revenue_currency=row.revenue_currency,
                employee_count=row.employee_count,
                production_output=row.production_output,
                production_unit=row.production_unit,
                facility_area_sqm=row.facility_area_sqm,
            )
        ]
    )


def _site_denominators(site_id: UUID, period: Period) -> Denominators | None:
    rows = (
        SiteOperationalMetric.objects.filter(site_id=site_id, deleted_at__isnull=True)
        .filter(period.filter("reporting_year", "reporting_month"))
        .order_by("reporting_year", "reporting_month", "id")
    )
    # Site rows have no floor area today: the calculator reads a dropped column (E20, kept).
    return aggregate(
        _DenominatorRow(
            revenue=row.revenue,
            turnover=row.turnover,
            ppp_adjusted_revenue=row.ppp_adjusted_revenue,
            revenue_currency=row.revenue_currency,
            employee_count=row.employee_count,
            production_output=row.production_output,
            production_unit=row.production_unit,
            facility_area_sqm=None,
        )
        for row in rows
    )


def _metric(
    category: Category,
    name: str,
    numerator: Decimal | None,
    denominator: Decimal | None,
    unit: str,
    calculation: str,
) -> Metric:
    value = (
        None
        if denominator is None or denominator == 0 or numerator is None
        else numerator / denominator
    )
    return Metric(category, name, calculation, value, unit, numerator, denominator)


def _metrics(
    n: Numerators, d: Denominators | None, scope3_method: str, waste_method: str
) -> list[Metric]:
    s12, energy, water = n.scope12, n.energy_gj, n.water
    s3 = n.scope3_protocol if scope3_method == "GHG Protocol" else n.scope3_defra
    # An unknown method has no total, so every waste metric is empty (O1 quirks).
    waste = n.waste.get(waste_method)
    currency = (d.revenue_currency if d else None) or "Currency"
    product = (d.production_unit if d else None) or "unit"
    revenue = d.revenue if d else None
    turnover = d.turnover if d else None
    ppp = d.ppp_adjusted_revenue if d else None
    output = d.production_output if d else None
    area = d.facility_area_sqm if d else None
    employees = d.employee_count if d else None
    s12_label = "(Scope 1 + Scope 2) tCO₂e"
    s3_label = f"(Scope 3 - {scope3_method}) tCO₂e"
    energy_label = "Total energy consumed (Renewable + Non renewable) (GJ)"
    fte = "Number of full-time employees"
    return [
        _metric(
            "GHG",
            "GHG per Revenue (Scope 1 + Scope 2)",
            s12,
            revenue,
            f"tCO₂e/{currency}",
            f"{s12_label} ÷ Revenue",
        ),
        _metric(
            "GHG",
            "GHG per Turnover (Scope 1 + Scope 2)",
            s12,
            turnover,
            f"tCO₂e/{currency}",
            f"{s12_label} ÷ Turnover",
        ),
        _metric(
            "GHG",
            "GHG per PPP-adjusted Revenue (Scope 1 + Scope 2)",
            s12,
            ppp,
            f"tCO₂e/{currency}",
            f"{s12_label} ÷ PPP-adjusted revenue",
        ),
        _metric(
            "GHG",
            "GHG per Unit of Product (Scope 1 + Scope 2)",
            s12,
            output,
            f"tCO₂e/{product}",
            f"{s12_label} ÷ Production volume",
        ),
        _metric(
            "GHG",
            "GHG per Employee (Scope 1 + Scope 2)",
            s12,
            employees,
            "tCO₂e/employee",
            f"{s12_label} ÷ {fte}",
        ),
        _metric(
            "GHG",
            f"GHG per Revenue (Scope 3 - {scope3_method})",
            s3,
            revenue,
            f"tCO₂e/{currency}",
            f"{s3_label} ÷ Revenue",
        ),
        _metric(
            "GHG",
            f"GHG per PPP-adjusted Revenue (Scope 3 - {scope3_method})",
            s3,
            ppp,
            f"tCO₂e/{currency}",
            f"{s3_label} ÷ PPP-adjusted revenue",
        ),
        _metric(
            "GHG",
            f"GHG per Unit of Product (Scope 3 - {scope3_method})",
            s3,
            output,
            f"tCO₂e/{product}",
            f"{s3_label} ÷ Production volume",
        ),
        _metric(
            "GHG",
            f"GHG per Employee (Scope 3 - {scope3_method})",
            s3,
            employees,
            "tCO₂e/employee",
            f"{s3_label} ÷ {fte}",
        ),
        _metric(
            "Energy",
            "Energy per Revenue",
            energy,
            revenue,
            f"GJ/{currency}",
            f"{energy_label} ÷ Revenue",
        ),
        _metric(
            "Energy",
            "Energy per Turnover",
            energy,
            turnover,
            f"GJ/{currency}",
            f"{energy_label} ÷ Turnover",
        ),
        _metric(
            "Energy",
            "Energy per PPP-adjusted Revenue",
            energy,
            ppp,
            f"GJ/{currency}",
            f"{energy_label} ÷ PPP-adjusted revenue",
        ),
        _metric(
            "Energy",
            "Energy per Unit of Product",
            energy,
            output,
            f"GJ/{product}",
            f"{energy_label} ÷ Production volume",
        ),
        _metric(
            "Energy",
            "Energy per Floor Area",
            energy,
            area,
            "GJ/m²",
            f"{energy_label} ÷ Total floor space",
        ),
        _metric(
            "Energy",
            "Energy per Employee",
            energy,
            employees,
            "GJ/employee",
            f"{energy_label} ÷ {fte}",
        ),
        _metric(
            "Water",
            "Water per Revenue",
            water,
            revenue,
            f"m³/{currency}",
            "Total water consumed ÷ Revenue",
        ),
        _metric(
            "Water",
            "Water per Turnover",
            water,
            turnover,
            f"m³/{currency}",
            "Total water consumed ÷ Turnover",
        ),
        _metric(
            "Water",
            "Water per PPP-adjusted Revenue",
            water,
            ppp,
            f"m³/{currency}",
            "Total water consumed ÷ PPP-adjusted revenue",
        ),
        _metric(
            "Water",
            "Water per Unit of Product",
            water,
            output,
            f"m³/{product}",
            "Total water consumed ÷ Production volume",
        ),
        _metric(
            "Water",
            "Water per Floor Area",
            water,
            area,
            "m³/m²",
            "Total water consumed ÷ Total floor space",
        ),
        _metric(
            "Water",
            "Water per Employee",
            water,
            employees,
            "m³/employee",
            f"Total water consumed ÷ {fte}",
        ),
        _metric(
            "Waste",
            "Waste per Revenue",
            waste,
            revenue,
            f"MT/{currency}",
            "Total waste generated ÷ Revenue",
        ),
        _metric(
            "Waste",
            "Waste per PPP-adjusted Revenue",
            waste,
            ppp,
            f"MT/{currency}",
            "Total waste generated ÷ PPP-adjusted revenue",
        ),
        _metric(
            "Waste",
            "Waste per Unit of Product",
            waste,
            output,
            f"MT/{product}",
            "Total waste generated ÷ Production volume",
        ),
        _metric(
            "Waste",
            "Waste per Floor Area",
            waste,
            area,
            "MT/m²",
            "Total waste generated ÷ Total floor space",
        ),
        _metric(
            "Waste",
            "Waste per Employee",
            waste,
            employees,
            "MT/employee",
            f"Total waste generated ÷ {fte}",
        ),
    ]


def calculate(
    org: Organization,
    period: Period,
    *,
    site_id: UUID | None = None,
    waste_methodology: str = DEFAULT_WASTE,
    scope3: str = DEFAULT_SCOPE3,
) -> Intensity:
    """The org's metrics (its `OrgIntensityMetric` row at the period start), or one site's (its
    operating figures over the period). Run in the org's scope. The caller checks that the site
    is the org's and reachable (E15: today's site query has no org filter)."""
    n = numerators(org, period, site_id)
    d = _org_denominators(org, period) if site_id is None else _site_denominators(site_id, period)
    return Intensity(
        period=period,
        numerators=n,
        denominators=d,
        scope3_methodology=scope3,
        waste_methodology=waste_methodology,
        metrics=_metrics(n, d, scope3, waste_methodology),
    )
