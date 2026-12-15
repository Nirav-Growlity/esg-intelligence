"""One-time import of the B1 export into published year sets (proposal 6.1).

Each year set is the requested-year bucket of today's getFormConfig / getGhgFormConfig output,
built with the CEA lookup stubbed, so the merge today's loader does is already flattened into
the data. CEA rows become dated factors and are injected at lookup time.

The import refuses to run when any factor data exists: published sets never change (ADR 0013),
and the importer is meant for an empty database (first load, or the cut-over re-run in M11).
"""

import json
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from django.db import transaction
from django.utils import timezone

from audit.writer import record
from factors.lookup import CeaRow, covers
from factors.models import (
    ChoiceItem,
    ChoiceList,
    DatasetStatus,
    DatedFactor,
    Factor,
    FactorDataset,
    FactorUnit,
    FactorYearSet,
    Method,
    Publisher,
    ResolverData,
    ValidityKind,
    YearSetStatus,
)
from factors.seed import verify
from ghg.legacy_config import SplitConfig, UnitData, load_config, split
from tenancy.scope import Scope, scoped

# The years today's data really holds (proposal 6.1, step 3). Outside them today returns null,
# or (DEFRA after the last year) falls back to the last year, which the lookup does itself.
YEARS = {Method.DEFRA: range(2015, 2027), Method.GHGP: range(2020, 2027)}
METHOD_OF_FUNCTION = {"getFormConfig": Method.DEFRA, "getGhgFormConfig": Method.GHGP}
BATCH = 5000


class ImportRefused(Exception):
    pass


@dataclass(frozen=True)
class BaseFile:
    path: Path
    file: str  # as the manifest names it
    method: Method
    question_code: str
    year: int


@dataclass
class Report:
    lines: list[str] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)
    # DEFRA question -> (context, unit) keys the fallback set offers that today's 2027 lacks.
    waiver: dict[str, list[tuple[str, str]]] = field(default_factory=dict)

    def add(self, line: str = "") -> None:
        self.lines.append(line)

    def text(self) -> str:
        return "\n".join(self.lines) + "\n"


def base_files(folder: Path) -> list[BaseFile]:
    """The manifest's getFormConfig / getGhgFormConfig calls without month or bulk options."""
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    out = []
    for entry in manifest["files"]:
        args = entry["args"]
        method = METHOD_OF_FUNCTION.get(args.get("function", ""))
        if method is None or "month" in args or args.get("isBulkImport"):
            continue
        out.append(
            BaseFile(
                folder / entry["file"], entry["file"], method, args["question"], int(args["year"])
            )
        )
    return out


def publisher_of(source_key: str) -> Publisher:
    key = source_key.lower()
    if key.startswith("defra"):
        return Publisher.DEFRA
    if key.startswith("cea"):
        return Publisher.CEA
    if key.startswith(("ecoinvent", "ecoeinvent")):
        return Publisher.ECOINVENT
    if key.startswith("cadi"):
        return Publisher.CADI
    if key.startswith("epa") or key.endswith("ghg_emission_factors_hub"):
        return Publisher.EPA_HUB
    return Publisher.LEGACY


def dataset_group(source_key: str) -> str:
    # Hundreds of `epa_<NAICS code>` keys come from one table; one dataset per year holds them.
    return "epa_*" if source_key.startswith("epa_") else source_key


def _unit_keys(units: list[UnitData]) -> list[tuple[str, str]]:
    return [(u.context_key, u.unit_key) for u in units]


def _null_factors(units: list[UnitData]) -> Iterator[str]:
    for u in units:
        for s in u.sources:
            if s.factor is None:
                yield f"{u.context_key} / {u.unit_key} / {s.key}"


def _windows_overlap(a: CeaRow, b: CeaRow) -> bool:
    """Whether some month matches both rows in today's lookup. Months are checked one by one
    over the span the rows can reach, so the NULL end-month rule needs no second formula."""
    first = min(a.from_year, b.from_year)
    last = max(a.to_year or a.from_year, b.to_year or b.from_year) + 1
    return any(
        covers(a, y, m) and covers(b, y, m) for y in range(first, last + 1) for m in range(1, 13)
    )


def _last_day(year: int, month: int) -> date:
    following = date(year + month // 12, month % 12 + 1, 1)
    return date.fromordinal(following.toordinal() - 1)


class _Importer:
    def __init__(self, report: Report) -> None:
        self.report = report
        self.datasets: dict[tuple[str, int], FactorDataset] = {}
        self.now = timezone.now()

    def dataset(self, source_key: str, year: int) -> FactorDataset:
        key = (dataset_group(source_key), year)
        if key not in self.datasets:
            self.datasets[key] = FactorDataset.objects.create(
                publisher=publisher_of(source_key),
                edition=str(year),
                version=key[0],
                validity_kind=ValidityKind.CALENDAR_YEAR,
                valid_from=date(year, 1, 1),
                valid_to=date(year, 12, 31),
                notes="Derived from the source key in today's data (B1 export). Provenance only.",
                status=DatasetStatus.PUBLISHED,
            )
        return self.datasets[key]

    def year_set(self, base: BaseFile, parts: SplitConfig) -> None:
        year_set = FactorYearSet.objects.create(
            method=base.method,
            question_code=base.question_code,
            year=base.year,
            revision=1,
            status=YearSetStatus.PUBLISHED,
            published_at=self.now,
        )
        lists = ChoiceList.objects.bulk_create(
            [
                ChoiceList(year_set=year_set, name=cl.name, path=list(cl.path), position=i)
                for i, cl in enumerate(parts.choice_lists)
            ]
        )
        items = [
            ChoiceItem(choice_list=row, position=i, value=str(option["value"]), option=option)
            for row, cl in zip(lists, parts.choice_lists, strict=True)
            for i, option in enumerate(cl.options)
        ]
        ChoiceItem.objects.bulk_create(items, batch_size=BATCH)
        ResolverData.objects.bulk_create(
            [
                ResolverData(year_set=year_set, name=name, position=i, data=data)
                for i, (name, data) in enumerate(parts.resolver_data.items())
            ]
        )

        context_positions: dict[str, int] = {}
        units_in_context: dict[str, int] = {}
        unit_rows = []
        for u in parts.units:
            context_position = context_positions.setdefault(u.context_key, len(context_positions))
            unit_position = units_in_context.get(u.context_key, 0)
            units_in_context[u.context_key] = unit_position + 1
            unit_rows.append(
                FactorUnit(
                    year_set=year_set,
                    context_key=u.context_key,
                    unit_key=u.unit_key,
                    label=u.label,
                    context_position=context_position,
                    unit_position=unit_position,
                )
            )
        units = FactorUnit.objects.bulk_create(unit_rows, batch_size=BATCH)
        factors = [
            Factor(
                unit=row,
                source_key=s.key,
                name=s.name,
                position=i,
                factor=s.factor,
                attrs=s.attrs,
                dataset=self.dataset(s.key, base.year),
            )
            for row, u in zip(units, parts.units, strict=True)
            for i, s in enumerate(u.sources)
        ]
        Factor.objects.bulk_create(factors, batch_size=BATCH)

        self.report.counts["year sets"] += 1
        self.report.counts["choice lists"] += len(lists)
        self.report.counts["choice items"] += len(items)
        self.report.counts["resolver data"] += len(parts.resolver_data)
        self.report.counts["units"] += len(units)
        self.report.counts["factors"] += len(factors)

    def cea(self, rows: list[dict[str, Any]]) -> list[str]:
        lines: list[str] = []
        kept: list[tuple[dict[str, Any], CeaRow]] = []
        for row in rows:
            if row["factor_type"] != "cea_fy":
                lines.append(f"- Skipped exceptional factor {row['id']}: type {row['factor_type']}")
                continue
            kept.append(
                (
                    row,
                    CeaRow(
                        row["period_key"],
                        Decimal(row["factor_value"]),
                        row["valid_from_year"],
                        row["valid_from_month"],
                        row["valid_to_year"],
                        row["valid_to_month"],
                    ),
                )
            )
        active = [(row, cea) for row, cea in kept if row["is_active"]]
        clashes = [
            f"{a[1].period_key} / {b[1].period_key}"
            for i, a in enumerate(active)
            for b in active[i + 1 :]
            if (a[0]["question_code"], a[0]["country_code"], a[0]["unit"])
            == (b[0]["question_code"], b[0]["country_code"], b[0]["unit"])
            and _windows_overlap(a[1], b[1])
        ]
        if clashes:
            raise ImportRefused("CEA rows overlap: " + "; ".join(clashes))

        for row, cea in kept:
            if cea.to_year is not None and cea.to_month is None:
                lines.append(
                    f"- CEA {cea.period_key}: end year {cea.to_year} with no end month; today's "
                    f"lookup matches it only up to December {cea.to_year - 1}, and so does ours."
                )
            dataset = FactorDataset.objects.create(
                publisher=Publisher.CEA,
                edition=cea.period_key,
                validity_kind=ValidityKind.FINANCIAL_YEAR,
                valid_from=date(cea.from_year, cea.from_month, 1),
                valid_to=_last_day(cea.to_year, cea.to_month)
                if cea.to_year is not None and cea.to_month is not None
                else None,
                notes=f"Today's exceptional_emission_factors row {row['id']} (B1 export).",
                status=DatasetStatus.PUBLISHED,
            )
            DatedFactor.objects.create(
                dataset=dataset,
                question_code=row["question_code"],
                context_key=row["country_code"],
                unit_key=row["unit"],
                period_key=cea.period_key,
                factor=cea.factor,
                source_name=row["source_name"],
                source_code=row["source_code"],
                from_year=cea.from_year,
                from_month=cea.from_month,
                to_year=cea.to_year,
                to_month=cea.to_month,
                active=bool(row["is_active"]),
                notes=row["notes"] or "",
            )
            self.report.counts["CEA rows"] += 1
            end = f"{cea.to_year}-{cea.to_month or 0:02d}" if cea.to_year else "open"
            lines.append(
                f"- {cea.period_key}: {row['factor_value']} {row['unit']}, "
                f"{cea.from_year}-{cea.from_month:02d} to {end}, {row['source_name']}"
            )
        return lines


def _existing_data() -> bool:
    return (
        FactorYearSet.objects.exists()
        or DatedFactor.objects.exists()
        or FactorDataset.objects.exists()
    )


# A management command has no request, user or org. The platform scope with no org files the
# row under no org, as factor changes are platform-wide (ADR 0011); the actor is the command.
IMPORT_SCOPE = Scope(
    kind="platform", actor_kind="system", actor_role="system", actor_name="import_factor_export"
)


def _audit(folder: Path, report: Report) -> None:
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    export = {
        "commit": manifest["oldAppCommit"],
        "runStarted": manifest["runStarted"],
        "runFinished": manifest["runFinished"],
    }
    counts = report.counts
    with scoped(IMPORT_SCOPE):
        record(
            action="import",
            module="emission_factors",
            object_type="emission_factors",
            summary=(
                f"Imported factor export: {counts['year sets']} year sets, {counts['factors']} "
                f"factors, {counts['CEA rows']} CEA rows (run {export['runFinished']}, "
                f"commit {export['commit']})"
            ),
            after={"counts": counts, "export": export},
            source="script",
        )


def import_export(folder: Path) -> Report:
    verify(folder)
    report = Report(
        counts=dict.fromkeys(
            [
                "datasets",
                "year sets",
                "choice lists",
                "choice items",
                "resolver data",
                "units",
                "factors",
                "CEA rows",
            ],
            0,
        )
    )
    files = base_files(folder)
    with transaction.atomic():
        if _existing_data():
            raise ImportRefused("Factor data already exists; the importer only loads an empty set.")
        importer = _Importer(report)
        imported: dict[tuple[str, str, int], SplitConfig] = {}
        nulls: list[str] = []
        empty: list[str] = []
        empty_total = 0
        resolver_entries: list[str] = []
        skipped: list[str] = []

        for base in files:
            config = load_config(base.path)
            if base.year not in YEARS[base.method]:
                reason = "null today" if config is None else "the lookup falls back to the last set"
                skipped.append(f"- {base.file}: {reason}")
                continue
            if config is None:
                raise ImportRefused(f"{base.file} is null inside the imported years")
            parts = split(config, base.year)
            importer.year_set(base, parts)
            imported[(base.method, base.question_code, base.year)] = parts
            nulls += [f"- {base.file}: {hit}" for hit in _null_factors(parts.units)]
            no_sources = sum(1 for u in parts.units if not u.sources)
            if no_sources:
                empty.append(f"|{base.file}|{no_sources}|")
                empty_total += no_sources
            if parts.resolver_data:
                resolver_entries.append(f"- {base.file}: {', '.join(parts.resolver_data)}")

        # The 2027 waiver: today's 2027 form bucket against the 2026 set the lookup returns.
        waiver_lines: list[str] = []
        last = max(YEARS[Method.DEFRA])
        for base in files:
            if base.method != Method.DEFRA or base.year <= last:
                continue
            config = load_config(base.path)
            if config is None:
                continue
            today = split(config, base.year).units
            fallback = imported[(Method.DEFRA, base.question_code, last)].units
            ours = {(u.context_key, u.unit_key): u for u in fallback}
            differs = [
                f"{u.context_key} / {u.unit_key}"
                for u in today
                if (u.context_key, u.unit_key) not in ours or ours[(u.context_key, u.unit_key)] != u
            ]
            if differs:
                waiver_lines.append(
                    f"- {base.file}: NOT a subset of {last}; differs at " + ", ".join(differs[:20])
                )
            present = set(_unit_keys(today))
            extra = [k for k in _unit_keys(fallback) if k not in present]
            if extra:
                report.waiver[base.question_code] = extra
                contexts = len({ctx for ctx, _ in extra})
                waiver_lines.append(
                    f"- {base.question_code} {base.year}: {len(extra)} units in {contexts} "
                    f"contexts only in {last}: "
                    + ", ".join(f"{ctx} / {unit}" for ctx, unit in extra)
                )

        cea_rows = json.loads((folder / "cea-periods.json").read_text(encoding="utf-8"))
        cea_lines = importer.cea(cea_rows)
        report.counts["datasets"] = FactorDataset.objects.count()
        _audit(folder, report)

    report.add("# Factor import report")
    report.add()
    report.add(f"Export: {folder}")
    report.add()
    report.add("## Imported")
    for name, count in report.counts.items():
        report.add(f"- {name}: {count}")
    report.add()
    report.add(f"## Null factors ({len(nulls)}, kept as null)")
    report.lines += nulls
    report.add()
    report.add(f"## Units with no sources ({empty_total}, kept)")
    report.add("|Set|Units|")
    report.add("|---|---|")
    report.lines += empty
    report.add()
    report.add("## Resolver data (kept whole)")
    report.lines += resolver_entries
    report.add()
    report.add(f"## Waiver: DEFRA after {last} uses the {last} set (latest earlier published set)")
    report.lines += waiver_lines or ["- none"]
    report.add()
    report.add("## CEA rows")
    report.lines += cea_lines
    report.add()
    report.add("## Not imported")
    report.lines += skipped
    report.add("- Q4/Q19 month and bulk files: the lookup's CEA injection rebuilds them.")
    return report
