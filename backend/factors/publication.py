"""Year-set drafts and what they change (ADR 0013, proposal 5.4). The operations in
`factors.operations` call these; the reads in `factors.api` call the diff."""

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import ROUND_FLOOR, Decimal
from typing import Any
from uuid import UUID

from django.db import connection
from django.db.models import Max

from factors.models import (
    ChoiceItem,
    ChoiceList,
    DatasetStatus,
    Factor,
    FactorDataset,
    FactorImport,
    FactorUnit,
    FactorYearSet,
    Method,
    WorkbookUpload,
    YearSetStatus,
)
from ghg.forms import load_form

# Today's clone rounding: round(factor * m * 1e8) / 1e8 (factors.md, "Clone multiplier").
MULTIPLIER_SCALE = Decimal(100_000_000)
# Today's import warning: |variance| > 10 (BulkEfImportModal.tsx:130-135).
WARN_PERCENT = Decimal(10)
FIRST_YEAR = 2015


def js_round(value: Decimal) -> Decimal:
    """JavaScript's Math.round on an exact value: halves go towards +∞ (-2.5 gives -2)."""
    return (value + Decimal("0.5")).to_integral_value(rounding=ROUND_FLOOR)


def plain(value: Decimal) -> Decimal:
    """Drop trailing zeros without switching to exponent form, so 0.52480000 is stored as
    0.5248, the digits today's JSON number had."""
    normal = value.normalize()
    exponent = normal.as_tuple().exponent
    if isinstance(exponent, int) and exponent > 0:
        return normal.quantize(Decimal(1))
    return normal


def multiply(factor: Decimal, multiplier: Decimal) -> Decimal:
    return plain(js_round(factor * multiplier * MULTIPLIER_SCALE) / MULTIPLIER_SCALE)


def variance(old: Decimal | None, new: Decimal | None) -> Decimal | None:
    """Today's % change to one decimal, only when the old value is a number above zero."""
    if old is None or new is None or old <= 0:
        return None
    return js_round((new - old) / old * 1000) / 10


def published_set(method: str, question_code: str, year: int) -> FactorYearSet | None:
    """The set in effect, by the lookup's rule: DEFRA falls back to the latest earlier year,
    GHG Protocol takes the exact year only (factors.lookup)."""
    sets = FactorYearSet.objects.filter(
        method=method, question_code=question_code, status=YearSetStatus.PUBLISHED
    )
    if method == Method.DEFRA:
        return sets.filter(year__lte=year).order_by("-year").first()
    found = sets.filter(year=year).first()
    if found is not None:
        return found
    # A GHG Protocol year with no set yet starts from the latest earlier one; reads still
    # show nothing for that year until it is published.
    return sets.filter(year__lt=year).order_by("-year").first()


def next_revision(method: str, question_code: str, year: int) -> int:
    top = FactorYearSet.objects.filter(
        method=method, question_code=question_code, year=year
    ).aggregate(top=Max("revision"))["top"]
    return (top or 0) + 1


def copy_set(base: FactorYearSet, draft: FactorYearSet, multiplier: Decimal | None) -> int:
    """Copies choice lists, resolver data, units and factors in their stored order. Returns
    the number of factors copied. The new rows get fresh ids from the database default."""
    params = {"base": base.pk, "draft": draft.pk}
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO factors_choice_list (year_set_id, name, path, position)
            SELECT %(draft)s, name, path, position FROM factors_choice_list
            WHERE year_set_id = %(base)s
            """,
            params,
        )
        cursor.execute(
            """
            INSERT INTO factors_choice_item (choice_list_id, position, value, option)
            SELECT new.id, item.position, item.value, item.option
            FROM factors_choice_item item
            JOIN factors_choice_list old ON old.id = item.choice_list_id
            JOIN factors_choice_list new
              ON new.year_set_id = %(draft)s AND new.position = old.position
            WHERE old.year_set_id = %(base)s
            """,
            params,
        )
        cursor.execute(
            """
            INSERT INTO factors_resolver_data (year_set_id, name, position, data)
            SELECT %(draft)s, name, position, data FROM factors_resolver_data
            WHERE year_set_id = %(base)s
            """,
            params,
        )
        cursor.execute(
            """
            INSERT INTO factors_unit
              (year_set_id, context_key, unit_key, label, context_position, unit_position)
            SELECT %(draft)s, context_key, unit_key, label, context_position, unit_position
            FROM factors_unit WHERE year_set_id = %(base)s
            """,
            params,
        )
        cursor.execute(
            """
            INSERT INTO factors_factor (unit_id, source_key, name, position, factor, attrs,
                                        dataset_id)
            SELECT new.id, f.source_key, f.name, f.position, f.factor, f.attrs, f.dataset_id
            FROM factors_factor f
            JOIN factors_unit old ON old.id = f.unit_id
            JOIN factors_unit new ON new.year_set_id = %(draft)s
              AND new.context_key = old.context_key AND new.unit_key = old.unit_key
            WHERE old.year_set_id = %(base)s
            """,
            params,
        )
        copied = int(cursor.rowcount)
    # A multiplier of 1 copies the value unchanged and never re-rounds it (today's rule).
    if multiplier is not None and multiplier != 1:
        rows = list(
            Factor.objects.filter(unit__year_set_id=draft.pk, factor__isnull=False)
            .select_related("dataset")
            .only("id", "factor", "dataset")
        )
        # The new values are no longer what the source published, so each source's rows move
        # to a dataset of the draft's own (draft_datasets finds them by their draft status).
        scaled: dict[UUID, FactorDataset] = {}
        for row in rows:
            if row.factor is None:
                continue
            row.factor = multiply(row.factor, multiplier)
            original = row.dataset
            if original.pk not in scaled:
                scaled[original.pk] = FactorDataset.objects.create(
                    publisher=original.publisher,
                    edition=str(draft.year),
                    version=f"{original} x{multiplier}",
                    validity_kind=original.validity_kind,
                    status=DatasetStatus.DRAFT,
                    created_by=draft.created_by,
                    notes=f"Copied with multiplier {multiplier} into a draft.",
                )
            row.dataset = scaled[original.pk]
        Factor.objects.bulk_update(rows, ["factor", "dataset"], batch_size=1000)
    return copied


def draft_datasets(draft: FactorYearSet) -> list[UUID]:
    """The datasets the draft made: its import, edit and multiplier datasets. Copied rows keep
    the published dataset they came from, which is never in draft status."""
    ids = set(
        Factor.objects.filter(unit__year_set_id=draft.pk, dataset__status=DatasetStatus.DRAFT)
        .values_list("dataset_id", flat=True)
        .distinct()
    )
    ids |= set(
        FactorImport.objects.filter(year_set_id=draft.pk).values_list("dataset_id", flat=True)
    )
    if draft.edit_dataset_id is not None:
        ids.add(draft.edit_dataset_id)
    return list(ids)


# Diff ---------------------------------------------------------------------------------

Key = tuple[str, str, str]  # context, unit, source


@dataclass(frozen=True)
class FactorRow:
    context_key: str
    unit_key: str
    unit_label: str
    source_key: str
    name: str
    factor: Decimal | None


def factor_rows(year_set_id: UUID) -> list[FactorRow]:
    units = {
        unit_id: (context_key, unit_key, label)
        for unit_id, context_key, unit_key, label in FactorUnit.objects.filter(
            year_set_id=year_set_id
        )
        .order_by("context_position", "unit_position")
        .values_list("id", "context_key", "unit_key", "label")
    }
    by_unit: dict[UUID, list[FactorRow]] = {unit_id: [] for unit_id in units}
    for unit_id, source_key, name, factor in (
        Factor.objects.filter(unit_id__in=list(units))
        .order_by("unit_id", "position")
        .values_list("unit_id", "source_key", "name", "factor")
    ):
        context_key, unit_key, label = units[unit_id]
        by_unit[unit_id].append(FactorRow(context_key, unit_key, label, source_key, name, factor))
    return [row for unit_id in units for row in by_unit[unit_id]]


def unit_keys(year_set_id: UUID) -> list[tuple[str, str]]:
    return list(
        FactorUnit.objects.filter(year_set_id=year_set_id)
        .order_by("context_position", "unit_position")
        .values_list("context_key", "unit_key")
    )


@dataclass
class Diff:
    changed: list[dict[str, Any]] = field(default_factory=list)
    added_contexts: list[str] = field(default_factory=list)
    removed_contexts: list[str] = field(default_factory=list)
    added_units: list[dict[str, str]] = field(default_factory=list)
    removed_units: list[dict[str, str]] = field(default_factory=list)
    added_sources: list[dict[str, Any]] = field(default_factory=list)
    removed_sources: list[dict[str, Any]] = field(default_factory=list)
    # None where the form has no unit field to derive context keys from (Q12 to Q18 build
    # their own keys in their calculation handlers).
    choices_without_factors: list[str] | None = None
    factors_without_choices: list[str] | None = None
    imports: list[dict[str, Any]] = field(default_factory=list)


def diff(draft: FactorYearSet) -> Diff:
    out = Diff()
    new_rows = factor_rows(draft.pk)
    old_rows = factor_rows(draft.base_set_id) if draft.base_set_id else []
    old_by_key = {(r.context_key, r.unit_key, r.source_key): r for r in old_rows}
    new_by_key = {(r.context_key, r.unit_key, r.source_key): r for r in new_rows}
    old_units = unit_keys(draft.base_set_id) if draft.base_set_id else []
    new_units = unit_keys(draft.pk)

    old_contexts = list(dict.fromkeys(context for context, _ in old_units))
    new_contexts = list(dict.fromkeys(context for context, _ in new_units))
    out.added_contexts = [c for c in new_contexts if c not in set(old_contexts)]
    out.removed_contexts = [c for c in old_contexts if c not in set(new_contexts)]
    old_unit_set, new_unit_set = set(old_units), set(new_units)
    out.added_units = [
        {"contextKey": c, "unitKey": u}
        for c, u in new_units
        if (c, u) not in old_unit_set and c not in out.added_contexts
    ]
    out.removed_units = [
        {"contextKey": c, "unitKey": u}
        for c, u in old_units
        if (c, u) not in new_unit_set and c not in out.removed_contexts
    ]

    for key, row in new_by_key.items():
        old = old_by_key.get(key)
        if old is None:
            if (key[0], key[1]) in old_unit_set:
                out.added_sources.append(_row_json(row))
            continue
        if _is_changed(old, row):
            percent = variance(old.factor, row.factor)
            out.changed.append(
                {
                    **_row_json(row),
                    "oldName": old.name,
                    "oldFactor": old.factor,
                    "percent": percent,
                    "warn": _is_big(percent),
                }
            )
    for key, row in old_by_key.items():
        if key not in new_by_key and (key[0], key[1]) in new_unit_set:
            out.removed_sources.append(_row_json(row))

    coverage = choice_coverage(draft, set(new_contexts))
    if coverage is not None:
        out.choices_without_factors, out.factors_without_choices = coverage

    for record, upload in _imports(draft.pk):
        out.imports.append(
            {
                "fileName": upload.file_name,
                "sha256": upload.sha256,
                "version": upload.version,
                "createdAt": record.created_at,
                "unmapped": upload.unmapped,
                **record.summary,
            }
        )
    return out


def _is_changed(old: FactorRow, new: FactorRow) -> bool:
    return old.factor != new.factor or old.name != new.name


def _is_big(percent: Decimal | None) -> bool:
    return percent is not None and abs(percent) > WARN_PERCENT


def change_counts(draft: FactorYearSet) -> tuple[int, int]:
    """How many factors `diff` lists as changed, and how many of those it warns about."""
    if draft.base_set_id is None:
        return 0, 0
    old_rows = {
        (r.context_key, r.unit_key, r.source_key): r for r in factor_rows(draft.base_set_id)
    }
    changed = warned = 0
    for row in factor_rows(draft.pk):
        old = old_rows.get((row.context_key, row.unit_key, row.source_key))
        if old is not None and _is_changed(old, row):
            changed += 1
            warned += _is_big(variance(old.factor, row.factor))
    return changed, warned


def _row_json(row: FactorRow) -> dict[str, Any]:
    return {
        "contextKey": row.context_key,
        "unitKey": row.unit_key,
        "unitLabel": row.unit_label,
        "sourceKey": row.source_key,
        "name": row.name,
        "factor": row.factor,
    }


def _imports(year_set_id: UUID) -> list[tuple[FactorImport, WorkbookUpload]]:
    records = list(FactorImport.objects.filter(year_set_id=year_set_id).order_by("created_at"))
    uploads = WorkbookUpload.objects.in_bulk([r.upload_id for r in records])
    return [(r, uploads[r.upload_id]) for r in records]


# Choice coverage ----------------------------------------------------------------------

UNIT_RESOLVER = "getAvailableUnits"


def choice_coverage(
    year_set: FactorYearSet, factor_contexts: set[str]
) -> tuple[list[str], list[str]] | None:
    """Context keys the form's choices can produce that have no factors, and factor contexts
    no combination of choices produces. The key is today's: the non-empty values of the unit
    field's `dependsOn` fields, joined with dots (calculate-emission.ts:258-262)."""
    form = load_form(year_set.method, year_set.question_code, year_set.year)
    if form is None:
        return None
    fields = {f["id"]: f for f in form["fields"]}
    unit_field = next(
        (f for f in form["fields"] if (f.get("options") or {}).get("resolver") == UNIT_RESOLVER),
        None,
    )
    if unit_field is None:
        return None
    lists = _choice_lists(year_set.pk)
    produced: set[str] = set()
    for payload in _payloads(unit_field["options"]["dependsOn"], fields, lists, {}):
        deps = depends_on_fields(unit_field["options"]["dependsOn"], payload)
        key = ".".join(str(payload[d]) for d in deps if payload.get(d))
        if key:
            produced.add(key)
    lowered = {c.lower() for c in factor_contexts}
    # Today's lookup tries the exact key, then a case-insensitive one (resolvers.ts:127-162).
    without_factors = sorted(
        k for k in produced if k not in factor_contexts and k.lower() not in lowered
    )
    produced_lower = {k.lower() for k in produced}
    without_choices = sorted(c for c in factor_contexts if c.lower() not in produced_lower)
    return without_factors, without_choices


ListKey = tuple[str, tuple[str, ...]]


def _choice_lists(year_set_id: UUID) -> dict[ListKey, list[str]]:
    lists = {
        list_id: (name, tuple(path))
        for list_id, name, path in ChoiceList.objects.filter(year_set_id=year_set_id).values_list(
            "id", "name", "path"
        )
    }
    out: dict[ListKey, list[str]] = {key: [] for key in lists.values()}
    for list_id, value in (
        ChoiceItem.objects.filter(choice_list_id__in=list(lists))
        .order_by("choice_list_id", "position")
        .values_list("choice_list_id", "value")
    ):
        out[lists[list_id]].append(value)
    return out


def depends_on_fields(depends_on: Any, payload: Mapping[str, Any]) -> list[str]:
    if isinstance(depends_on, list):
        return depends_on
    conditional = depends_on["conditional"]
    cases: dict[str, list[str]] = conditional["cases"]
    value = payload.get(conditional["field"])
    return cases[value] if value and value in cases else cases["default"]


def _options(
    field_def: Mapping[str, Any], lists: dict[ListKey, list[str]], payload: Mapping[str, Any]
) -> list[str]:
    options = field_def.get("options") or {}
    if "static" in options:
        return lists.get((options["static"]["choiceList"], ()), [])
    resolver = options.get("resolver")
    if resolver is None or resolver == UNIT_RESOLVER:
        return []
    path = tuple(str(payload.get(d, "")) for d in depends_on_fields(options["dependsOn"], payload))
    name = f"resolver:{resolver}"
    if (name, path) in lists:
        return lists[(name, path)]
    lowered = tuple(p.lower() for p in path)
    for (list_name, list_path), values in lists.items():
        if list_name == name and tuple(p.lower() for p in list_path) == lowered:
            return values
    return []


def _payloads(
    depends_on: Any,
    fields: Mapping[str, Mapping[str, Any]],
    lists: dict[ListKey, list[str]],
    payload: dict[str, Any],
) -> Iterator[dict[str, Any]]:
    """Every combination of choices for the unit field's dependencies, filling fields in the
    order a person would (a field's own dependencies first)."""
    pending = [d for d in _all_deps(depends_on, fields) if d not in payload]
    if not pending:
        yield payload
        return
    field_id = pending[0]
    field_def = fields.get(field_id)
    values = _options(field_def, lists, payload) if field_def else []
    if not values:
        # A field with no options leaves its part of the key empty, as today's join does.
        yield from _payloads(depends_on, fields, lists, {**payload, field_id: ""})
        return
    for value in values:
        yield from _payloads(depends_on, fields, lists, {**payload, field_id: value})


def _all_deps(depends_on: Any, fields: Mapping[str, Mapping[str, Any]]) -> list[str]:
    roots: Sequence[str]
    if isinstance(depends_on, list):
        roots = depends_on
    else:
        conditional = depends_on["conditional"]
        roots = [
            conditional["field"],
            *dict.fromkeys(f for case in conditional["cases"].values() for f in case),
        ]
    ordered: list[str] = []

    def visit(field_id: str, seen: frozenset[str]) -> None:
        if field_id in ordered or field_id in seen:
            return
        options = (fields.get(field_id) or {}).get("options") or {}
        inner = options.get("dependsOn")
        if inner is not None:
            for dep in _all_deps(inner, fields) if inner is not depends_on else []:
                visit(dep, seen | {field_id})
        ordered.append(field_id)

    for root in roots:
        visit(root, frozenset())
    return ordered
