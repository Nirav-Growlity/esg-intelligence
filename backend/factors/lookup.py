"""The one factor lookup the platform calls (proposal 5.3): today's getFormConfig and
getGhgFormConfig factor buckets, read from published year sets.

- DEFRA (Q codes): the published set of the latest year at or before the requested year, so a
  year with no set yet (2027) uses the last published one, as today's report rule does. Before
  the first set there is nothing (today returns null).
- GHG Protocol (C codes): the exact year only, no fallback (get-ghg.ts:106-124).
- Q4 and Q19: the India CEA financial-year factor is injected as today's
  emission-factor-loader.ts:75-158 does, only when the set is for the requested year itself
  (today injects into that year's database rows only, never into a fallback bucket).
"""

from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
from typing import Any, NamedTuple
from uuid import UUID

from factors.models import (
    ChoiceItem,
    ChoiceList,
    DatedFactor,
    Factor,
    FactorUnit,
    FactorYearSet,
    Method,
    ResolverData,
    YearSetStatus,
)
from ghg.legacy_config import ChoiceListData

# {context_key: {unit_key: {"label": str, "source": {source_key: {"name", "factor", **attrs}}}}}
Factors = dict[str, dict[str, dict[str, Any]]]

CEA_QUESTIONS = ("Q4", "Q19")
# Both questions read the Q4 rows: today's getCEAFactorFromDb hard-codes Q4.
CEA_ROWS_QUESTION = "Q4"
CEA_CONTEXT = "country_india"
CEA_UNIT = "kwh"
CEA_DEFAULT_MONTH = 4
MONTH_NAMES = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


@dataclass(frozen=True)
class Resolved:
    year_set_id: UUID
    method: str
    question_code: str
    year: int  # the set's year: 2026 when DEFRA 2027 was asked for
    factors: Factors
    # What ghg.legacy_config.join needs to rebuild the form's options and resolver.
    choice_lists: list[ChoiceListData]
    resolver_data: dict[str, Any]


class CeaRow(NamedTuple):
    period_key: str
    factor: Decimal
    from_year: int
    from_month: int
    to_year: int | None
    to_month: int | None


class OverlappingCeaRows(Exception):
    """Two active rows cover one month. The database refuses this; today returns either."""


def resolve(
    method: str, question_code: str, year: int, month: int | None = None, bulk: bool = False
) -> Resolved | None:
    year_set = _published_set(method, question_code, year)
    if year_set is None:
        return None
    factors, choice_lists, resolver_data = _published_contents(year_set.pk)
    if method == Method.DEFRA and question_code in CEA_QUESTIONS and year_set.year == year:
        factors = _with_own_cea_unit(factors)
        _inject_cea(factors, year, month, bulk)
    return Resolved(
        year_set_id=year_set.pk,
        method=method,
        question_code=question_code,
        year=year_set.year,
        factors=factors,
        choice_lists=choice_lists,
        resolver_data=resolver_data,
    )


# A published set's rows never change, so its contents are read once per process. Callers
# share the result and must not mutate it; the CEA injection works on its own copy.
@lru_cache(maxsize=512)
def _published_contents(
    year_set_id: UUID,
) -> tuple[Factors, list[ChoiceListData], dict[str, Any]]:
    choice_lists, resolver_data = _choices(year_set_id)
    return _factors(year_set_id), choice_lists, resolver_data


def _with_own_cea_unit(factors: Factors) -> Factors:
    """A copy along the one path `_inject_cea` writes to; everything else stays shared."""
    context = factors.get(CEA_CONTEXT)
    if context is None or CEA_UNIT not in context:
        return factors
    unit = context[CEA_UNIT]
    own_unit = {**unit, "source": dict(unit["source"])}
    return {**factors, CEA_CONTEXT: {**context, CEA_UNIT: own_unit}}


def _published_set(method: str, question_code: str, year: int) -> FactorYearSet | None:
    sets = FactorYearSet.objects.filter(
        method=method, question_code=question_code, status=YearSetStatus.PUBLISHED
    ).only("id", "year")
    if method == Method.DEFRA:
        return sets.filter(year__lte=year).order_by("-year").first()
    return sets.filter(year=year).first()


def _factors(year_set_id: UUID) -> Factors:
    out: Factors = {}
    sources_of: dict[UUID, dict[str, Any]] = {}
    units = (
        FactorUnit.objects.filter(year_set_id=year_set_id)
        .order_by("context_position", "unit_position")
        .values_list("id", "context_key", "unit_key", "label")
    )
    for unit_id, context_key, unit_key, label in units:
        sources: dict[str, Any] = {}
        out.setdefault(context_key, {})[unit_key] = {"label": label, "source": sources}
        sources_of[unit_id] = sources
    # No join through the unit: on tables with no statistics (right after a bulk import, or
    # inside the import's own transaction) Postgres rescans every unit for every factor row.
    rows = (
        Factor.objects.filter(unit_id__in=list(sources_of))
        .order_by("unit_id", "position")
        .values_list("unit_id", "source_key", "name", "factor", "attrs")
    )
    for unit_id, source_key, name, factor, attrs in rows:
        sources_of[unit_id][source_key] = {"name": name, "factor": factor, **attrs}
    return out


def _choices(year_set_id: UUID) -> tuple[list[ChoiceListData], dict[str, Any]]:
    lists = list(
        ChoiceList.objects.filter(year_set_id=year_set_id)
        .order_by("position")
        .values_list("id", "name", "path")
    )
    # No join through the list, for the same reason as in `_factors`.
    options_of: dict[UUID, list[Any]] = {}
    items = (
        ChoiceItem.objects.filter(choice_list_id__in=[list_id for list_id, _, _ in lists])
        .order_by("choice_list_id", "position")
        .values_list("choice_list_id", "option")
    )
    for list_id, option in items:
        options_of.setdefault(list_id, []).append(option)
    choice_lists = [
        ChoiceListData(name, tuple(path), options_of.get(list_id, []))
        for list_id, name, path in lists
    ]
    resolver_data = dict(
        ResolverData.objects.filter(year_set_id=year_set_id)
        .order_by("position")
        .values_list("name", "data")
    )
    return choice_lists, resolver_data


def _cea_rows() -> list[CeaRow]:
    rows = DatedFactor.objects.filter(
        question_code=CEA_ROWS_QUESTION, context_key=CEA_CONTEXT, unit_key=CEA_UNIT, active=True
    ).values_list("period_key", "factor", "from_year", "from_month", "to_year", "to_month")
    return [CeaRow(*row) for row in rows]


def covers(row: CeaRow, year: int, month: int) -> bool:
    """Today's (year, month) test, both ends inclusive (get.ts:35-58). An open end year matches
    whatever the end month holds; an end year with no end month matches only later years,
    because the equal-year comparison with NULL is false."""
    starts = row.from_year < year or (row.from_year == year and row.from_month <= month)
    ends = (
        row.to_year is None
        or row.to_year > year
        or (row.to_year == year and row.to_month is not None and row.to_month >= month)
    )
    return starts and ends


def _cea_for(rows: list[CeaRow], year: int, month: int) -> CeaRow | None:
    hits = [row for row in rows if covers(row, year, month)]
    if len(hits) > 1:
        periods = ", ".join(row.period_key for row in hits)
        raise OverlappingCeaRows(f"CEA rows overlap in {year}-{month:02d}: {periods}")
    return hits[0] if hits else None


def _inject_cea(factors: Factors, year: int, month: int | None, bulk: bool) -> None:
    unit = factors.get(CEA_CONTEXT, {}).get(CEA_UNIT)
    if unit is None:
        return
    sources = unit["source"]
    rows = _cea_rows()
    active = month if month is not None else CEA_DEFAULT_MONTH

    # Assigning an existing key keeps its position, as today's object assignment does.
    found = _cea_for(rows, year, active)
    if found is not None:
        sources["cea"] = {"name": f"CEA {found.period_key}", "factor": found.factor}
    if not bulk:
        return

    groups: dict[str, dict[str, Any]] = {}
    for number, month_name in enumerate(MONTH_NAMES, start=1):
        row = _cea_for(rows, year, number)
        if row is None:
            continue
        name = f"CEA {row.period_key}"
        group = groups.setdefault(
            name, {"name": name, "factor": row.factor, "applicableMonths": []}
        )
        group["applicableMonths"].append(month_name)
    active_name = MONTH_NAMES[active - 1] if 1 <= active <= 12 else None
    others = 0
    for group in groups.values():
        if active_name in group["applicableMonths"]:
            sources["cea"] = group
        else:
            sources[f"cea_{others}"] = group
            others += 1
