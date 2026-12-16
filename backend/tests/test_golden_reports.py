"""Report figures against the golden report totals (build-plan M8; ADR 0019 tolerance; skipped
when GOLDEN_DIR is unset).

The GHG report's summary for each golden org and financial year (all sites, both Scope 3
methods, as the golden orgs are set) must give the yearly file's scope totals, grand totals and
avoided emissions; GHG Protocol figures are B2's corrected ones.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

import pytest
from django.db import transaction

from ghg.totals.window import Window
from reports import summary
from tenancy.scope import scoped
from tests.factories import org_scope
from tests.golden_totals import (
    DETAIL,
    GOLDEN_DIR,
    YEARLY,
    Loaded,
    close,
    counted_detail,
    load,
    read,
)

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.skipif(not GOLDEN_DIR, reason="GOLDEN_DIR (the golden export) not set"),
]

Key = tuple[str, str]
FIELDS = (
    ("scope1", "1"),
    ("scope2", "2"),
    ("scope3Defra", "3"),
    ("scope3GhgProtocol", summary.PROTOCOL_SCOPE),
)


@dataclass
class Golden:
    loaded: Loaded
    yearly: dict[Key, dict[str, Any]]
    summaries: dict[Key, summary.Summary]


@pytest.fixture(scope="module")
def golden(django_db_setup: Any, django_db_blocker: Any) -> Iterator[Golden]:
    with django_db_blocker.unblock(), transaction.atomic():
        detail = counted_detail(read(DETAIL))
        loaded = load(detail)
        keys = {(d["org"], d["financialYear"]) for d in detail}
        yearly = {
            (r["org"], r["financialYear"]): r
            for r in read(YEARLY)
            if (r["org"], r["financialYear"]) in keys
        }
        summaries = {}
        for org_name, fy in yearly:
            org = loaded.orgs[org_name]
            start = int(fy.split()[1][:4])
            with scoped(org_scope(org)):
                summaries[(org_name, fy)] = summary.build(
                    org, None, Window.financial_year(start), "both"
                )
        yield Golden(loaded, yearly, summaries)
        transaction.set_rollback(True)


def _scope_total(s: summary.Summary, scope: str) -> Decimal:
    return next((t.total for t in s.scope_totals if t.scope == scope), Decimal(0))


def test_report_scope_totals_match_the_yearly_file(golden: Golden) -> None:
    bad = [
        f"{key} {field}: {_scope_total(golden.summaries[key], scope)} != {row[field]}"
        for key, row in golden.yearly.items()
        for field, scope in FIELDS
        if not close(_scope_total(golden.summaries[key], scope), Decimal(str(row[field])))
    ]
    print(f"\nreport scope totals: {len(golden.yearly) * len(FIELDS) - len(bad)} match")
    assert not bad, "\n".join(bad[:20])


def test_report_grand_totals_and_avoided_match_the_yearly_file(golden: Golden) -> None:
    bad = []
    for key, row in golden.yearly.items():
        t = golden.summaries[key].totals
        for field, value in (
            ("totalDefra", t.total_defra),
            ("totalGhgProtocol", t.total_protocol),
            ("avoided", t.avoided),
        ):
            if not close(value, Decimal(str(row[field]))):
                bad.append(f"{key} {field}: {value} != {row[field]}")
    assert not bad, "\n".join(bad[:20])


def test_every_counted_entry_is_listed_once_in_the_report(golden: Golden) -> None:
    counted = {key: sum(r.entry_count for r in s.rows) for key, s in golden.summaries.items()}
    listed = {
        key: sum(len(q.entries) for block in s.scopes for q in block.questions)
        for key, s in golden.summaries.items()
    }
    assert listed == counted
