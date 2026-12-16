"""The environmental totals intensity divides (intensity.md C3), over the rows that count
(`ghg.totals.rows.counted_entries`: live sites, approved only under maker-checker).

DEFRA (Q) and GHG Protocol (C) rows share `ghg_entry`; they are told apart by code family
(ADR 0019), never by scope. Sums are exact `Decimal`.
"""

import re
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Any, Final
from uuid import UUID

from django.db.models import Q, QuerySet, Sum

from ghg.calc import jsnum
from ghg.fields import exact_dumps
from ghg.models import Entry
from ghg.totals.protocol import pick_monthly_minimums
from ghg.totals.rows import DEFRA_CODES, EXACT, PROTOCOL_CODES, counted_entries
from intensity.energy import FETCHED_CODES, EnergyRow, total_energy
from orgs.models import Organization
from sites.cv_overrides import merged_overrides

# The info field each waste method sums (index.ts:441-468).
WASTE_FIELDS: Final = {
    "waste_type_specific_method": "ws_consumption",
    "supplier_specific_method": "ss_quantity_of_waste",
    "average_data_method": "ad_quantity_of_waste",
}


@dataclass(frozen=True)
class Period:
    """Months from start to end, both included; the day is never used (intensity.md C2)."""

    start_year: int
    start_month: int
    end_year: int
    end_month: int

    def filter(self, year: str = "year", month: str = "month") -> Q:
        after_start = Q(**{f"{year}__gt": self.start_year}) | Q(
            **{year: self.start_year, f"{month}__gte": self.start_month}
        )
        before_end = Q(**{f"{year}__lt": self.end_year}) | Q(
            **{year: self.end_year, f"{month}__lte": self.end_month}
        )
        return after_start & before_end


@dataclass(frozen=True)
class Numerators:
    scope12: Decimal | None
    scope3_protocol: Decimal
    scope3_defra: Decimal | None
    energy_gj: Decimal | None
    water: Decimal | None
    # Per waste method (WASTE_FIELDS keys); None when no row carries the method's field.
    waste: dict[str, Decimal | None]


def _sum(rows: QuerySet[Entry]) -> Decimal | None:
    total: Decimal | None = rows.filter(emission__isnull=False).aggregate(t=Sum("emission"))["t"]
    return total


def scope3_protocol(rows: QuerySet[Entry]) -> Decimal:
    """The lowest-method rule (`ghg.totals.protocol`): per category and site-month, rows are added
    by method, the smallest method total above 0 is kept, and the picks are added. 0, not None,
    when there are no rows (E4, kept)."""
    picks = pick_monthly_minimums(
        ((code or "C1", site_id, year, month), _method(info), emission or Decimal(0))
        for site_id, code, year, month, info, emission in (
            rows.filter(PROTOCOL_CODES, emission__isnull=False)
            .order_by("id")
            .values_list("site_id", "question_code", "year", "month", "info", "emission")
        )
    )
    return picks.total


def _method(info: Any) -> str:
    """`info.methodology` when truthy, else "Default" (index.ts:162-169)."""
    methodology = info.get("methodology") if isinstance(info, dict) else None
    return _method_key(methodology) if jsnum.truthy(methodology) else "Default"


def _method_key(value: Any) -> str:
    # Today's map keys keep the JSON value; text stays text, anything else its JSON form.
    return value if isinstance(value, str) else exact_dumps(value)


# MySQL's string to DECIMAL cast takes the longest numeric prefix after leading spaces; text
# with none casts to 0 (with a warning, not an error, in a SELECT).
_MYSQL_NUMBER: Final = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?", re.ASCII)
_DECIMAL_20_4_MAX: Final = Decimal("9999999999999999.9999")


def _mysql_text(value: Any) -> str:
    """JSON_UNQUOTE(JSON_EXTRACT(info, '$.field')) of a present key."""
    if isinstance(value, str):
        return value
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return repr(value)
    return exact_dumps(value)


def _mysql_decimal(value: Any) -> Decimal | None:
    """CAST(NULLIF(<text>, '') AS DECIMAL(20,4)): None for '', else rounded half away from zero
    to four places and held to the column's range."""
    text = _mysql_text(value)
    if text == "":
        return None
    match = _MYSQL_NUMBER.match(text.lstrip(" \t\n\r"))
    number = Decimal(match.group(0)) if match else Decimal(0)
    number = number.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    return max(-_DECIMAL_20_4_MAX, min(_DECIMAL_20_4_MAX, number))


def waste(rows: QuerySet[Entry]) -> dict[str, Decimal | None]:
    """C5 rows summed by the field of their own method (index.ts:427-501). A method with no
    value is None; a sum of 0 stays 0, since today's driver hands the sum back as the text
    "0.0000", which is truthy (spec E5 says otherwise; see reviews/intensity.md)."""
    totals: dict[str, Decimal | None] = dict.fromkeys(WASTE_FIELDS)
    for info in rows.filter(question_code="C5").values_list("info", flat=True):
        if not isinstance(info, dict):
            continue
        method = info.get("methodology")
        if not isinstance(method, str) or method not in WASTE_FIELDS:
            continue
        field = WASTE_FIELDS[method]
        if field not in info:
            continue
        value = _mysql_decimal(info[field])
        if value is not None:
            with localcontext(EXACT):
                totals[method] = (totals[method] or Decimal(0)) + value
    return totals


def energy(rows: QuerySet[Entry]) -> Decimal | None:
    fetched = [
        EnergyRow(site_id=site_id, question_code=code, info=info)
        for site_id, code, info in rows.filter(question_code__in=FETCHED_CODES)
        .order_by("id")
        .values_list("site_id", "question_code", "info")
    ]
    if not fetched:
        return None
    # Sites in the order their first row came back, so the last one's override wins (E3).
    return total_energy(fetched, merged_overrides(row.site_id for row in fetched))


def numerators(org: Organization, period: Period, site_id: UUID | None = None) -> Numerators:
    rows = counted_entries(org).filter(period.filter())
    if site_id is not None:
        rows = rows.filter(site_id=site_id)
    defra = rows.filter(DEFRA_CODES).exclude(question_code="Q19")
    return Numerators(
        scope12=_sum(defra.filter(scope__in=("1", "2"))),
        scope3_protocol=scope3_protocol(rows),
        scope3_defra=_sum(defra.filter(scope="3")),
        energy_gj=energy(rows),
        water=_sum(rows.filter(question_code="Q6")),
        waste=waste(rows),
    )
