"""Organization intensity against the golden intensity file (build-plan M7; ADR 0019 tolerance;
skipped when GOLDEN_DIR is unset).

The file holds one row per org and financial year: the org's denominator row at April of the
start year (5 rows have one, 17 don't), the Scope 1 + 2 and Scope 3 numerators and their ratios.
Each of the 5 rows is seeded as an `OrgIntensityMetric` and the calculator must give the same
numerators and ratios, once with Scope 3 by DEFRA and once by GHG Protocol; the other 17 have
no denominator, so no metric has data. The file is B2's corrected one (see tests/golden_totals.py).
There is no Scope 3 per-turnover metric, so that ratio is skipped for both methods.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Final

import pytest
from django.db import transaction

from intensity.calculator import Intensity, calculate
from intensity.models import OrgIntensityMetric
from intensity.numerators import Period
from tenancy.scope import scoped
from tests.factories import org_scope
from tests.golden_totals import DETAIL, GOLDEN_DIR, Loaded, close, counted_detail, load, read

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.skipif(not GOLDEN_DIR, reason="GOLDEN_DIR (the golden export) not set"),
]

INTENSITY: Final = "ghg-intensity-by-org-financial-year.json"
# The golden ratio names and the calculator's metric names.
S12: Final = {
    "perRevenue": "GHG per Revenue (Scope 1 + Scope 2)",
    "perTurnover": "GHG per Turnover (Scope 1 + Scope 2)",
    "perPppRevenue": "GHG per PPP-adjusted Revenue (Scope 1 + Scope 2)",
    "perUnitOfProduct": "GHG per Unit of Product (Scope 1 + Scope 2)",
    "perEmployee": "GHG per Employee (Scope 1 + Scope 2)",
}


def _scope3(method: str) -> dict[str, str]:
    return {
        "perRevenue": f"GHG per Revenue (Scope 3 - {method})",
        "perPppRevenue": f"GHG per PPP-adjusted Revenue (Scope 3 - {method})",
        "perUnitOfProduct": f"GHG per Unit of Product (Scope 3 - {method})",
        "perEmployee": f"GHG per Employee (Scope 3 - {method})",
    }


S3_DEFRA: Final = _scope3("DEFRA")
S3_PROTOCOL: Final = _scope3("GHG Protocol")


@dataclass
class Result:
    golden: dict[str, Any]
    intensity: Intensity
    protocol: Intensity  # Scope 3 by GHG Protocol


def _seed(loaded: Loaded, row: dict[str, Any], start: int) -> None:
    inputs = row["inputs"]
    org = loaded.orgs[row["org"]]
    with scoped(org_scope(org)):
        OrgIntensityMetric.objects.create(
            org=org,
            reporting_year=start,
            reporting_month=4,
            revenue=inputs["revenue"],
            turnover=inputs["turnover"],
            ppp_adjusted_revenue=inputs["pppAdjustedRevenue"],
            production_output=inputs["productionOutput"],
            production_unit=(inputs["productionUnit"] or "")[:50] or None,
            employee_count=inputs["employees"],
            revenue_currency=inputs["revenueCurrency"],
        )


@pytest.fixture(scope="module")
def results(django_db_setup: Any, django_db_blocker: Any) -> Iterator[list[Result]]:
    with django_db_blocker.unblock(), transaction.atomic():
        loaded = load(counted_detail(read(DETAIL)))
        rows = read(INTENSITY)
        out = []
        for row in rows:
            start = int(row["financialYear"][3:7])
            if row["inputs"] is not None:
                _seed(loaded, row, start)
            org = loaded.orgs[row["org"]]
            with scoped(org_scope(org)):
                period = Period(start, 4, start + 1, 3)
                result = calculate(org, period, scope3="DEFRA")
                protocol = calculate(org, period, scope3="GHG Protocol")
            out.append(Result(row, result, protocol))
        yield out
        transaction.set_rollback(True)


def _metric(result: Intensity, name: str) -> Decimal | None:
    return next(m.value for m in result.metrics if m.metric_name == name)


def test_the_file_has_five_rows_with_inputs(results: list[Result]) -> None:
    assert len(results) == 22
    assert sum(r.golden["inputs"] is not None for r in results) == 5


def test_numerators_match(results: list[Result]) -> None:
    bad = []
    for r in results:
        key = (r.golden["org"][:10], r.golden["financialYear"])
        n = r.intensity.numerators
        # The file adds what exists, so no rows is 0; the calculator says None (no data).
        for name, new in (
            ("scope12", n.scope12),
            ("scope3Defra", n.scope3_defra),
            ("scope3GhgProtocol", n.scope3_protocol),
        ):
            old = r.golden["numerators"][name]
            if not close(new or Decimal(0), old):
                bad.append(f"{key} {name}: {new} != {old}")
    print(f"\nnumerators: {3 * len(results) - len(bad)} of {3 * len(results)} match")
    assert not bad, "\n".join(bad)


def test_ratios_match_where_the_org_had_inputs(results: list[Result]) -> None:
    compared, bad = 0, []
    for r in results:
        if r.golden["inputs"] is None:
            continue
        key = (r.golden["org"][:10], r.golden["financialYear"])
        for block, names, intensity in (
            ("scope12Intensity", S12, r.intensity),
            ("scope3DefraIntensity", S3_DEFRA, r.intensity),
            ("scope3GhgProtocolIntensity", S3_PROTOCOL, r.protocol),
        ):
            for ratio, metric in names.items():
                old = r.golden[block][ratio]
                new = _metric(intensity, metric)
                compared += 1
                if (old is None) != (new is None) or (
                    old is not None and new is not None and not close(new, old)
                ):
                    bad.append(f"{key} {block}.{ratio}: {new} != {old}")
    print(f"\nratios: {compared - len(bad)} of {compared} match")
    assert compared == 5 * 13
    assert not bad, "\n".join(bad)


def test_rows_without_inputs_have_no_data(results: list[Result]) -> None:
    without = [r for r in results if r.golden["inputs"] is None]

    assert len(without) == 17
    assert all(r.intensity.denominators is None for r in without)
    assert all(r.intensity.metrics_with_data == 0 for r in without)
