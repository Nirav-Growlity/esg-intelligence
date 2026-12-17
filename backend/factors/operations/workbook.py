"""Import a DESNZ flat-file workbook into the year's DEFRA drafts (ADR 0013, ADR 0014,
proposal 5.4 step 2). The file arrives as multipart (`upload = True` in operations.http), so
its hash is computed here and can't be supplied by a caller."""

import hashlib
from collections.abc import Iterable
from datetime import date
from decimal import Decimal
from typing import Any, ClassVar
from uuid import UUID

from django.db import transaction
from django.db.models import Max
from pydantic import Field

from core.schema import Schema
from factors.desnz import (
    MAX_BYTES,
    FlatFile,
    FlatRow,
    ProfileRow,
    WorkbookError,
    load_profile,
    read_flat_file,
)
from factors.models import (
    DatasetStatus,
    Factor,
    FactorDataset,
    FactorImport,
    FactorUnit,
    FactorYearSet,
    Method,
    Publisher,
    ValidityKind,
    WorkbookUpload,
    YearSetStatus,
)
from factors.operations.common import (
    MANAGE,
    add_contributor,
    audit,
    check_year,
    label,
    require,
)
from factors.operations.drafts import start
from factors.publication import published_set
from files.storage import store
from ghg.forms import load_form
from operations.core import Context, Operation, OperationError
from operations.registry import register

# The DESNZ total; the gas split rows are never a form's factor.
TOTAL = "kg CO2e"
# Today's DEFRA sets name their source this way (2025 and 2026 data).
DEFRA_SOURCE_KEY = "defra_v_1_0"
DEFRA_SOURCE_NAME = "Defra v 1.0"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class ImportWorkbookIn(Schema):
    file_name: str = Field(min_length=1, max_length=255)
    content: bytes


class DraftImport(Schema):
    question_code: str
    # None for a dry run: the rows were rolled back.
    draft_id: UUID | None
    revision: int
    started: bool
    changed: int
    unchanged: int
    empty: int
    renamed: int
    missing: int


class ImportWorkbookOut(Schema):
    year: int
    version: str
    sha256: str
    drafts: list[DraftImport]
    # Mapped questions with no published set to start a draft from.
    skipped: list[str]
    unmapped: int


def _descriptor(row: FlatRow | ProfileRow) -> list[str]:
    return [
        row.scope,
        row.level1,
        row.level2,
        row.level3,
        row.level4,
        row.column_text,
        row.uom,
        row.ghg_unit,
    ]


def _joined(parts: list[str]) -> str:
    return " > ".join(p for p in parts if p)


def _brief(row: FlatRow, *, factor: Decimal | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": row.id,
        "descriptor": _joined(_descriptor(row)[:7]),
    }
    out["uom"] = row.uom
    if factor is not None:
        out["factor"] = format(factor, "f")
    return out


class _Applier:
    """Writes one question's mapped workbook rows into its draft."""

    def __init__(self, draft: FactorYearSet, dataset: FactorDataset) -> None:
        self.draft = draft
        self.dataset = dataset
        self.units = {
            (u.context_key, u.unit_key): u for u in FactorUnit.objects.filter(year_set=draft)
        }
        self.context_position = {u.context_key: u.context_position for u in self.units.values()}
        self.changed = 0
        self.unchanged = 0
        self.added_units: list[dict[str, str]] = []

    def unit(self, context: str, unit_key: str, unit_label: str) -> FactorUnit:
        found = self.units.get((context, unit_key))
        if found is not None:
            return found
        if context not in self.context_position:
            self.context_position[context] = max(self.context_position.values(), default=-1) + 1
        last = max(
            (u.unit_position for (c, _), u in self.units.items() if c == context), default=-1
        )
        created = FactorUnit.objects.create(
            year_set=self.draft,
            context_key=context,
            unit_key=unit_key,
            label=unit_label,
            context_position=self.context_position[context],
            unit_position=last + 1,
        )
        self.units[(context, unit_key)] = created
        self.added_units.append({"contextKey": context, "unitKey": unit_key})
        return created

    def apply(self, context: str, unit_key: str, unit_label: str, value: Decimal) -> None:
        unit = self.unit(context, unit_key, unit_label)
        sources = list(Factor.objects.filter(unit=unit).order_by("position"))
        row = next((s for s in sources if s.source_key.startswith("defra")), None)
        if row is None:
            # Added last, so the unit's first source, today's default, stays the same.
            top = Factor.objects.filter(unit=unit).aggregate(top=Max("position"))["top"]
            Factor.objects.create(
                unit=unit,
                source_key=DEFRA_SOURCE_KEY,
                name=DEFRA_SOURCE_NAME,
                position=(top if top is not None else -1) + 1,
                factor=value,
                dataset=self.dataset,
            )
            self.changed += 1
            return
        if row.factor == value:
            self.unchanged += 1
            return
        row.factor = value
        row.dataset = self.dataset
        row.save(update_fields=["factor", "dataset"])
        self.changed += 1


def _targets_by_question(profile_rows: Iterable[ProfileRow]) -> dict[str, list[ProfileRow]]:
    out: dict[str, list[ProfileRow]] = {}
    for row in profile_rows:
        for question in dict.fromkeys(t.question for t in row.targets if t.method == "defra"):
            out.setdefault(question, []).append(row)
    return out


def _question_order(code: str) -> tuple[int, str]:
    digits = "".join(ch for ch in code if ch.isdigit())
    return (int(digits) if digits else 0, code)


@register
class ImportWorkbook(Operation[ImportWorkbookIn, ImportWorkbookOut]):
    """Fills every DEFRA draft of the workbook's year from the mapping profile, starting a
    draft for each mapped question that has none open."""

    name = "factors.import_workbook"
    input = ImportWorkbookIn
    output = ImportWorkbookOut
    upload: ClassVar[bool] = True
    max_upload_bytes: ClassVar[int] = MAX_BYTES

    def authorize(self, ctx: Context, data: ImportWorkbookIn) -> None:
        require(ctx, MANAGE)

    def execute(self, ctx: Context, data: ImportWorkbookIn) -> ImportWorkbookOut:
        try:
            workbook = read_flat_file(data.content)
        except WorkbookError as exc:
            raise OperationError(422, "invalid_workbook", str(exc)) from exc
        check_year(workbook.year)
        sha256 = hashlib.sha256(data.content).hexdigest()
        # Named by its hash, so importing the same file again writes the same object.
        file_key = f"factors/desnz/{workbook.year}/{sha256}.xlsx"
        profile = load_profile()
        mapped_ids = {row.id for row in profile.rows}
        unmapped = [
            _brief(row, factor=row.factor)
            for row in workbook.rows
            if row.ghg_unit == TOTAL and row.id not in mapped_ids
        ]
        upload = WorkbookUpload.objects.create(
            file_name=data.file_name,
            sha256=sha256,
            year=workbook.year,
            version=workbook.version,
            created_by=ctx.signed_in().user.pk,
            unmapped=unmapped,
        )
        by_id = {row.id: row for row in workbook.rows}
        results: list[DraftImport] = []
        skipped: list[str] = []
        for code, rows in sorted(
            _targets_by_question(profile.rows).items(), key=lambda i: _question_order(i[0])
        ):
            outcome = self._import_question(
                ctx, workbook, upload, code, rows, by_id, sha256, file_key
            )
            if outcome is None:
                skipped.append(code)
            else:
                results.append(outcome)
        content = data.content
        # The import stands without its copy: a failed put is logged, not answered as an error.
        transaction.on_commit(lambda: store().put(file_key, content, XLSX), robust=True)
        audit(
            action="import",
            object_type="factor_workbook",
            object_id=upload.pk,
            summary=f"Imported {data.file_name} (DESNZ {workbook.year} v{workbook.version}) "
            f"into {len(results)} drafts of {workbook.year}",
            after={
                "sha256": sha256,
                "year": workbook.year,
                "version": workbook.version,
                "drafts": {r.question_code: r.changed for r in results},
                "started": [r.question_code for r in results if r.started],
                "skipped": skipped,
                "unmapped": len(unmapped),
            },
        )
        return ImportWorkbookOut(
            year=workbook.year,
            version=workbook.version,
            sha256=sha256,
            drafts=results,
            skipped=skipped,
            unmapped=len(unmapped),
        )

    def _import_question(
        self,
        ctx: Context,
        workbook: FlatFile,
        upload: WorkbookUpload,
        code: str,
        rows: list[ProfileRow],
        by_id: dict[str, FlatRow],
        sha256: str,
        file_key: str,
    ) -> DraftImport | None:
        draft = (
            FactorYearSet.objects.select_for_update()
            .filter(
                method=Method.DEFRA,
                question_code=code,
                year=workbook.year,
                status=YearSetStatus.DRAFT,
            )
            .first()
        )
        started = False
        if draft is None:
            if (
                load_form(Method.DEFRA, code, workbook.year) is None
                or published_set(Method.DEFRA, code, workbook.year) is None
            ):
                return None
            draft, _, _ = start(ctx, Method.DEFRA, code, workbook.year, None)
            started = True
        dataset = FactorDataset.objects.create(
            publisher=Publisher.DEFRA,
            edition=str(workbook.year),
            version=workbook.version,
            validity_kind=ValidityKind.CALENDAR_YEAR,
            valid_from=date(workbook.year, 1, 1),
            valid_to=date(workbook.year, 12, 31),
            source_file_sha256=sha256,
            source_file_key=file_key,
            status=DatasetStatus.DRAFT,
            created_by=ctx.signed_in().user.pk,
            notes=f"DESNZ flat file {upload.file_name}, imported into {label(draft)}.",
        )
        applier = _Applier(draft, dataset)
        empty: list[dict[str, Any]] = []
        renamed: list[dict[str, Any]] = []
        missing: list[dict[str, Any]] = []
        for mapped in rows:
            found = by_id.get(mapped.id)
            if found is None:
                missing.append(
                    {
                        "id": mapped.id,
                        "descriptor": _joined(_descriptor(mapped)[:7]),
                    }
                )
                continue
            if _descriptor(found) != _descriptor(mapped):
                renamed.append(
                    {
                        **_brief(found),
                        "was": _joined(_descriptor(mapped)[:7]),
                    }
                )
            if found.factor is None:
                empty.append(_brief(found))
                continue
            for target in mapped.targets:
                if target.method == "defra" and target.question == code:
                    applier.apply(target.context, target.unit, target.unit_label, found.factor)
        # An import that changed nothing in this draft keeps its approval and its makers.
        if applier.changed or applier.added_units:
            add_contributor(draft, ctx)
        FactorImport.objects.create(
            upload=upload,
            year_set=draft,
            dataset=dataset,
            summary={
                "changed": applier.changed,
                "unchanged": applier.unchanged,
                "addedUnits": applier.added_units,
                "empty": empty,
                "renamed": renamed,
                "missing": missing,
            },
        )
        return DraftImport(
            question_code=code,
            draft_id=None if ctx.dry_run else draft.pk,
            revision=draft.revision,
            started=started,
            changed=applier.changed,
            unchanged=applier.unchanged,
            empty=len(empty),
            renamed=len(renamed),
            missing=len(missing),
        )
