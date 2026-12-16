"""The totals engine against the golden report totals (build-plan M7; ADR 0019 tolerance;
skipped when GOLDEN_DIR is unset).

Every undeleted golden entry is loaded once; the engine's detail rows, site-months and financial
years must give the detail, monthly and yearly files' keys, entry counts and amounts. GHG
Protocol figures are checked against B2's corrected files and against the rule rebuilt from the
detail file's own protocol rows.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

import pytest
from django.db import transaction

from ghg.totals import engine
from ghg.totals.rows import DetailRow, detail_rows
from ghg.totals.window import fy_label
from tenancy.scope import scoped
from tests.factories import org_scope
from tests.golden_totals import (
    DETAIL,
    GOLDEN_DIR,
    MONTHLY,
    YEARLY,
    Loaded,
    ProtocolExpected,
    close,
    counted_detail,
    load,
    protocol_expected,
    read,
)

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.skipif(not GOLDEN_DIR, reason="GOLDEN_DIR (the golden export) not set"),
]

Key = tuple[Any, ...]


@dataclass
class Golden:
    loaded: Loaded
    detail: list[dict[str, Any]]
    rows: dict[str, list[DetailRow]]
    protocol: ProtocolExpected


@pytest.fixture(scope="module")
def golden(django_db_setup: Any, django_db_blocker: Any) -> Iterator[Golden]:
    with django_db_blocker.unblock(), transaction.atomic():
        detail = counted_detail(read(DETAIL))
        loaded = load(detail)
        rows = {}
        for name, org in loaded.orgs.items():
            with scoped(org_scope(org)):
                rows[name] = detail_rows(org)
        yield Golden(loaded, detail, rows, protocol_expected(detail))
        transaction.set_rollback(True)


def mismatches(new: dict[Key, Decimal], old: dict[Key, Decimal]) -> list[str]:
    assert new.keys() == old.keys(), (
        f"only new: {sorted(new.keys() - old.keys())[:5]}; "
        f"only golden: {sorted(old.keys() - new.keys())[:5]}"
    )
    return [f"{k}: {new[k]} != {old[k]}" for k in old if not close(new[k], old[k])]


def report(name: str, total: int, bad: list[str]) -> None:
    print(f"\n{name}: {total - len(bad)} of {total} match")
    assert not bad, "\n".join(bad[:20])


def test_maker_checker_is_on_for_exactly_the_one_org_that_had_it(golden: Golden) -> None:
    assert sorted(golden.loaded.maker_checker.values()) == [False, False, True]


# Detail file


def test_defra_detail_rows_match(golden: Golden) -> None:
    names = golden.loaded.names
    new_count: dict[Key, int] = {}
    new: dict[Key, Decimal] = {}
    for org, rows in golden.rows.items():
        for r in rows:
            if r.is_defra:
                k = (org, names[r.site_id], r.scope, r.question_code, r.year, r.month)
                new_count[k], new[k] = r.entry_count, r.emission
    old: dict[Key, Decimal] = {}
    old_count: dict[Key, int] = {}
    for d in golden.detail:
        if d["method"] == "defra":
            k = (d["org"], d["site"], d["scope"], d["question"], d["year"], d["month"])
            old_count[k], old[k] = d["entryCount"], d["emission"]

    bad = mismatches(new, old)
    bad += [f"{k}: {new_count[k]} rows != {n}" for k, n in old_count.items() if new_count[k] != n]
    report("DEFRA detail rows", len(old), bad)


def test_protocol_detail_rows_match_per_category_and_month(golden: Golden) -> None:
    # The file hashes method names differently from the entries, so each category's site-month
    # is compared as its row count and its sorted per-method sums.
    names = golden.loaded.names
    new: dict[Key, tuple[int, list[Decimal]]] = {}
    for org, rows in golden.rows.items():
        for r in rows:
            if r.is_protocol:
                k = (org, names[r.site_id], r.question_code, r.year, r.month)
                count, sums = new.get(k, (0, []))
                new[k] = (count + r.entry_count, [*sums, r.emission])
    old: dict[Key, tuple[int, list[Decimal]]] = {}
    for d in golden.detail:
        if d["method"] == "ghg_protocol":
            k = (d["org"], d["site"], d["question"], d["year"], d["month"])
            count, sums = old.get(k, (0, []))
            old[k] = (count + d["entryCount"], [*sums, d["emission"]])

    assert new.keys() == old.keys()
    bad = []
    for k, (count, sums) in old.items():
        got_count, got = new[k]
        a, b = sorted(got), sorted(sums)
        if got_count != count or len(a) != len(b) or not all(map(close, a, b, strict=True)):
            bad.append(f"{k}: {got_count} {a} != {count} {b}")
    report("GHG Protocol detail groups", len(old), bad)


# Monthly file


def by_site_month(golden: Golden) -> dict[Key, engine.Totals]:
    names = golden.loaded.names
    return {
        (org, names[site], year, month): t
        for org, rows in golden.rows.items()
        for (site, year, month), t in engine.by_site_month(rows).items()
    }


def monthly_file(golden: Golden) -> dict[Key, dict[str, Any]]:
    """Rows only the left-out C-coded `entries` rows made are all zeros; they are dropped."""
    keys = {(d["org"], d["site"], d["year"], d["month"]) for d in golden.detail}
    out = {}
    for r in read(MONTHLY):
        k = (r["org"], r["site"], r["year"], r["month"])
        if k in keys:
            out[k] = r
        else:
            assert not any(r[f] for f in ("scope1", "scope2", "scope3Defra", "avoided"))
    return out


@pytest.mark.parametrize(
    ("field", "attr"),
    [
        ("scope1", "scope1"),
        ("scope2", "scope2"),
        ("scope3Defra", "scope3_defra"),
        ("avoided", "avoided"),
    ],
)
def test_monthly_defra_figures_match(golden: Golden, field: str, attr: str) -> None:
    old = {k: r[field] for k, r in monthly_file(golden).items()}
    new = {k: getattr(t, attr) for k, t in by_site_month(golden).items()}

    report(f"monthly {field}", len(old), mismatches(new, old))


def test_monthly_protocol_matches_the_rule_rebuilt_from_the_detail_file(golden: Golden) -> None:
    new = {k: t.scope3_protocol for k, t in by_site_month(golden).items()}
    old = {k: golden.protocol.monthly.get(k, Decimal(0)) for k in new}

    report("monthly scope3GhgProtocol (rebuilt)", len(old), mismatches(new, old))


def test_monthly_protocol_matches_the_files_own_figures(golden: Golden) -> None:
    old = {k: r["scope3GhgProtocol"] for k, r in monthly_file(golden).items()}
    new = {k: t.scope3_protocol for k, t in by_site_month(golden).items()}

    report("monthly scope3GhgProtocol (file)", len(old), mismatches(new, old))


# Yearly file


def by_financial_year(golden: Golden) -> dict[Key, engine.Totals]:
    return {
        (org, fy_label(start)): t
        for org, rows in golden.rows.items()
        for start, t in engine.by_financial_year(rows).items()
    }


def yearly_file(golden: Golden) -> dict[Key, dict[str, Any]]:
    keys = {(d["org"], d["financialYear"]) for d in golden.detail}
    out = {}
    for r in read(YEARLY):
        k = (r["org"], r["financialYear"])
        if k in keys:
            out[k] = r
        else:
            assert not any(r[f] for f in ("scope1", "scope2", "scope3Defra", "avoided"))
    return out


@pytest.mark.parametrize(
    ("field", "attr"),
    [
        ("scope1", "scope1"),
        ("scope2", "scope2"),
        ("scope3Defra", "scope3_defra"),
        ("totalDefra", "total_defra"),
        ("avoided", "avoided"),
    ],
)
def test_yearly_defra_figures_match(golden: Golden, field: str, attr: str) -> None:
    old = {k: r[field] for k, r in yearly_file(golden).items()}
    new = {k: getattr(t, attr) for k, t in by_financial_year(golden).items()}

    report(f"yearly {field}", len(old), mismatches(new, old))


def test_yearly_protocol_matches_the_rule_rebuilt_from_the_detail_file(golden: Golden) -> None:
    years = by_financial_year(golden)
    expected = golden.protocol

    s3 = {k: expected.yearly.get(k, Decimal(0)) for k in years}
    total = {k: t.scope1 + t.scope2 + s3[k] for k, t in years.items()}
    categories = {
        (*k, code): amount
        for k in years
        for code, amount in expected.yearly_categories.get(k, {}).items()
    }
    bad = mismatches({k: t.scope3_protocol for k, t in years.items()}, s3)
    bad += mismatches({k: t.total_protocol for k, t in years.items()}, total)
    bad += mismatches(
        {
            (*k, code): c.emission
            for k, t in years.items()
            for code, c in t.protocol_categories.items()
        },
        categories,
    )
    report("yearly GHG Protocol (rebuilt)", len(s3) + len(total) + len(categories), bad)


def test_yearly_protocol_matches_the_files_own_figures(golden: Golden) -> None:
    file = yearly_file(golden)
    years = by_financial_year(golden)

    bad = mismatches(
        {k: t.scope3_protocol for k, t in years.items()},
        {k: r["scope3GhgProtocol"] for k, r in file.items()},
    )
    bad += mismatches(
        {k: t.total_protocol for k, t in years.items()},
        {k: r["totalGhgProtocol"] for k, r in file.items()},
    )
    categories = {
        (*k, code): Decimal(category["total"])
        for k, r in file.items()
        for code, category in r["ghgProtocolByCategory"].items()
    }
    bad += mismatches(
        {
            (*k, code): c.emission
            for k, t in years.items()
            for code, c in t.protocol_categories.items()
        },
        categories,
    )
    report("yearly GHG Protocol (file)", 2 * len(file) + len(categories), bad)
