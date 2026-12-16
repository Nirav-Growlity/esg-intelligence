"""The lookup's rules on small made-up sets: fallback years, GHG Protocol exact years and the
India CEA injection (factors.md, "CEA (India grid, financial year)")."""

from decimal import Decimal
from typing import Any

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction

from audit.models import AuditLog
from factors.lookup import resolve
from factors.models import Method, YearSetStatus
from tenancy.scope import Scope, scoped
from tests.factories import cea, fy, make_set

pytestmark = pytest.mark.django_db

INDIA = {"country_india": {"kwh": ("kWh", {"defra": ("Defra", "0.5")})}}


def india(question: str, year: int, month: int | None = None, bulk: bool = False) -> Any:
    resolved = resolve(Method.DEFRA, question, year, month, bulk)
    assert resolved is not None
    return resolved.factors["country_india"]["kwh"]["source"]


# Fallback and exact years


def test_defra_uses_the_latest_published_set_at_or_before_the_year() -> None:
    make_set("Q1", 2025, {"fuel": {"litres": ("Litres", {"defra": ("Defra 2025", "1.1")})}})
    make_set("Q1", 2026, {"fuel": {"litres": ("Litres", {"defra": ("Defra 2026", "1.2")})}})
    make_set(
        "Q1",
        2027,
        {"fuel": {"litres": ("Litres", {"defra": ("Draft", "9")})}},
        status=YearSetStatus.DRAFT,
    )

    later = resolve(Method.DEFRA, "Q1", 2030)
    exact = resolve(Method.DEFRA, "Q1", 2025)

    assert later is not None
    assert later.year == 2026
    assert later.factors["fuel"]["litres"]["source"]["defra"]["factor"] == Decimal("1.2")
    assert exact is not None
    assert exact.year == 2025
    assert resolve(Method.DEFRA, "Q1", 2024) is None


def test_ghg_protocol_takes_the_exact_year_only() -> None:
    make_set("C1", 2025, {"spend": {"usd": ("USD", {"epa_1": ("EPA 1", "0.3")})}}, method="ghgp")

    found = resolve(Method.GHGP, "C1", 2025)

    assert found is not None
    assert found.year == 2025
    assert resolve(Method.GHGP, "C1", 2026) is None
    assert resolve(Method.GHGP, "C1", 2024) is None


def test_factors_keep_their_positions_and_nulls() -> None:
    make_set(
        "Q3",
        2025,
        {
            "zeta": {"kg": ("kg", {"b": ("B", "2"), "a": ("A", None)}), "g": ("g", {})},
            "alpha": {"kg": ("kg", {"x": ("X", "0.000001234")})},
        },
    )

    resolved = resolve(Method.DEFRA, "Q3", 2025)

    assert resolved is not None
    assert list(resolved.factors) == ["zeta", "alpha"]
    assert list(resolved.factors["zeta"]) == ["kg", "g"]
    assert list(resolved.factors["zeta"]["kg"]["source"]) == ["b", "a"]
    assert resolved.factors["zeta"]["kg"]["source"]["a"] == {"name": "A", "factor": None}
    assert resolved.factors["zeta"]["g"] == {"label": "g", "source": {}}
    assert resolved.factors["alpha"]["kg"]["source"]["x"]["factor"] == Decimal("0.000001234")


# CEA


def test_cea_defaults_to_april_of_the_form_year() -> None:
    make_set("Q4", 2030, INDIA)
    fy(2029, "0.5")
    fy(2030, "0.6")

    assert india("Q4", 2030)["cea"] == {"name": "CEA FY2030-31", "factor": Decimal("0.6")}
    assert india("Q4", 2030, 2)["cea"] == {"name": "CEA FY2029-30", "factor": Decimal("0.5")}


def test_cea_looks_up_the_entry_month_in_the_form_year() -> None:
    make_set("Q4", 2031, INDIA)
    fy(2030, "0.6")
    fy(2031, "0.58")

    assert india("Q4", 2031, 3)["cea"]["name"] == "CEA FY2030-31"
    assert india("Q4", 2031, 4)["cea"]["name"] == "CEA FY2031-32"


def test_cea_is_appended_after_the_stored_sources() -> None:
    make_set("Q4", 2030, INDIA)
    fy(2030, "0.6")

    assert list(india("Q4", 2030)) == ["defra", "cea"]


def test_cea_overwrites_a_stored_cea_source_in_its_position() -> None:
    stored = {"country_india": {"kwh": ("kWh", {"cea": ("Stored", "0.9"), "defra": ("D", "1")})}}
    make_set("Q4", 2030, stored)
    fy(2030, "0.6")

    sources = india("Q4", 2030)

    assert list(sources) == ["cea", "defra"]
    assert sources["cea"] == {"name": "CEA FY2030-31", "factor": Decimal("0.6")}


def test_a_stored_cea_source_stays_when_no_row_matches() -> None:
    stored = {"country_india": {"kwh": ("kWh", {"cea": ("Stored", "0.9")})}}
    make_set("Q4", 2030, stored)

    assert india("Q4", 2030)["cea"] == {"name": "Stored", "factor": Decimal("0.9")}


def test_bulk_groups_months_by_period_with_the_active_month_as_cea() -> None:
    make_set("Q4", 2031, INDIA)
    fy(2030, "0.6")
    fy(2031, "0.58")

    sources = india("Q4", 2031, 5, bulk=True)

    assert list(sources) == ["defra", "cea", "cea_0"]
    assert sources["cea"] == {
        "name": "CEA FY2031-32",
        "factor": Decimal("0.58"),
        "applicableMonths": ["Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    }
    assert sources["cea_0"] == {
        "name": "CEA FY2030-31",
        "factor": Decimal("0.6"),
        "applicableMonths": ["Jan", "Feb", "Mar"],
    }


def test_bulk_numbers_the_other_groups_from_january() -> None:
    make_set("Q4", 2031, INDIA)
    cea("P1", "0.1", (2030, 4), (2031, 2))
    cea("P2", "0.2", (2031, 3), (2031, 6))
    cea("P3", "0.3", (2031, 7), (None, None))

    sources = india("Q4", 2031, 8, bulk=True)

    # `cea` was set first from the entry month; the group assignment keeps its place.
    assert list(sources) == ["defra", "cea", "cea_0", "cea_1"]
    assert sources["cea_0"]["applicableMonths"] == ["Jan", "Feb"]
    assert sources["cea_1"]["applicableMonths"] == ["Mar", "Apr", "May", "Jun"]
    assert sources["cea"]["name"] == "CEA P3"


def test_bulk_with_no_row_for_the_active_month_numbers_every_group() -> None:
    make_set("Q4", 2031, INDIA)
    cea("P1", "0.1", (2031, 1), (2031, 2))

    sources = india("Q4", 2031, bulk=True)

    assert list(sources) == ["defra", "cea_0"]


def test_no_cea_on_a_fallback_year() -> None:
    make_set("Q4", 2030, INDIA)
    fy(2030, "0.6")

    resolved = resolve(Method.DEFRA, "Q4", 2031, 1)

    assert resolved is not None
    assert resolved.year == 2030
    assert list(resolved.factors["country_india"]["kwh"]["source"]) == ["defra"]


def test_q19_reads_the_q4_rows() -> None:
    make_set("Q19", 2030, INDIA)
    fy(2030, "0.6")
    cea("Q19 own", "0.1", (2030, 1), (2030, 12), question="Q19")

    assert india("Q19", 2030)["cea"]["name"] == "CEA FY2030-31"


def test_no_cea_outside_q4_and_q19_or_without_india_kwh() -> None:
    make_set("Q5", 2030, INDIA)
    make_set("Q4", 2030, {"country_india": {"mwh": ("MWh", {"defra": ("D", "1")})}})
    fy(2030, "0.6")

    assert list(india("Q5", 2030)) == ["defra"]
    resolved = resolve(Method.DEFRA, "Q4", 2030)
    assert resolved is not None
    assert "kwh" not in resolved.factors["country_india"]


def test_inactive_rows_are_ignored() -> None:
    make_set("Q4", 2030, INDIA)
    fy(2030, "0.6", active=False)

    assert "cea" not in india("Q4", 2030)


def test_an_end_year_with_no_end_month_matches_only_earlier_years() -> None:
    make_set("Q4", 2030, INDIA)
    make_set("Q4", 2031, INDIA)
    cea("Open month", "0.6", (2030, 4), (2031, None))

    assert india("Q4", 2030, 12)["cea"]["name"] == "CEA Open month"
    assert "cea" not in india("Q4", 2031, 1)


def test_an_open_end_year_ignores_its_end_month() -> None:
    make_set("Q4", 2040, INDIA)
    cea("Open", "0.6", (2030, 4), (None, 3))

    assert india("Q4", 2040, 12)["cea"]["name"] == "CEA Open"


def test_the_database_refuses_overlapping_active_rows() -> None:
    fy(2030, "0.6")
    fy(2031, "0.58")  # starts the month after the first ends
    fy(2030, "0.1", active=False)
    cea("Never matches", "0.2", (2030, 6), (2030, None))  # empty window

    with pytest.raises(IntegrityError), transaction.atomic():
        cea("Overlap", "0.7", (2031, 3), (2031, 3))
    with pytest.raises(IntegrityError), transaction.atomic():
        cea("Open overlap", "0.7", (2031, 6), (None, None))


def test_an_end_year_with_no_end_month_ends_the_december_before() -> None:
    cea("Open month", "0.6", (2030, 4), (2031, None))
    cea("Next", "0.5", (2031, 1), (2031, 12))

    with pytest.raises(IntegrityError), transaction.atomic():
        cea("Clash", "0.5", (2030, 12), (2030, 12))


def test_the_import_command_refuses_when_factor_data_exists() -> None:
    make_set("Q1", 2025, {})

    with pytest.raises(CommandError, match="already exists"):
        call_command("import_factor_export")

    with scoped(Scope(kind="platform")):
        assert not AuditLog.objects.filter(module="emission_factors").exists()
