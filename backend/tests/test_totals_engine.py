"""The totals engine (build-plan M7; dashboard.md Calculations; A8 to A11; ADR 0016, 0019).

Pure tests feed detail rows to the engine; database tests check which rows reach it and how they
are grouped."""

from decimal import Decimal
from typing import Any

import pytest
from django.utils import timezone

from ghg.models import Entry
from ghg.totals import engine
from ghg.totals.protocol import pick_monthly_minimums
from ghg.totals.rows import DetailRow, detail_rows
from ghg.totals.window import Window
from orgs.models import Organization
from tenancy.scope import scoped
from tests.factories import make_org, make_site, org_scope
from tests.totals_factories import SITE_A, SITE_B, c_row, detail, q_row

D = Decimal

# The engine itself


def test_the_defra_worked_example_leaves_q19_out_and_keeps_it_as_avoided() -> None:
    # C8's worked example: Q1 10.5, Q4 4.5, Q6 5.0, Q19 2.0.
    t = engine.totals(
        [
            detail("Q1", "10.5"),
            detail("Q4", "4.5"),
            detail("Q6", "5.0", month=2),
            detail("Q19", "2.0"),
        ]
    )

    assert (t.scope1, t.scope2, t.scope3_defra) == (D("10.5"), D("4.5"), D("5.0"))
    assert t.total_defra == D("20.0")
    assert t.avoided == D("2.0")


def test_q19_is_avoided_whatever_scope_it_was_saved_with() -> None:
    t = engine.totals([detail("Q19", "2", scope="2"), detail("Q19", "3", scope="1")])

    assert (t.scope1, t.scope2, t.avoided, t.total_defra) == (D(0), D(0), D(5), D(0))


def test_only_scopes_1_2_and_3_add_up() -> None:
    # GetReportSummary.tsx:418-420: "4" and "Avoided" rows are in no total.
    t = engine.totals(
        [
            detail("Q2", "1", scope="1"),
            detail("Q9", "2", scope="4"),
            detail("Q9", "4", scope="Avoided"),
            detail("Q9", "8", scope="3"),
        ]
    )

    assert t.total_defra == D(9)
    assert t.defra_categories == {"Q9": D(8)}


def test_rows_add_into_the_scope_stored_on_them() -> None:
    # D13: the scope copied at save decides, not today's questions table.
    t = engine.totals([detail("Q6", "7", scope="1")])

    assert (t.scope1, t.scope3_defra) == (D(7), D(0))
    assert t.defra_categories == {}


def test_c_rows_are_told_apart_by_code_never_by_scope() -> None:
    # ADR 0019: a C row is GHG Protocol even under scope "3", a Q row never is.
    t = engine.totals(
        [
            detail("C1", "4", scope="3", method="spend"),
            detail("Q6", "5", scope="3"),
            detail("Q7", "6", scope="3-ghg"),
        ]
    )

    assert t.scope3_defra == D(5)
    assert t.scope3_protocol == D(4)
    assert list(t.protocol_categories) == ["C1"]


def test_the_protocol_worked_example_picks_the_lowest_method_per_site_month() -> None:
    # C3's example: picks 8.0, 3.0 and 5.0 (a 0 method is ignored).
    rows = [
        detail("C1", "12.0", site=SITE_A, month=3, method="spend-based"),
        detail("C1", "8.0", site=SITE_A, month=3, method="average-data"),
        detail("C1", "3.0", site=SITE_A, month=4, method="spend-based"),
        detail("C1", "0", site=SITE_B, month=3, method="average-data"),
        detail("C1", "5.0", site=SITE_B, month=3, method="spend-based"),
    ]
    t = engine.totals([*rows, detail("Q1", "10.5"), detail("Q4", "4.5")])

    c1 = t.protocol_categories["C1"]
    assert c1.emission == D("16.0")
    assert t.scope3_protocol == D("16.0")
    # C4: 10.5 + 4.5 + 16.0.
    assert t.total_protocol == D("31.0")
    assert [(m.method, m.emission, m.picked) for m in c1.methods] == [
        ("spend-based", D("20.0"), True),
        ("average-data", D("8.0"), True),
    ]


def test_rows_of_one_method_in_a_site_month_are_summed_before_the_pick() -> None:
    rows = [
        detail("C6", "2", method="distance"),
        detail("C6", "2", method="distance"),
        detail("C6", "3", method="spend"),
    ]

    assert engine.totals(rows).scope3_protocol == D(3)


def test_negatives_sum_into_their_method_and_never_win_on_their_own() -> None:
    # A9: the dashboard sums negatives; only a method total above 0 can be picked.
    rows = [
        detail("C4", "5", method="fuel"),
        detail("C4", "-4", method="fuel"),
        detail("C4", "3", method="spend"),
        detail("C4", "-2", month=2, method="spend"),
    ]
    t = engine.totals(rows)

    assert t.scope3_protocol == D(1)
    assert [(m.method, m.emission, m.picked) for m in t.protocol_categories["C4"].methods] == [
        ("fuel", D(1), True),
        ("spend", D(1), False),
    ]


def test_a_site_month_with_nothing_above_zero_adds_nothing() -> None:
    t = engine.totals([detail("C2", "0", method="a"), detail("C2", "-1", method="b")])

    assert t.scope3_protocol == 0
    assert t.protocol_categories["C2"].emission == 0


def test_on_a_tie_the_method_seen_first_is_picked() -> None:
    picks = pick_monthly_minimums([("k", "b", D(2)), ("k", "a", D(2))])

    assert (picks.total, picks.selected) == (D(2), {"b"})


def test_categories_are_never_compared_with_each_other() -> None:
    # The golden reports.mjs:34 bug ran the rule across all categories at once.
    rows = [detail("C1", "5", method="m"), detail("C6", "7", method="n")]

    assert engine.totals(rows).scope3_protocol == D(12)


def test_categories_come_in_question_order() -> None:
    t = engine.totals(
        [
            detail("Q16", "1"),
            detail("Q9", "1"),
            detail("Q9", "2", month=2),
            detail("C10", "1"),
            detail("C2", "1"),
        ]
    )

    assert t.defra_categories == {"Q9": D(3), "Q16": D(1)}
    assert list(t.protocol_categories) == ["C2", "C10"]


def test_nothing_is_rounded() -> None:
    # More digits than Decimal's default 28 would keep (ADR 0016).
    big = "123456789012345.000000000000000001"
    t = engine.totals([detail("Q1", big), detail("Q2", "0.000000000000000001")])

    assert t.scope1 == D("123456789012345.000000000000000002")
    assert t.total_defra == t.scope1


def test_no_rows_give_zeros() -> None:
    t = engine.totals([])

    assert (t.total_defra, t.total_protocol, t.avoided) == (D(0), D(0), D(0))
    assert (t.defra_categories, t.protocol_categories) == ({}, {})


def test_groupings_add_back_up_to_the_whole() -> None:
    rows = [
        detail("Q1", "1", year=2025, month=3),
        detail("Q1", "2", year=2025, month=4),
        detail("Q4", "4", year=2026, month=1, site=SITE_B),
        detail("C1", "8", year=2025, month=3, method="x"),
        detail("C1", "6", year=2025, month=3, method="y"),
        detail("C1", "5", year=2025, month=4, method="x"),
    ]

    years = engine.by_calendar_year(rows, [2024, 2025, 2026])
    fys = engine.by_financial_year(rows)
    months = engine.by_site_month(rows)

    assert years[2024] == engine.Totals()
    y2025, y2026 = years[2025], years[2026]
    assert (y2025.scope1, y2025.scope3_protocol, y2026.scope2) == (D(3), D(11), D(4))
    assert sorted(fys) == [2024, 2025]
    assert (fys[2024].scope1, fys[2024].scope3_protocol) == (D(1), D(6))
    assert (fys[2025].total_protocol, fys[2025].total_defra) == (D(11), D(6))
    assert months[(SITE_A, 2025, 3)].scope3_protocol == 6
    whole = engine.totals(rows)
    assert sum(t.scope3_protocol for t in months.values()) == whole.scope3_protocol == 11
    assert set(engine.by_site(rows)) == {SITE_A, SITE_B}


def test_monthly_cells_hold_q1_to_q5_and_q19_by_calendar_month() -> None:
    rows = [
        detail("Q1", "1", month=1),
        detail("Q3", "2", month=12),
        detail("Q4", "4", month=2),
        detail("Q19", "8", month=2),
        detail("Q19", "16", scope="1", month=3),
        # C5 FIX kept: a Scope 1 or 2 row of another code is in the totals, in no cell.
        detail("Q6", "32", scope="1"),
        detail("Q4", "64", scope="1"),
    ]
    cells = engine.monthly_cells(rows)

    assert set(cells) == {"Q1", "Q2", "Q3", "Q4", "Q5", "Q19"}
    assert cells["Q1"][0] == 1
    assert cells["Q3"][11] == 2
    assert cells["Q4"] == [0, 4] + [0] * 10
    assert cells["Q19"][1:3] == [8, 16]
    assert engine.totals(rows).scope1 == 99


def test_monthly_cells_by_year_keep_each_calendar_year_apart() -> None:
    rows = [detail("Q1", "1", year=2025, month=4), detail("Q1", "2", year=2026, month=4)]

    cells = engine.monthly_cells_by_year(rows, [2024, 2025, 2026])

    assert [cells[y]["Q1"][3] for y in (2024, 2025, 2026)] == [0, 1, 2]


def test_scope_cells_follow_the_totals_rules_month_by_month() -> None:
    rows = [
        detail("Q1", "1", month=1),
        detail("Q6", "32", scope="1", month=1),
        detail("Q4", "4", month=2),
        detail("Q4", "-1", month=2),
        detail("Q19", "8", month=2),
        detail("Q9", "5", month=3),
        detail("C1", "8", month=3, method="x"),
        detail("C1", "6", month=3, method="y"),
        detail("C1", "5", month=4, method="x"),
    ]

    cells = engine.scope_cells(rows)
    whole = engine.totals(rows)

    assert set(cells) == {"scope1", "scope2", "scope3Defra", "scope3Protocol"}
    # Every code of the scope counts, Q19 none, negatives sum, the lowest method per month.
    assert cells["scope1"][0] == 33
    assert cells["scope2"][1] == 3
    assert cells["scope3Defra"][2] == 5
    assert cells["scope3Protocol"][2:4] == [6, 5]
    assert sum(cells["scope1"]) == whole.scope1
    assert sum(cells["scope2"]) == whole.scope2
    assert sum(cells["scope3Defra"]) == whole.scope3_defra
    assert sum(cells["scope3Protocol"]) == whole.scope3_protocol


def test_scope_cells_by_year_keep_each_calendar_year_apart() -> None:
    rows = [detail("Q1", "1", year=2025, month=4), detail("Q1", "2", year=2026, month=4)]

    cells = engine.scope_cells_by_year(rows, [2024, 2025, 2026])

    assert [cells[y]["scope1"][3] for y in (2024, 2025, 2026)] == [0, 1, 2]


# Which rows reach the engine


def rows_of(org: Organization, *args: Any) -> list[DetailRow]:
    with scoped(org_scope(org)):
        return detail_rows(org, *args)


@pytest.mark.django_db
def test_rows_are_summed_per_site_question_and_month_skips_left_out() -> None:
    org = make_org()
    site = make_site(org)
    q_row(org, site, "Q1", "1.25")
    q_row(org, site, "Q1", "2.5")
    q_row(org, site, "Q1", None)
    q_row(org, site, "Q1", "4", month=2)

    rows = rows_of(org)

    assert [(r.question_code, r.month, r.entry_count, r.emission) for r in rows] == [
        ("Q1", 1, 2, D("3.75")),
        ("Q1", 2, 1, D("4")),
    ]
    assert rows[0].methodology is None


@pytest.mark.django_db
def test_c_rows_group_by_method_and_falsy_methods_are_default() -> None:
    org = make_org()
    site = make_site(org)
    c_row(org, site, "C1", "spend_based_method", "1")
    c_row(org, site, "C1", "spend_based_method", "2")
    c_row(org, site, "C1", "", "4")
    c_row(org, site, "C1", None, "8")
    c_row(org, site, "C1", ..., "16")
    c_row(org, site, "C1", "Default", "32")

    rows = rows_of(org)

    assert sorted((r.methodology, r.entry_count, r.emission) for r in rows) == [
        ("Default", 4, D(60)),
        ("spend_based_method", 2, D(3)),
    ]
    assert {r.scope for r in rows} == {"3-ghg"}


@pytest.mark.django_db
def test_maker_checker_counts_approved_rows_only() -> None:
    org = make_org(maker_checker_enabled=True)
    site = make_site(org)
    q_row(org, site, "Q1", "1")
    q_row(org, site, "Q1", "2", approval_status="review")
    q_row(org, site, "Q1", "4", approval_status="rejected")
    c_row(org, site, "C1", "a", "8", approval_status="review")

    assert engine.totals(rows_of(org)).total_protocol == D(1)

    off = make_org(maker_checker_enabled=False)
    other = make_site(off)
    q_row(off, other, "Q1", "1")
    q_row(off, other, "Q1", "2", approval_status="review")
    q_row(off, other, "Q1", "4", approval_status="rejected")

    assert engine.totals(rows_of(off)).scope1 == D(7)


@pytest.mark.django_db
def test_deleted_rows_and_locked_or_deleted_sites_count_for_nothing() -> None:
    org = make_org()
    live = make_site(org)
    locked = make_site(org, status="locked")
    gone = make_site(org, status="deleted")
    q_row(org, live, "Q1", "1")
    q_row(org, live, "Q1", "2", deleted_at=timezone.now())
    q_row(org, locked, "Q1", "4")
    q_row(org, gone, "Q1", "8")

    assert engine.totals(rows_of(org)).scope1 == D(1)


@pytest.mark.django_db
def test_rows_are_limited_to_the_sites_and_window_asked_for() -> None:
    org = make_org()
    a, b = make_site(org), make_site(org)
    q_row(org, a, "Q1", "1", year=2025, month=3)
    q_row(org, a, "Q1", "2", year=2025, month=4)
    q_row(org, a, "Q1", "4", year=2026, month=3)
    q_row(org, a, "Q1", "8", year=2026, month=4)
    q_row(org, b, "Q1", "16", year=2025, month=6)

    fy = Window.financial_year(2025)

    assert engine.totals(rows_of(org, None, fy)).scope1 == D(22)
    assert engine.totals(rows_of(org, [a.pk], fy)).scope1 == D(6)
    assert rows_of(org, []) == []


@pytest.mark.django_db
def test_another_orgs_rows_never_count() -> None:
    org, other = make_org(), make_org()
    q_row(other, make_site(other), "Q1", "5")

    with scoped(org_scope(org)):
        assert Entry.objects.count() == 0
    assert rows_of(org) == []
