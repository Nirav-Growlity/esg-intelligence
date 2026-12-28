"""Staff reads for the factors screen (factors.md, Operations 1, 2 and 7; ADR 0013).
Writes are operations (factors/operations). Every read needs `emission_factors.view`."""

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from django.http import HttpRequest
from django.utils import timezone
from ninja import Query, Router
from ninja.errors import HttpError

from accounts.http_auth import SessionAuth
from accounts.models import User
from accounts.principal import Principal
from core.locale import request_locale
from core.problems import Problem
from core.schema import Schema
from factors import publication
from factors.lookup import CEA_CONTEXT, CEA_ROWS_QUESTION
from factors.models import ChoiceItem, ChoiceList, DatedFactor, FactorYearSet, Method, YearSetStatus
from factors.publication import FIRST_YEAR
from ghg.forms import FORMS_DIR, load_form
from ghg.labels import question_text
from tenancy.scope import current, scoped

router = Router(tags=["factors"], by_alias=True, auth=SessionAuth())

ERRORS: dict[int, Any] = {401: Problem, 403: Problem, 404: Problem, 422: Problem}
VIEW = "emission_factors.view"
MethodName = Literal["defra", "ghgp"]


def _principal(request: HttpRequest) -> Principal:
    principal: Principal = request.auth  # type: ignore[attr-defined]
    principal.require_staff(VIEW)
    return principal


def _code_order(code: str) -> tuple[int, str]:
    digits = "".join(ch for ch in code if ch.isdigit())
    return (int(digits) if digits else 0, code)


class Question(Schema):
    code: str
    title: str


class Catalog(Schema):
    questions: list[Question]
    years: list[int]


def _questions(method: str, locale: str) -> list[Question]:
    now = timezone.now().year
    questions = []
    folder = FORMS_DIR / method
    for code in sorted((p.name for p in folder.iterdir() if p.is_dir()), key=_code_order):
        form = load_form(method, code, now)
        if form is not None:
            # Today's page reads `questions.title` in the page's locale (jsonLocale), not the form.
            title = question_text(code, "title", locale) or form.get("title") or code
            questions.append(Question(code=code, title=title))
    return questions


@router.get("/catalog", response={200: Catalog, **ERRORS}, operation_id="factors_catalog")
def catalog(request: HttpRequest, method: MethodName) -> Catalog:
    _principal(request)
    now = timezone.now().year
    questions = _questions(method, request_locale(request))
    # Today's year list: the current year down to 2015 (GetEmissionFactorValues.ts:103-110).
    return Catalog(questions=questions, years=list(range(now, FIRST_YEAR - 1, -1)))


class Person(Schema):
    id: UUID
    name: str


class SetSummary(Schema):
    id: UUID
    year: int
    revision: int
    status: str
    created_at: datetime
    created_by: Person | None
    approved_by: Person | None
    approved_at: datetime | None
    published_by: Person | None
    published_at: datetime | None


class DraftSummary(SetSummary):
    base_year: int | None
    base_revision: int | None
    contributors: list[Person]
    # The caller started, edited or imported into it, so may not approve or publish it.
    you_worked_on_it: bool


class SetView(Schema):
    # The published set the lookup serves for this year, or None.
    in_effect: SetSummary | None
    # The year the set in effect belongs to: earlier than asked for on a DEFRA fallback.
    from_year: int | None
    revisions: list[SetSummary]
    draft: DraftSummary | None


def _people(ids: set[Any]) -> dict[str, Person]:
    wanted = {str(i) for i in ids if i}
    if not wanted:
        return {}
    with scoped(current().platform()):
        rows = User.objects.filter(pk__in=wanted).values_list("id", "name")
        return {str(pk): Person(id=pk, name=name) for pk, name in rows}


def _summary(year_set: FactorYearSet, people: dict[str, Person]) -> dict[str, Any]:
    def who(value: Any) -> Person | None:
        return people.get(str(value)) if value else None

    return {
        "id": year_set.pk,
        "year": year_set.year,
        "revision": year_set.revision,
        "status": _status(year_set),
        "created_at": year_set.created_at,
        "created_by": who(year_set.created_by),
        "approved_by": who(year_set.approved_by),
        "approved_at": year_set.approved_at,
        "published_by": who(year_set.published_by),
        "published_at": year_set.published_at,
    }


def _status(year_set: FactorYearSet) -> str:
    """An approved draft reads as `approved`; the table keeps it a draft until published."""
    if year_set.status == YearSetStatus.DRAFT and year_set.approved_by is not None:
        return "approved"
    return year_set.status


def _in_effect(method: str, code: str, year: int) -> FactorYearSet | None:
    """The lookup's own rule (factors.lookup._published_set): GHG Protocol has no fallback."""
    sets = FactorYearSet.objects.filter(
        method=method, question_code=code, status=YearSetStatus.PUBLISHED
    )
    if method == Method.DEFRA:
        return sets.filter(year__lte=year).order_by("-year").first()
    return sets.filter(year=year).first()


class SetRef(Schema):
    id: UUID
    year: int
    revision: int
    status: str
    published_at: datetime | None


class QuestionStatus(Question):
    # The published set the lookup serves for the year (an earlier one on a DEFRA fallback).
    in_effect: SetRef | None
    # The year's open draft.
    draft: SetRef | None


class OpenDraft(Schema):
    id: UUID
    method: str
    question_code: str
    title: str
    year: int
    revision: int
    status: str
    created_at: datetime
    contributors: list[Person]
    changed: int
    # Changed factors that moved more than the 10% `diff` warns about.
    warnings: int


class Overview(Schema):
    # Every open draft, whichever method and year; the newest first.
    drafts: list[OpenDraft]
    questions: list[QuestionStatus]


class OverviewFilters(Schema):
    method: MethodName
    year: int


@router.get("/overview", response={200: Overview, **ERRORS}, operation_id="factors_overview")
def overview(request: HttpRequest, filters: Query[OverviewFilters]) -> Overview:
    """Where every question of a method stands in a year, and the drafts that are still open."""
    _principal(request)
    locale = request_locale(request)
    drafts = list(
        FactorYearSet.objects.filter(status=YearSetStatus.DRAFT).order_by("-created_at", "-id")
    )
    published = FactorYearSet.objects.filter(
        method=filters.method, status=YearSetStatus.PUBLISHED, year__lte=filters.year
    ).order_by("year")
    if filters.method != "defra":
        published = published.filter(year=filters.year)
    # Oldest first, so the latest year is the one left for each question.
    in_effect = {s.question_code: s for s in published}
    year_drafts = {
        d.question_code: d for d in drafts if (d.method, d.year) == (filters.method, filters.year)
    }
    people = _people({person for d in drafts for person in d.contributors})

    def ref(year_set: FactorYearSet | None) -> SetRef | None:
        if year_set is None:
            return None
        return SetRef(
            id=year_set.pk,
            year=year_set.year,
            revision=year_set.revision,
            status=_status(year_set),
            published_at=year_set.published_at,
        )

    def open_draft(draft: FactorYearSet) -> OpenDraft:
        changed, warnings = publication.change_counts(draft)
        return OpenDraft(
            id=draft.pk,
            method=draft.method,
            question_code=draft.question_code,
            title=question_text(draft.question_code, "title", locale) or draft.question_code,
            year=draft.year,
            revision=draft.revision,
            status=_status(draft),
            created_at=draft.created_at,
            contributors=[people[c] for c in draft.contributors if c in people],
            changed=changed,
            warnings=warnings,
        )

    return Overview(
        drafts=[open_draft(d) for d in drafts],
        questions=[
            QuestionStatus(
                code=q.code,
                title=q.title,
                in_effect=ref(in_effect.get(q.code)),
                draft=ref(year_drafts.get(q.code)),
            )
            for q in _questions(filters.method, locale)
        ],
    )


class SetFilters(Schema):
    method: MethodName
    question_code: str
    year: int


@router.get("/sets", response={200: SetView, **ERRORS}, operation_id="factors_sets")
def sets(request: HttpRequest, filters: Query[SetFilters]) -> SetView:
    principal = _principal(request)
    method, code, year = filters.method, filters.question_code.upper(), filters.year
    in_effect = _in_effect(method, code, year)
    revisions = list(
        FactorYearSet.objects.filter(method=method, question_code=code, year=year)
        .exclude(status=YearSetStatus.DRAFT)
        .order_by("-revision")
    )
    draft = FactorYearSet.objects.filter(
        method=method, question_code=code, year=year, status=YearSetStatus.DRAFT
    ).first()
    base = (
        FactorYearSet.objects.filter(pk=draft.base_set_id).first()
        if draft and draft.base_set_id
        else None
    )
    ids: set[Any] = set()
    for s in [*revisions, *([in_effect] if in_effect else []), *([draft] if draft else [])]:
        ids |= {s.created_by, s.approved_by, s.published_by}
    if draft:
        ids |= set(draft.contributors)
    people = _people(ids)
    draft_view = None
    if draft is not None:
        draft_view = DraftSummary(
            **_summary(draft, people),
            base_year=base.year if base else None,
            base_revision=base.revision if base else None,
            contributors=[people[c] for c in draft.contributors if c in people],
            you_worked_on_it=str(principal.user.pk) in draft.contributors,
        )
    return SetView(
        in_effect=SetSummary(**_summary(in_effect, people)) if in_effect else None,
        from_year=in_effect.year if in_effect else None,
        revisions=[SetSummary(**_summary(r, people)) for r in revisions],
        draft=draft_view,
    )


class Column(Schema):
    field_id: str
    label: str


class Row(Schema):
    context_key: str
    # One label per column, in column order; "" where the key has no part for it.
    context: list[str]
    unit_key: str
    unit_label: str
    source_key: str
    name: str
    # Decimal string with the stored digits, never a float; null stays null.
    factor: str | None


class SetRows(Schema):
    id: UUID
    method: str
    question_code: str
    year: int
    revision: int
    status: str
    columns: list[Column]
    rows: list[Row]


def _set(set_id: UUID) -> FactorYearSet:
    found = FactorYearSet.objects.filter(pk=set_id).first()
    if found is None:
        raise HttpError(404, "Factor set not found.")
    return found


def _labels(year_set: FactorYearSet) -> tuple[list[Column], Any]:
    """Columns and labels as today's admin page builds them (loadQuestionConfig.ts:112-258):
    the context key's parts map to the unit field's dependencies in order; a label comes from
    the field's options, else the resolver tree, else the raw value."""
    form = load_form(year_set.method, year_set.question_code, year_set.year)
    if form is None:
        return [], lambda key: [key]
    fields = {f["id"]: f for f in form["fields"]}
    unit_field = next(
        (
            f
            for f in form["fields"]
            if (f.get("options") or {}).get("resolver") == publication.UNIT_RESOLVER
        ),
        None,
    )
    if unit_field is None:
        return [], lambda key: [key]
    depends_on = unit_field["options"]["dependsOn"]
    if isinstance(depends_on, list):
        column_ids = list(depends_on)
    else:
        cases = depends_on["conditional"]["cases"]
        column_ids = list(dict.fromkeys(f for case in cases.values() for f in case))
    columns = [
        Column(field_id=f, label=(fields.get(f) or {}).get("label") or f) for f in column_ids
    ]
    option_labels = _option_labels(year_set.pk)

    def context(key: str) -> list[str]:
        parts = key.split(".")
        if isinstance(depends_on, list):
            deps = depends_on
        else:
            conditional = depends_on["conditional"]
            payload = {conditional["field"]: parts[0]} if parts else {}
            deps = publication.depends_on_fields(depends_on, payload)
        by_field: dict[str, str] = dict(zip(deps, parts, strict=False))
        return [
            option_labels.get(by_field[f], by_field[f]) if f in by_field else "" for f in column_ids
        ]

    return columns, context


def _option_labels(year_set_id: UUID) -> dict[str, str]:
    lists = ChoiceList.objects.filter(year_set_id=year_set_id).values_list("id", flat=True)
    labels: dict[str, str] = {}
    for value, option in (
        ChoiceItem.objects.filter(choice_list_id__in=list(lists))
        .order_by("choice_list_id", "position")
        .values_list("value", "option")
    ):
        if isinstance(option, dict) and option.get("label") and value not in labels:
            labels[value] = str(option["label"])
    return labels


def _text(value: Decimal | None) -> str | None:
    return None if value is None else format(value, "f")


@router.get(
    "/sets/{set_id}/rows", response={200: SetRows, **ERRORS}, operation_id="factors_set_rows"
)
def set_rows(request: HttpRequest, set_id: UUID) -> SetRows:
    _principal(request)
    year_set = _set(set_id)
    columns, context = _labels(year_set)
    return SetRows(
        id=year_set.pk,
        method=year_set.method,
        question_code=year_set.question_code,
        year=year_set.year,
        revision=year_set.revision,
        status=_status(year_set),
        columns=columns,
        rows=[
            Row(
                context_key=r.context_key,
                context=context(r.context_key),
                unit_key=r.unit_key,
                unit_label=r.unit_label,
                source_key=r.source_key,
                name=r.name,
                factor=_text(r.factor),
            )
            for r in publication.factor_rows(year_set.pk)
        ],
    )


class FactorRef(Schema):
    context_key: str
    # Labels per column of the set's rows, as in `Row.context`.
    context: list[str]
    unit_key: str
    unit_label: str
    source_key: str
    name: str
    factor: str | None


class Change(FactorRef):
    old_name: str
    old_factor: str | None
    # Today's % change to one decimal; null when the old value is not above zero.
    percent: str | None
    warn: bool


class UnitRef(Schema):
    context_key: str
    context: list[str]
    unit_key: str


class WorkbookRow(Schema):
    id: str
    descriptor: str
    uom: str = ""
    factor: str | None = None
    was: str | None = None


class ImportSummary(Schema):
    file_name: str
    sha256: str
    version: str
    created_at: datetime
    changed: int
    unchanged: int
    added_units: list[UnitRef]
    empty: list[WorkbookRow]
    renamed: list[WorkbookRow]
    missing: list[WorkbookRow]
    unmapped: list[WorkbookRow]


class DiffView(Schema):
    base_year: int | None
    base_revision: int | None
    changed: list[Change]
    added_contexts: list[str]
    removed_contexts: list[str]
    added_units: list[UnitRef]
    removed_units: list[UnitRef]
    added_sources: list[FactorRef]
    removed_sources: list[FactorRef]
    choices_without_factors: list[str] | None
    factors_without_choices: list[str] | None
    imports: list[ImportSummary]


def _ref(row: dict[str, Any]) -> dict[str, Any]:
    return {**row, "factor": _text(row["factor"])}


def _workbook_rows(rows: list[dict[str, Any]]) -> list[WorkbookRow]:
    return [
        WorkbookRow(
            id=r["id"],
            descriptor=r.get("descriptor", ""),
            uom=r.get("uom", ""),
            factor=str(r["factor"]) if r.get("factor") is not None else None,
            was=r.get("was"),
        )
        for r in rows
    ]


@router.get(
    "/sets/{set_id}/diff", response={200: DiffView, **ERRORS}, operation_id="factors_set_diff"
)
def set_diff(request: HttpRequest, set_id: UUID) -> DiffView:
    _principal(request)
    year_set = _set(set_id)
    found = publication.diff(year_set)
    _, context = _labels(year_set)

    def unit(u: dict[str, str]) -> UnitRef:
        return UnitRef(**u, context=context(u["contextKey"]))

    def ref(r: dict[str, Any]) -> FactorRef:
        return FactorRef(**_ref(r), context=context(r["contextKey"]))

    base = (
        FactorYearSet.objects.filter(pk=year_set.base_set_id).first()
        if year_set.base_set_id
        else None
    )
    return DiffView(
        base_year=base.year if base else None,
        base_revision=base.revision if base else None,
        changed=[
            Change(
                context_key=c["contextKey"],
                context=context(c["contextKey"]),
                unit_key=c["unitKey"],
                unit_label=c["unitLabel"],
                source_key=c["sourceKey"],
                name=c["name"],
                factor=_text(c["factor"]),
                old_name=c["oldName"],
                old_factor=_text(c["oldFactor"]),
                percent=_text(c["percent"]),
                warn=c["warn"],
            )
            for c in found.changed
        ],
        added_contexts=found.added_contexts,
        removed_contexts=found.removed_contexts,
        added_units=[unit(u) for u in found.added_units],
        removed_units=[unit(u) for u in found.removed_units],
        added_sources=[ref(s) for s in found.added_sources],
        removed_sources=[ref(s) for s in found.removed_sources],
        choices_without_factors=found.choices_without_factors,
        factors_without_choices=found.factors_without_choices,
        imports=[
            ImportSummary(
                file_name=i["fileName"],
                sha256=i["sha256"],
                version=i["version"],
                created_at=i["createdAt"],
                changed=i.get("changed", 0),
                unchanged=i.get("unchanged", 0),
                added_units=[unit(u) for u in i.get("addedUnits", [])],
                empty=_workbook_rows(i.get("empty", [])),
                renamed=_workbook_rows(i.get("renamed", [])),
                missing=_workbook_rows(i.get("missing", [])),
                unmapped=_workbook_rows(i.get("unmapped", [])),
            )
            for i in found.imports
        ],
    )


class CeaRow(Schema):
    id: UUID
    period_key: str
    factor: str
    from_month: int
    from_year: int
    to_month: int | None
    to_year: int | None
    notes: str


class CeaFilters(Schema):
    limit: int = 100


@router.get("/cea", response={200: list[CeaRow], **ERRORS}, operation_id="factors_cea")
def cea(request: HttpRequest, filters: Query[CeaFilters]) -> list[CeaRow]:
    _principal(request)
    rows = DatedFactor.objects.filter(
        question_code=CEA_ROWS_QUESTION, context_key=CEA_CONTEXT, active=True
    ).order_by("-from_year", "-from_month")[: max(1, min(filters.limit, 500))]
    return [
        CeaRow(
            id=r.pk,
            period_key=r.period_key,
            factor=format(r.factor, "f"),
            from_month=r.from_month,
            from_year=r.from_year,
            to_month=r.to_month,
            to_year=r.to_year,
            notes=r.notes,
        )
        for r in rows
    ]
