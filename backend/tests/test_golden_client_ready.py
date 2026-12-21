"""Client-ready report figures against the golden report totals (build-plan M8; ADR 0019
tolerance; skipped when GOLDEN_DIR is unset).

For each golden org, the client-ready report over its live sites and every financial year it can
offer (both Scope 3 methods, as the golden orgs are set) must give the yearly file's scope
totals, grand totals and avoided emissions.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

import pytest
from django.db import transaction

from reports import client_ready as cr
from reports.summary import PROTOCOL_SCOPE
from tenancy.scope import scoped
from tests.factories import org_scope
from tests.golden_totals import DETAIL, GOLDEN_DIR, YEARLY, close, counted_detail, load, read

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.skipif(not GOLDEN_DIR, reason="GOLDEN_DIR (the golden export) not set"),
]

Key = tuple[str, str]
FIELDS = (
    ("scope1", "1"),
    ("scope2", "2"),
    ("scope3Defra", "3"),
    ("scope3GhgProtocol", PROTOCOL_SCOPE),
)


@dataclass
class Golden:
    yearly: dict[Key, dict[str, Any]]
    reports: dict[Key, cr.YearReport]


@pytest.fixture(scope="module")
def golden(django_db_setup: Any, django_db_blocker: Any) -> Iterator[Golden]:
    with django_db_blocker.unblock(), transaction.atomic():
        detail = counted_detail(read(DETAIL))
        loaded = load(detail)
        live = {(r["org"], r["site"]) for r in detail}
        keys = {(d["org"], d["financialYear"]) for d in detail}
        yearly = {
            (r["org"], r["financialYear"]): r
            for r in read(YEARLY)
            if (r["org"], r["financialYear"]) in keys
        }
        reports: dict[Key, cr.YearReport] = {}
        for org_name, org in loaded.orgs.items():
            site_ids = [
                s.pk for key, s in loaded.sites.items() if key[0] == org_name and key in live
            ]
            if not site_ids:
                continue
            with scoped(org_scope(org)):
                sites = cr.resolve_sites(org, site_ids, None)
                offered = sorted(o.start_year for o in cr.financial_year_options(org, site_ids))
                for start in range(0, len(offered), cr.MAX_FINANCIAL_YEARS):
                    data = cr.build(
                        org, sites, offered[start : start + cr.MAX_FINANCIAL_YEARS], "both", ""
                    )
                    for year in data.years:
                        reports[(org_name, year.label)] = year
        yield Golden(yearly, reports)
        transaction.set_rollback(True)


def test_every_offered_year_is_in_the_yearly_file(golden: Golden) -> None:
    assert golden.reports
    assert set(golden.reports) <= set(golden.yearly)


def test_scope_totals_match_the_yearly_file(golden: Golden) -> None:
    bad = [
        f"{key} {field}: {year.scope_total(scope)} != {golden.yearly[key][field]}"
        for key, year in golden.reports.items()
        for field, scope in FIELDS
        if not close(year.scope_total(scope) or Decimal(0), Decimal(str(golden.yearly[key][field])))
    ]
    print(f"\nclient-ready scope totals: {len(golden.reports) * len(FIELDS) - len(bad)} match")
    assert not bad, "\n".join(bad[:20])


def test_grand_totals_and_avoided_match_the_yearly_file(golden: Golden) -> None:
    bad = []
    for key, year in golden.reports.items():
        row = golden.yearly[key]
        for field, value in (
            ("totalDefra", year.total_defra),
            ("totalGhgProtocol", year.total_ghg_protocol),
            ("avoided", year.avoided_emission),
        ):
            if not close(value, Decimal(str(row[field]))):
                bad.append(f"{key} {field}: {value} != {row[field]}")
    assert not bad, "\n".join(bad[:20])
