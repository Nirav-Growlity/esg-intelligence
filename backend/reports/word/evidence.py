"""What the Word report knows about each year, with reporting status (today's
ghg-word-report/evidence.ts): the narratives, their checks and the renderer all read it.

- Scope 3 is the GHG Protocol one when that is the selection, else DEFRA ("both" reads as DEFRA).
- A figure's status says whether its sources were reported, partly reported, zero or missing.
- `model_facts` is exactly what leaves the server for the narratives (`ai-features.md`).
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Final, Literal

from orgs.models import Scope3Method
from reports.client_ready import (
    ClientReadySite,
    OrganizationInfo,
    PresentationData,
    SourceValue,
    YearReport,
)
from reports.numbers import two_places
from reports.summary import PROTOCOL_SCOPE

Status = Literal["reported", "reported_zero", "not_reported", "partially_reported"]
NOT_REPORTED: Final = "not_reported"
PARTIAL: Final = "partially_reported"
ZERO: Final = "reported_zero"
REPORTED: Final = "reported"


@dataclass(frozen=True)
class WordSource:
    key: str
    scope: str
    question_code: str
    name: str
    activity_value: Decimal | None
    activity_display: str | None
    activity_unit: str | None
    emission_value: Decimal | None
    emission_display: str | None
    status: str


@dataclass(frozen=True)
class WordScope:
    scope: str
    value: Decimal | None
    display: str | None
    status: str


@dataclass(frozen=True)
class WordYear:
    start_year: int
    label: str
    period_label: str
    is_complete: bool
    gross_value: Decimal | None
    gross_display: str | None
    gross_status: str
    avoided_value: Decimal | None
    avoided_display: str | None
    avoided_status: str
    scopes: tuple[WordScope, ...]
    sources: tuple[WordSource, ...]
    avoided_sources: tuple[WordSource, ...]

    def scope(self, scope: str) -> WordScope:
        return next(s for s in self.scopes if s.scope == scope)


@dataclass(frozen=True)
class Profile:
    sector: str | None
    sub_sector: str | None
    country: str | None


@dataclass(frozen=True)
class Evidence:
    organization: OrganizationInfo
    profile: Profile
    sites: tuple[ClientReadySite, ...]
    # "defra" or "ghg_protocol"
    scope3_selection: str
    generated_at_label: str
    years: tuple[WordYear, ...]


def display(value: Decimal | None) -> str | None:
    return None if value is None else two_places(value)


def _humanize(value: str) -> str:
    """Today's fallback for a profile value outside its configured list."""
    text = re.sub(r"\s+", " ", re.sub(r"[_-]+", " ", value)).strip()
    return re.sub(r"\b[a-z]", lambda m: m[0].upper(), text, flags=re.ASCII)


def _profile(org: OrganizationInfo) -> Profile:
    # Today maps configured sector and sub-sector values to their names first; that isn't built yet
    # (orgs/classification.py has the list), so every value takes today's fallback.
    sector, sub_sector, country = org.sector.strip(), org.sub_sector.strip(), org.country.strip()
    return Profile(
        sector=_humanize(sector) if sector else None,
        sub_sector=_humanize(sub_sector) if sub_sector else None,
        country=country or None,
    )


def scope3_key(selection: str) -> str:
    return PROTOCOL_SCOPE if selection == Scope3Method.GHG_PROTOCOL else "3"


def _aggregate_status(sources: Sequence[SourceValue], value: Decimal | None) -> str:
    if value is None:
        return NOT_REPORTED
    if not sources:
        return NOT_REPORTED if value == 0 else REPORTED
    statuses = [s.emission_status for s in sources]
    if all(s == NOT_REPORTED for s in statuses):
        return NOT_REPORTED if value == 0 else PARTIAL
    if PARTIAL in statuses or NOT_REPORTED in statuses:
        return PARTIAL
    if value == 0 and all(s == ZERO for s in statuses):
        return ZERO
    return REPORTED


def _scope_sources(year: YearReport, scope: str, key3: str) -> list[SourceValue]:
    wanted = key3 if scope == "3" else scope
    return [s for s in year.sources if not s.is_avoided and s.scope == wanted]


def _word_source(source: SourceValue) -> WordSource:
    status = source.emission_status
    missing = status == NOT_REPORTED
    return WordSource(
        key=source.key,
        scope=source.scope,
        question_code=source.question_code,
        name=source.name,
        activity_value=source.activity_value,
        activity_display=display(source.activity_value),
        activity_unit=source.activity_label,
        emission_value=None if missing else source.emission,
        emission_display=None if missing else display(source.emission),
        status=status,
    )


def _year(year: YearReport, selection: str) -> WordYear:
    key3 = scope3_key(selection)
    selected = [
        s
        for s in year.sources
        if not s.is_avoided and (s.scope not in ("3", PROTOCOL_SCOPE) or s.scope == key3)
    ]
    gross = year.total_ghg_protocol if selection == Scope3Method.GHG_PROTOCOL else year.total_defra
    all_selected = [s for scope in ("1", "2", "3") for s in _scope_sources(year, scope, key3)]
    scopes = []
    for scope in ("1", "2", "3"):
        value = year.scope_total(key3 if scope == "3" else scope)
        scopes.append(
            WordScope(
                scope=scope,
                value=value,
                display=display(value),
                status=_aggregate_status(_scope_sources(year, scope, key3), value),
            )
        )
    gross_status = _aggregate_status(all_selected, gross)
    avoided = [s for s in year.sources if s.is_avoided]
    avoided_status = _aggregate_status(avoided, year.avoided_emission)
    return WordYear(
        start_year=year.start_year,
        label=year.label,
        period_label=year.period_label,
        is_complete=year.is_complete,
        gross_value=None if gross_status == NOT_REPORTED else gross,
        gross_display=None if gross_status == NOT_REPORTED else display(gross),
        gross_status=gross_status,
        avoided_value=None if avoided_status == NOT_REPORTED else year.avoided_emission,
        avoided_display=(
            None if avoided_status == NOT_REPORTED else display(year.avoided_emission)
        ),
        avoided_status=avoided_status,
        scopes=tuple(scopes),
        sources=tuple(_word_source(s) for s in selected),
        avoided_sources=tuple(_word_source(s) for s in avoided),
    )


def compile_evidence(data: PresentationData) -> Evidence:
    selection = (
        Scope3Method.GHG_PROTOCOL.value
        if data.organization.scope3_selection == Scope3Method.GHG_PROTOCOL
        else Scope3Method.DEFRA.value
    )
    return Evidence(
        organization=data.organization,
        profile=_profile(data.organization),
        sites=data.sites,
        scope3_selection=selection,
        generated_at_label=data.generated_at_label,
        years=tuple(_year(y, selection) for y in sorted(data.years, key=lambda y: y.start_year)),
    )


def model_facts(evidence: Evidence) -> dict[str, Any]:
    """Exactly today's `modelFacts`: what the narratives model receives."""
    organization: dict[str, str] = {"name": evidence.organization.name}
    for key, value in (
        ("sector", evidence.profile.sector),
        ("subSector", evidence.profile.sub_sector),
        ("country", evidence.profile.country),
    ):
        if value and value.strip():
            organization[key] = value.strip()
    return {
        "organization": organization,
        "selectedSites": [{"name": s.name, "type": s.type} for s in evidence.sites],
        "scope3Selection": evidence.scope3_selection,
        "periods": [
            {
                "label": y.label,
                "coveredPeriod": y.period_label,
                "completeFinancialYear": y.is_complete,
                "gross": {"display": y.gross_display, "status": y.gross_status},
                "scopes": [
                    {"scope": s.scope, "display": s.display, "status": s.status} for s in y.scopes
                ],
                "sources": [
                    {
                        "scope": s.scope,
                        "questionCode": s.question_code,
                        "name": s.name,
                        "activity": s.activity_display,
                        "activityUnit": s.activity_unit,
                        "emissions": s.emission_display,
                        "status": s.status,
                    }
                    for s in (*y.sources, *y.avoided_sources)
                ],
                "avoidedEmissions": {"display": y.avoided_display, "status": y.avoided_status},
            }
            for y in evidence.years
        ],
    }
