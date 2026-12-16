"""The intensity calculator (intensity.md C1 to C4, E1 to E6, E20), on real Postgres."""

import math
from decimal import Decimal
from typing import Any

import pytest

from intensity.calculator import (
    Intensity,
    calculate,
    is_financial,
    measurement_period,
    scope3_methodology,
)
from intensity.energy import parse_float
from intensity.numerators import Period
from orgs.models import Organization
from sites.models import Site
from tenancy.scope import scoped
from tests.factories import (
    make_cv_override,
    make_entry,
    make_org,
    make_org_metric,
    make_site,
    make_site_metric,
    org_scope,
)

pytestmark = pytest.mark.django_db

FY26 = Period(2025, 4, 2026, 3)
CY25 = Period(2025, 1, 2025, 12)


@pytest.fixture
def org() -> Organization:
    return make_org()


@pytest.fixture
def site(org: Organization) -> Site:
    return make_site(org)


def entry(
    site: Site,
    code: str,
    emission: str | None = None,
    *,
    scope: str | None = None,
    year: int = 2025,
    month: int = 5,
    info: dict[str, Any] | None = None,
    **fields: Any,
) -> None:
    default_scope = "3-ghg" if code.startswith("C") else "1"
    make_entry(
        site.org,
        site,
        question_code=code,
        scope=scope or default_scope,
        year=year,
        month=month,
        emission=None if emission is None else Decimal(emission),
        info=info if info is not None else {},
        **fields,
    )


def run(org: Organization, period: Period = FY26, **kwargs: Any) -> Intensity:
    with scoped(org_scope(org)):
        return calculate(org, period, **kwargs)


def metric(result: Intensity, name: str) -> Any:
    return next(m for m in result.metrics if m.metric_name == name)


# Numerators (C3)


def test_scope12_adds_scope_1_and_2_without_q19_or_protocol_rows(site: Site) -> None:
    entry(site, "Q1", "10.5", scope="1")
    entry(site, "Q4", "4.25", scope="2")
    entry(site, "Q19", "100", scope="2")
    entry(site, "C1", "7", scope="3-ghg")
    entry(site, "Q9", "3", scope="3")
    entry(site, "Q2", None, scope="1")  # a skip counts nothing

    n = run(site.org).numerators

    assert n.scope12 == Decimal("14.75")
    assert n.scope3_defra == Decimal("3")


def test_scope12_and_defra_scope3_are_none_without_rows(org: Organization) -> None:
    n = run(org).numerators

    assert n.scope12 is None
    assert n.scope3_defra is None
    assert n.water is None
    assert n.energy_gj is None


def test_protocol_scope3_keeps_the_lowest_method_above_zero_per_site_month(site: Site) -> None:
    # intensity.md worked example 3: March 50 vs 30 keeps 30; April 40 vs 0 keeps 40.
    entry(site, "C1", "50", month=3, year=2026, info={"methodology": "spend_based_method"})
    entry(site, "C1", "30", month=3, year=2026, info={"methodology": "average_data_method"})
    entry(site, "C1", "40", month=4, info={"methodology": "spend_based_method"})
    entry(site, "C1", "0", month=4, info={"methodology": "average_data_method"})

    assert run(site.org).numerators.scope3_protocol == Decimal("70")


def test_protocol_scope3_adds_rows_of_one_method_and_compares_sites_apart(
    org: Organization,
) -> None:
    a, b = make_site(org), make_site(org)
    entry(a, "C6", "20", info={"methodology": "distance_based_method"})
    entry(a, "C6", "25", info={"methodology": "distance_based_method"})
    entry(a, "C6", "30", info={"methodology": "spend_based_method"})
    entry(b, "C6", "100", info={})  # no methodology: "Default"
    entry(b, "C7", "-5", info={"methodology": "x"})  # nothing above 0: no pick

    assert run(org).numerators.scope3_protocol == Decimal("130")


def test_protocol_scope3_is_zero_not_none_without_rows(org: Organization) -> None:
    # E4, kept: the GHG Protocol metrics then have data wherever a denominator exists.
    make_org_metric(org, revenue=Decimal(10))

    result = run(org)

    assert result.numerators.scope3_protocol == Decimal(0)
    assert metric(result, "GHG per Revenue (Scope 3 - GHG Protocol)").value == Decimal(0)


def test_water_is_the_q6_emission(site: Site) -> None:
    # E1, kept: labelled m³ but it is the emission of water supply.
    entry(site, "Q6", "0.1913", scope="3")
    entry(site, "Q6", "0.2", scope="3")

    assert run(site.org).numerators.water == Decimal("0.3913")


def test_rows_outside_the_period_or_of_locked_sites_do_not_count(org: Organization) -> None:
    site, locked = make_site(org), make_site(org, status="locked")
    entry(site, "Q1", "1", year=2026, month=3)  # in FY 2025-26
    entry(site, "Q1", "2", year=2025, month=3)  # FY 2024-25
    entry(site, "Q1", "4", year=2026, month=4)  # FY 2026-27
    entry(locked, "Q1", "8")
    entry(site, "Q1", "16", deleted_at="2025-06-01T00:00:00Z")

    assert run(org).numerators.scope12 == Decimal("1")


def test_maker_checker_counts_approved_rows_only(org: Organization) -> None:
    site = make_site(org)
    with scoped(org_scope(org)):
        Organization.objects.filter(pk=org.pk).update(maker_checker_enabled=True)
        org.refresh_from_db()
    entry(site, "Q1", "1")
    entry(site, "Q1", "2", approval_status="review")
    entry(site, "Q1", "4", approval_status="rejected")

    assert run(org).numerators.scope12 == Decimal("1")


def test_site_numerators_read_that_site_only(org: Organization) -> None:
    a, b = make_site(org), make_site(org)
    entry(a, "Q1", "1")
    entry(b, "Q1", "2")

    with scoped(org_scope(org)):
        result = calculate(org, FY26, site_id=a.pk)

    assert result.numerators.scope12 == Decimal("1")


# Energy (C3 "E", calculateEntriesEnergy)


def test_energy_counts_q1_q4_and_q19_rounded_per_row(site: Site) -> None:
    entry(site, "Q1", "1", info={"type": "gaseous_fuels_butane", "unit": "kg", "consumption": 1000})
    entry(site, "Q4", "1", scope="2", info={"unit": "kwh", "consumption": "1000000"})
    # Q19 is generation, still added (E2); any unit is read as kWh.
    entry(site, "Q19", "1", scope="2", info={"unit": "mwh", "consumption": "0.1"})

    # 1000 * 12.583 * 0.0036 = 45.2988 → 45.299; 3600; 0.1 * 0.0036 = 0.00036 → 0
    assert run(site.org).numerators.energy_gj == Decimal("3645.299")


def test_energy_drops_q2_and_never_reads_q5(site: Site) -> None:
    entry(site, "Q2", "1", info={"type": "petrol", "unit": "litres", "consumption": "40"})
    entry(site, "Q5", "1", scope="2", info={"unit": "kwh", "consumption": "1000"})

    assert run(site.org).numerators.energy_gj is None


def test_energy_uses_the_site_calorific_value(site: Site) -> None:
    info = {"type": "gaseous_fuels_natural_gas", "unit": "cubic_metres", "consumption": "1000"}
    entry(site, "Q1", "1", info=info)
    assert run(site.org).numerators.energy_gj == Decimal("36.682")

    make_cv_override(site, net_cv_value=Decimal("0.04"))

    assert run(site.org).numerators.energy_gj == Decimal("40.000")


def test_energy_applies_the_last_sites_override_to_every_site(org: Organization) -> None:
    # E3, kept: one site's override reaches another site's entries.
    a, b = make_site(org), make_site(org)
    info = {"type": "gaseous_fuels_natural_gas", "unit": "cubic_metres", "consumption": "1000"}
    entry(a, "Q1", "1", info=info)
    entry(b, "Q1", "1", info=info)
    make_cv_override(b, net_cv_value=Decimal("0.05"))

    assert run(org).numerators.energy_gj == Decimal("100.000")


def test_energy_is_none_when_a_row_is_not_a_number(site: Site) -> None:
    entry(site, "Q4", "1", scope="2", info={"consumption": "1000"})
    entry(site, "Q4", "1", scope="2", info={"consumption": "abc"})

    assert run(site.org).numerators.energy_gj is None


def test_energy_skips_rows_without_fuel_unit_or_positive_consumption(site: Site) -> None:
    entry(site, "Q1", "1", info={"unit": "kg", "consumption": "10"})
    entry(site, "Q1", "1", info={"type": "gaseous_fuels_butane", "consumption": "10"})
    entry(site, "Q4", "1", scope="2", info={"consumption": "-5"})

    assert run(site.org).numerators.energy_gj is None


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("12.5kg", 12.5),
        ("  -.5", -0.5),
        ("1e3x", 1000.0),
        ("Infinity", math.inf),
        ("", 0.0),
        (None, 0.0),
        (Decimal("7.25"), 7.25),
        ("0x10", 0.0),
    ],
)
def test_parse_float_reads_the_numeric_prefix(raw: Any, expected: float) -> None:
    assert parse_float(raw) == expected


def test_parse_float_without_a_number_is_nan() -> None:
    assert math.isnan(parse_float("kg"))
    assert math.isnan(parse_float(True))


# Waste (C3 "T")


def test_waste_sums_the_field_of_each_rows_method(site: Site) -> None:
    ws = "waste_type_specific_method"
    entry(site, "C5", "1", info={"methodology": ws, "ws_consumption": "90"})
    entry(site, "C5", "1", info={"methodology": ws, "ws_consumption": 30})
    entry(site, "C5", "1", info={"methodology": ws, "ws_consumption": ""})  # NULLIF: no value
    entry(site, "C5", "1", info={"methodology": "supplier_specific_method", "ws_consumption": 5})
    entry(
        site,
        "C5",
        "1",
        info={"methodology": "average_data_method", "ad_quantity_of_waste": "1.23456"},
    )

    waste = run(site.org).numerators.waste

    assert waste == {
        ws: Decimal("120"),
        "supplier_specific_method": None,
        "average_data_method": Decimal("1.2346"),
    }


def test_waste_of_zero_is_data(site: Site) -> None:
    # The driver returns the sum as "0.0000", which is truthy, so 0 is kept (spec E5 corrected).
    entry(site, "C5", "1", info={"methodology": "waste_type_specific_method", "ws_consumption": 0})
    make_org_metric(site.org, revenue=Decimal(10))

    result = run(site.org)

    assert metric(result, "Waste per Revenue").value == Decimal(0)


def test_waste_text_casts_like_mysql(site: Site) -> None:
    ws = "waste_type_specific_method"
    entry(site, "C5", "1", info={"methodology": ws, "ws_consumption": " 12abc"})
    entry(site, "C5", "1", info={"methodology": ws, "ws_consumption": "abc"})
    entry(site, "C5", "1", info={"methodology": ws, "ws_consumption": None})

    assert run(site.org).numerators.waste[ws] == Decimal("12")


def test_an_unknown_waste_method_leaves_every_waste_metric_empty(site: Site) -> None:
    entry(site, "C5", "1", info={"methodology": "waste_type_specific_method", "ws_consumption": 9})
    make_org_metric(site.org, revenue=Decimal(10))

    result = run(site.org, waste_methodology="landfill")

    assert all(not m.has_data for m in result.metrics if m.category == "Waste")


# Denominators (C4)


def test_org_denominators_come_from_the_row_at_the_period_start(org: Organization) -> None:
    make_org_metric(org, reporting_month=1, revenue=Decimal(999))  # a CY row: E6, not read
    make_org_metric(org, revenue=Decimal(100), employee_count=4)
    newer = make_org_metric(org, revenue=Decimal(200), employee_count=8)

    d = run(org).denominators

    assert d is not None
    assert d.revenue == Decimal(200)
    assert d.employee_count == Decimal(8)
    assert newer.reporting_month == 4


def test_zero_money_is_no_denominator_but_zero_employees_divides_by_nothing(
    site: Site,
) -> None:
    entry(site, "Q1", "5")
    make_org_metric(site.org, revenue=Decimal(0), employee_count=0, turnover=Decimal(-1))

    result = run(site.org)

    assert result.denominators is not None
    assert result.denominators.revenue is None
    assert result.denominators.turnover is None
    assert result.denominators.employee_count == Decimal(0)
    assert metric(result, "GHG per Employee (Scope 1 + Scope 2)").value is None


def test_site_denominators_add_money_and_average_employees(site: Site) -> None:
    # Worked example: April to June revenue 10, 12, 8; employees 100, 110, 120.
    for month, revenue, staff in ((4, 10, 100), (5, 12, 110), (6, 8, 120)):
        make_site_metric(
            site,
            reporting_month=month,
            revenue=Decimal(revenue),
            employee_count=staff,
            revenue_currency="" if month == 4 else "INR",
        )
    make_site_metric(site, reporting_month=7, revenue=Decimal(1000), deleted_at="2025-08-01T00:00Z")
    make_site_metric(site, reporting_year=2024, reporting_month=12, revenue=Decimal(1000))
    entry(site, "Q1", "66")

    with scoped(org_scope(site.org)):
        result = calculate(site.org, FY26, site_id=site.pk)

    d = result.denominators
    assert d is not None
    assert d.revenue == Decimal(30)
    assert d.employee_count == Decimal(110)
    assert d.revenue_currency == "INR"
    assert metric(result, "GHG per Revenue (Scope 1 + Scope 2)").value == Decimal("2.2")


def test_site_floor_area_metrics_never_have_data(site: Site) -> None:
    # E20, kept: the calculator reads a column site rows no longer have.
    with scoped(org_scope(site.org)):
        Site.objects.filter(pk=site.pk).update(facility_area_sqm=Decimal(5000))
    entry(site, "Q6", "1", scope="3")
    make_site_metric(site, revenue=Decimal(1))

    with scoped(org_scope(site.org)):
        result = calculate(site.org, FY26, site_id=site.pk)

    assert metric(result, "Water per Floor Area").value is None
    assert metric(result, "Water per Revenue").value == Decimal(1)


# Metric rows and coverage (C1)


def test_worked_example_one(org: Organization) -> None:
    site = make_site(org)
    entry(site, "Q1", "1200.5", year=2025, month=6)
    make_org_metric(
        org,
        reporting_month=1,
        revenue=Decimal(500),
        revenue_currency="INR",
        turnover=Decimal(450),
        facility_area_sqm=Decimal(12000),
        employee_count=250,
        production_output=Decimal(80000),
        production_unit="MT",
    )
    entry(site, "Q4", "1", scope="2", info={"unit": "kwh", "consumption": "1000000"})

    result = run(org, CY25)

    per_revenue = metric(result, "GHG per Revenue (Scope 1 + Scope 2)")
    assert per_revenue.value == Decimal("1201.5") / 500
    assert per_revenue.unit == "tCO₂e/INR"
    assert metric(result, "Energy per Floor Area").value == Decimal("0.3")
    assert metric(result, "Energy per Unit of Product").unit == "GJ/MT"
    assert metric(result, "GHG per PPP-adjusted Revenue (Scope 1 + Scope 2)").value is None


def test_twenty_six_metrics_and_coverage(org: Organization) -> None:
    site = make_site(org)
    entry(site, "Q1", "1")
    entry(site, "Q9", "1", scope="3")
    entry(site, "Q6", "1", scope="3")
    entry(site, "Q4", "1", scope="2", info={"consumption": "1000"})
    entry(site, "C5", "1", info={"methodology": "waste_type_specific_method", "ws_consumption": 3})
    make_org_metric(
        org,
        revenue=Decimal(1),
        turnover=Decimal(1),
        facility_area_sqm=Decimal(1),
        employee_count=1,
        production_output=Decimal(1),
    )

    result = run(org)

    assert len(result.metrics) == 26
    assert [m.category for m in result.metrics].count("GHG") == 9
    # Worked example 5: only the five PPP metrics lack a denominator.
    assert result.metrics_with_data == 21
    assert result.coverage_percentage == Decimal(21) / 26 * 100


def test_units_fall_back_without_a_row(org: Organization) -> None:
    result = run(org)

    assert result.denominators is None
    assert metric(result, "GHG per Revenue (Scope 1 + Scope 2)").unit == "tCO₂e/Currency"
    assert metric(result, "Energy per Unit of Product").unit == "GJ/unit"
    assert result.metrics_with_data == 0
    assert result.coverage_percentage == 0


def test_scope3_metrics_follow_the_method(site: Site) -> None:
    entry(site, "Q9", "8", scope="3")
    entry(site, "C1", "2", info={"methodology": "spend_based_method"})
    make_org_metric(site.org, revenue=Decimal(2))

    defra = run(site.org, scope3="DEFRA")
    protocol = run(site.org)

    assert metric(defra, "GHG per Revenue (Scope 3 - DEFRA)").value == Decimal(4)
    assert metric(protocol, "GHG per Revenue (Scope 3 - GHG Protocol)").value == Decimal(1)
    assert metric(protocol, "GHG per Revenue (Scope 3 - GHG Protocol)").calculation == (
        "(Scope 3 - GHG Protocol) tCO₂e ÷ Revenue"
    )


# Period and method choice (C2, O2)


def test_financial_year_is_named_by_its_end() -> None:
    assert measurement_period(2026, financial=True) == Period(2025, 4, 2026, 3)
    assert measurement_period(2025, financial=False) == Period(2025, 1, 2025, 12)


def test_myear_overrides_the_org_setting() -> None:
    fy_org = Organization(measurement_year="Financial Year")
    cy_org = Organization(measurement_year="Calendar Year")

    assert is_financial(fy_org, None)
    assert not is_financial(fy_org, "cy")
    assert is_financial(cy_org, "fy")
    assert not is_financial(cy_org, "other")


@pytest.mark.parametrize(
    ("selection", "asked", "expected"),
    [
        ("defra", "GHG Protocol", "DEFRA"),
        ("ghg_protocol", "DEFRA", "GHG Protocol"),
        ("both", "DEFRA", "DEFRA"),
        ("both", None, "GHG Protocol"),
    ],
)
def test_scope3_method_choice(selection: str, asked: str | None, expected: str) -> None:
    assert scope3_methodology(Organization(scope_3_selection=selection), asked) == expected
