"""GHG entry writes (entries.md E2 to E8, calculation.md "Operations").

Each operation keeps today's checks in today's order and today's messages. The deliberate
differences: every lookup and write by id carries the org (S29); unexpected errors answer a
generic message instead of the raw exception text (S29/edge case 22); update answers the real
validation and calculation messages instead of "Error updating assessment" (edge case 3, a wrong
message); a result that is not a number is refused (ADR 0016); the month is stored as 1 to 12
(ADR 0016); files are checked on the server (`start_upload`, files.md FIX).

Inputs are taken raw (any JSON value), because today's first check is JavaScript truthiness of
each field and the later checks coerce the way JavaScript does.
"""

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from decimal import Decimal
from typing import Any, Final
from uuid import UUID

import structlog
from django.db import DatabaseError, connection, transaction
from django.db.models import Q
from django.utils import timezone
from pydantic import Field

from accounts.models import User
from agents.builtin import DOCUMENTS_FOLDER
from audit.writer import record
from core.messages import message
from core.schema import Schema
from factors.lookup import CEA_CONTEXT, CEA_QUESTIONS, CEA_ROWS_QUESTION, CEA_UNIT, Resolved
from factors.models import DatedFactor, Factor, Method
from files import uploads
from files.storage import store
from files.uploads import UploadRefused
from ghg import attachments
from ghg import calc as calculator
from ghg import entry_rules as rules
from ghg.calc import Calculation, CalculationError, calculate, jsnum
from ghg.calc.jsnum import UNDEFINED, or_, truthy
from ghg.calc.protocol import ProtocolCalculation
from ghg.config import ConfigNotFound, entry_config
from ghg.legacy_config import MissingFormData
from ghg.models import ApprovalStatus, Entry
from ghg.questions import Category, Question, feature_for_code, is_protocol_code, lookup
from ghg.totals.rows import DEFRA_CODES, PROTOCOL_CODES
from ghg.validation import MONTH_MAP_TO_NUM, validate
from operations.core import Context, Operation, OperationError
from operations.registry import register
from orgs.models import Organization
from sites.cv_overrides import CvOverride, cv_override_for
from sites.models import Site
from tenancy.scope import current, scoped

log = structlog.get_logger(__name__)

MODULE: Final = "ghg"
OBJECT_TYPE: Final = "entries"
# C rows share `ghg_entry` but keep today's audit object type (ADR 0019).
PROTOCOL_OBJECT_TYPE: Final = "ghg_protocol_entries"
Q17_REMARK: Final = "Auto-generated from Q4 Purchased Electricity"
Q17_TITLE: Final = "Transmission & Distribution Loss"
# Today's JSON form files carry "version": "1.0.0", except Q6, Q7 and Q8, which carry none.
FORM_VERSION: Final = "1.0.0"
UNVERSIONED: Final = frozenset({"Q6", "Q7", "Q8"})
# zod's uuid(): RFC 9562 versions 1 to 8, plus the nil and max UUIDs.
_UUID_TEXT: Final = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-8][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}"
    r"|00000000-0000-0000-0000-000000000000|ffffffff-ffff-ffff-ffff-ffffffffffff"
)


def _refusal(status: int, type_: str, detail: str) -> OperationError:
    return OperationError(status, type_, detail)


MISSING = _refusal(400, "missing_fields", "Missing required fields")
FEATURE_OFF = _refusal(403, "feature_unavailable", "Feature unavailable")
INVALID_PERIOD = _refusal(400, "invalid_period", "Invalid month or year provided")
FUTURE_PERIOD = _refusal(400, "future_period", "Cannot add future data")
SITE_NOT_FOUND = _refusal(404, "not_found", "Site not found")
NO_SITE_ACCESS = _refusal(403, "no_site_access", "You do not have access to this site.")
QUESTION_NOT_FOUND = _refusal(404, "not_found", "Question not found")
CONFIG_NOT_FOUND = _refusal(404, "not_found", "Form config not found")
ENTRY_NOT_FOUND = _refusal(404, "not_found", "Entry not found")


# Wire shapes


class SavedEntry(Schema):
    """One row a write saved, or would save in a dry run (then `id` is None)."""

    id: UUID | None
    question_code: str
    month: int
    year: int
    # The stored text as a decimal string; None for a skip.
    emission: Decimal | None
    approval_status: str
    # The stored payload, numbers as JSON numbers.
    info: dict[str, Any]


class SavedEntries(Schema):
    # The saved row first, then the rows it created: the Q17 of a Q4, a return flight.
    entries: list[SavedEntry]


class EntryChange(Schema):
    # False when today's rules leave everything as it was (an unchanged approved entry, a
    # second skip).
    changed: bool


class EntryUpdate(Schema):
    # False when today's rules leave everything as it was (an unchanged approved entry).
    changed: bool
    # The edited row as saved (or as a dry run would save it), then its synced Q4/Q17 partner.
    entries: list[SavedEntry]


class DeletedEntries(Schema):
    # The rows deleted, linked Q4/Q17 partners included.
    deleted: int


class BulkSavedRow(Schema):
    # The grid row the entry came from: `rowIndices[i]`, else `startIndex + i`.
    index: int | None
    entry: SavedEntry


class BulkSaved(Schema):
    results: list[BulkSavedRow]
    total: int


class CreateEntryIn(Schema):
    site_id: Any = None
    month: Any = None
    year: Any = None
    question_code: Any = None
    form_payload: Any = None


class UpdateEntryIn(Schema):
    entry_id: Any = None
    form_payload: Any = None
    question_code: Any = None
    # Prices the edit with this year's factors; the stored period never changes (kept quirk).
    year: Any = None


class DeleteEntryIn(Schema):
    entry_id: Any = None
    # Only chooses the table: a C code is a GHG Protocol entry (M5).
    question_code: Any = None


class BulkDeleteIn(Schema):
    entry_ids: Any = None
    question_code: Any = None


class SkipEntryIn(Schema):
    site_id: Any = None
    month: Any = None
    year: Any = None
    question_code: Any = None
    remark: Any = None


class BulkCreateIn(Schema):
    site_id: Any = None
    month: Any = None
    year: Any = None
    question_code: Any = None
    entries: Any = None
    start_index: int = 0
    # One grid row number per entry.
    row_indices: Any = Field(default=None)
    # Groups every batch of one upload in the audit log; a UUID when sent.
    import_id: Any = Field(default=None)
    # Refuses an import id that already holds entries. A caller that gives each batch its own
    # can send one again when its answer got lost, without saving it twice.
    once: bool = False


# The caller


@dataclass
class Caller:
    user: User
    org: Organization | None

    def feature_on(self, key: str | None) -> bool:
        return rules.feature_on(self.org, key)

    def require_org(self) -> Organization:
        # Gated by a feature check first, which an org-less caller never passes.
        if self.org is None:
            raise FEATURE_OFF
        return self.org


def _caller(ctx: Context) -> Caller:
    user = ctx.signed_in().user
    org = Organization.objects.filter(pk=user.org_id).first() if user.org_id else None
    return Caller(user=user, org=org)


def _code(value: Any) -> str:
    return value if isinstance(value, str) else jsnum.js_string(value)


def _require_feature(caller: Caller, code: str) -> None:
    if not caller.feature_on(feature_for_code(code)):
        raise FEATURE_OFF


def _site_for(caller: Caller, site_id: Any) -> Site:
    org = caller.require_org()
    site = rules.live_site(org, site_id)
    if site is None:
        raise SITE_NOT_FOUND
    if not rules.reaches(caller.user, site.pk):
        raise NO_SITE_ACCESS
    return site


def _question_for(code: str) -> Question | Category:
    question = lookup(code)
    if question is None:
        raise QUESTION_NOT_FOUND
    return question


def _method(code: str) -> str:
    return Method.GHGP if is_protocol_code(code) else Method.DEFRA


def _object_type(code: str) -> str:
    return PROTOCOL_OBJECT_TYPE if is_protocol_code(code) else OBJECT_TYPE


def _config(code: str, year: int, month: int | None, bulk: bool) -> tuple[dict[str, Any], Resolved]:
    try:
        return entry_config(code, year, month, bulk, method=_method(code))
    except (ConfigNotFound, MissingFormData) as err:
        raise CONFIG_NOT_FOUND from err


def _config_or_none(
    code: str, year: int | None, month: int | None, bulk: bool
) -> tuple[dict[str, Any], Resolved] | None:
    if year is None:
        return None
    try:
        return entry_config(code, year, month, bulk, method=_method(code))
    except ConfigNotFound, MissingFormData:
        return None


def _validation_failed(errors: dict[str, str]) -> OperationError:
    return OperationError(
        422,
        "validation_failed",
        "Validation failed: " + ", ".join(errors.values()),
        errors=[{"field": f"formPayload.{k}", "message": v} for k, v in errors.items()],
    )


def _calculation_failed(err: CalculationError) -> OperationError:
    return OperationError(422, "calculation_failed", f"Error: {err}")


# Stored payloads


def _named(
    info: dict[str, Any],
    calc: Calculation,
    payload: Mapping[str, Any],
    *,
    source_fallback: Any,
    label_fallback: Any = UNDEFINED,
    unit_label_fallback: Any,
) -> None:
    """The named keys every writer sets after its spread (insert/route.ts:191-198)."""
    info["emissionFactor"] = calc.factor
    info["emissionSource"] = or_(calc.source_key, source_fallback)
    label = UNDEFINED if calc.source_label is None else calc.source_label
    info["emissionSourceLabel"] = (
        or_(label, label_fallback) if label_fallback is not UNDEFINED else label
    )
    info["emissions"] = calc.emission
    info["unitLabel"] = or_(calc.unit_label, unit_label_fallback, None)
    if calc.energy:
        info["energy"] = calc.energy


def _insert_info(payload: Mapping[str, Any], calc: Calculation) -> dict[str, Any]:
    """Insert spreads the whole calculator result before the named keys (json-shapes.md)."""
    info = dict(payload)
    info["emissions"] = calc.emission
    info["emissionFactor"] = calc.factor
    info["source"] = calc.source_key
    info["sourceLabel"] = UNDEFINED if calc.source_label is None else calc.source_label
    info["unitLabel"] = calc.unit_label
    if calc.energy_present:
        info["energy"] = calc.energy
    _named(
        info,
        calc,
        payload,
        source_fallback=rules.get(payload, "emissionSource"),
        unit_label_fallback=rules.get(payload, "unitLabel"),
    )
    return info


def _row_info(payload: Mapping[str, Any], calc: Calculation) -> dict[str, Any]:
    """Update and bulk store named keys only (update/route.ts:182, bulk-insert/route.ts:315)."""
    info = dict(payload)
    _named(
        info,
        calc,
        payload,
        source_fallback=rules.get(payload, "emissionSource"),
        unit_label_fallback=rules.get(payload, "unitLabel"),
    )
    return info


def _q17_payload(payload: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "type": rules.get(payload, "type"),
        "unit": rules.get(payload, "unit"),
        "consumption": rules.get(payload, "consumption"),
        "remark": or_(rules.get(payload, "remark"), Q17_REMARK),
    }


def _q17_info(
    q17: Mapping[str, Any], calc: Calculation, parent: Mapping[str, Any]
) -> dict[str, Any]:
    info = dict(q17)
    _named(
        info,
        calc,
        q17,
        source_fallback="System",
        label_fallback="System",
        unit_label_fallback=rules.get(parent, "unitLabel"),
    )
    return info


def _immutable(
    config: Mapping[str, Any], stored: Mapping[str, Any], new: Mapping[str, Any]
) -> dict[str, Any]:
    """extractImmutableFactorFields (update/route.ts:469): the stored select, file, unit and
    factor values the calculation uses in place of the submitted ones."""
    keys: dict[str, None] = {}
    for f in config.get("fields") or []:
        if not isinstance(f, Mapping) or not isinstance(f.get("id"), str):
            continue
        field_id: str = f["id"]
        if f.get("type") == "file" and field_id in new and new[field_id] is None:
            continue
        if f.get("type") in ("select", "file"):
            keys[field_id] = None
        reset = f.get("resetOnChange")
        if isinstance(reset, list) and "unit" in reset:
            keys["unit"] = None
        options = f.get("options")
        if isinstance(options, Mapping) and options.get("resolver") in (
            "getAvailableUnits",
            "getAvailableSources",
        ):
            keys[field_id] = None
    for key in ("emissionFactor", "emissionSource", "emissionSourceLabel", "unit", "unitLabel"):
        keys[key] = None
    return {k: stored[k] for k in keys if k in stored}


# GHG Protocol rows (calculate-ghg-emission.ts; ADR 0019)


def _protocol_named(
    info: dict[str, Any], result: Mapping[str, Any], payload: Mapping[str, Any], emissions: Any
) -> None:
    """The named keys after the spread (insert/route.ts:191-197). A branch with no factor
    returns no `emissionFactor`, so the key is dropped, a client-sent one too."""
    info["emissionFactor"] = rules.get(result, "emissionFactor")
    info["emissionSource"] = or_(rules.get(result, "source"), rules.get(payload, "emissionSource"))
    info["emissionSourceLabel"] = rules.get(result, "sourceLabel")
    info["emissions"] = emissions
    info["unitLabel"] = or_(rules.get(result, "unitLabel"), rules.get(payload, "unitLabel"), None)


def _protocol_info(
    payload: Mapping[str, Any], calc: ProtocolCalculation, *, insert: bool
) -> dict[str, Any]:
    """Insert spreads the whole result (`emissions_<methodology>`, C6's `consumption`, C7's
    `ad_emission_factor`, the C14/C15 allocation keys); update and bulk store the named keys
    only."""
    info = {**payload, **calc.result} if insert else dict(payload)
    _protocol_named(info, calc.result, payload, calc.emission_js)
    return info


# The factor reference (proposal 5.5)


@dataclass(frozen=True)
class Reference:
    year_set_id: UUID | None = None
    dataset_id: UUID | None = None
    dated_id: UUID | None = None
    context_key: str | None = None
    unit_key: str | None = None


def _reference(
    code: str, calc: Calculation, resolved: Resolved, config: Mapping[str, Any], year: int
) -> Reference:
    if calc.reused_stored_factor or calc.context_key is None:
        return Reference()
    return _set_reference(
        code, resolved, config, year, calc.context_key, calc.unit_key, calc.source_key
    )


def _protocol_reference(
    code: str, calc: ProtocolCalculation, resolved: Resolved, config: Mapping[str, Any], year: int
) -> Reference:
    """Only a factor taken from the tables has a reference; a typed one has none."""
    if not calc.picked or calc.context_key is None:
        return Reference()
    return _set_reference(
        code, resolved, config, year, calc.context_key, calc.unit_key, calc.source_key
    )


def _set_reference(
    code: str,
    resolved: Resolved,
    config: Mapping[str, Any],
    year: int,
    context_key: str,
    unit_key: str | None,
    source_key: str | None,
) -> Reference:
    ref = Reference(year_set_id=resolved.year_set_id, context_key=context_key, unit_key=unit_key)
    if source_key is None or unit_key is None:
        return ref
    dataset_id = (
        Factor.objects.filter(
            unit__year_set_id=resolved.year_set_id,
            unit__context_key=context_key,
            unit__unit_key=unit_key,
            source_key=source_key,
        )
        .values_list("dataset_id", flat=True)
        .first()
    )
    if dataset_id is not None:
        return replace(ref, dataset_id=dataset_id)
    if code in CEA_QUESTIONS and (context_key, unit_key) == (CEA_CONTEXT, CEA_UNIT):
        units = config["emissionFactors"].get(context_key, {}).get(str(year), {})
        source = units.get(unit_key, {}).get("source", {}).get(source_key, {})
        name = source.get("name") if isinstance(source, Mapping) else None
        if isinstance(name, str) and name.startswith("CEA "):
            dated = (
                DatedFactor.objects.filter(
                    question_code=CEA_ROWS_QUESTION,
                    context_key=CEA_CONTEXT,
                    unit_key=CEA_UNIT,
                    period_key=name.removeprefix("CEA "),
                    active=True,
                )
                .values_list("pk", "dataset_id")
                .first()
            )
            if dated is not None:
                return replace(ref, dated_id=dated[0], dataset_id=dated[1])
    return ref


def _snapshot(calc: Calculation, ref: Reference) -> dict[str, Any]:
    return {
        "emission": calc.emission,
        "factor_value": calc.factor,
        "factor_unit": ref.unit_key,
        "factor_source_key": calc.source_key,
        "factor_source_name": calc.source_label,
        "factor_context_key": ref.context_key,
        "factor_year_set_id": ref.year_set_id,
        "factor_dataset_id": ref.dataset_id,
        "factor_dated_id": ref.dated_id,
    }


def _protocol_snapshot(calc: ProtocolCalculation, ref: Reference) -> dict[str, Any]:
    """The `emission` column is `info.emissions` rounded half up to 10 places, as today's
    `ghg_protocol_entries.emission` column holds it."""
    return {
        "emission": calc.column,
        "factor_value": calc.factor,
        "factor_unit": ref.unit_key,
        "factor_source_key": calc.source_key,
        "factor_source_name": calc.source_label,
        "factor_context_key": ref.context_key,
        "factor_year_set_id": ref.year_set_id,
        "factor_dataset_id": ref.dataset_id,
        "factor_dated_id": ref.dated_id,
    }


@dataclass(frozen=True)
class _Priced:
    """A calculation as a write stores it: the payload, the snapshot columns, and the two values
    today's unchanged check compares (`info.emissions`, the result's `emissionFactor`)."""

    info: dict[str, Any]
    snapshot: dict[str, Any]
    emissions: Any
    factor: Any
    # A reused stored factor keeps the row's existing reference (DEFRA Q1 to Q11 and Q19).
    keep_reference: bool = False


def _price(
    code: str,
    year: int,
    payload: Mapping[str, Any],
    config: dict[str, Any],
    resolved: Resolved,
    *,
    insert: bool,
    stored_payload: Mapping[str, Any] | None = None,
    cv_override: CvOverride | None = None,
) -> _Priced:
    """Calculates `payload` (raising CalculationError with today's message) and builds what is
    stored from `stored_payload`, the submitted answers, which update prices differently."""
    to_store = payload if stored_payload is None else stored_payload
    if is_protocol_code(code):
        pc = calculator.calculate_protocol(code, year, payload, config)
        return _Priced(
            info=_protocol_info(to_store, pc, insert=insert),
            snapshot=_protocol_snapshot(pc, _protocol_reference(code, pc, resolved, config, year)),
            emissions=pc.emission_js,
            factor=rules.get(pc.result, "emissionFactor"),
        )
    calc = calculate(code, year, payload, config, cv_override=cv_override)
    return _Priced(
        info=_insert_info(to_store, calc) if insert else _row_info(to_store, calc),
        snapshot=_snapshot(calc, _reference(code, calc, resolved, config, year)),
        emissions=calc.emission,
        factor=calc.factor,
        keep_reference=calc.reused_stored_factor,
    )


def _site_cv(code: str, site_id: UUID, payload: Mapping[str, Any]) -> CvOverride | None:
    """The site's own calorific value, which today only Q1 looks up, by the fuel and unit being
    priced (calculate-emission.ts:79). It changes energy only, never the emission."""
    if code != "Q1":
        return None
    return cv_override_for(site_id, payload.get("type"), payload.get("unit"))


def _price_or_none(
    code: str, year: int, payload: Mapping[str, Any], config: dict[str, Any], resolved: Resolved
) -> _Priced | None:
    """For the return leg, which today builds in a try block that only logs."""
    try:
        return _price(code, year, payload, config, resolved, insert=True)
    except (CalculationError, LookupError, TypeError, ValueError, ArithmeticError) as err:
        log.info("ghg_linked_row_skipped", code=code, reason=str(err))
        return None


# Audit


def _question_name(code: str) -> str:
    try:
        return message(f"ghg.questions.{code}.name")
    except KeyError:
        return code


def _audit(
    action: str,
    entry: Entry,
    site: Site,
    *,
    verb: str,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
    source: str = "web",
    detail: str = "",
) -> None:
    """ghgAudit.ts: "<Verb> <question> · <site> · <Mon YYYY>[ · <detail>]", "Auto-" for system
    rows."""
    if source == "system":
        verb = f"Auto-{verb.lower()}"
    parts = [
        f"{verb} {_question_name(entry.question_code)}",
        site.name,
        rules.period_label(entry.month, entry.year),
        detail,
    ]
    record(
        action=action,
        module=MODULE,
        object_type=_object_type(entry.question_code),
        object_id=entry.pk,
        summary=" · ".join(p for p in parts if p),
        before=_audited(before),
        after=_audited(after),
        site_id=site.pk,
        ques_code=entry.question_code,
        period_start=rules.period_start(entry.month, entry.year),
        source=source,
    )


def _audited(snapshot: dict[str, Any] | None) -> dict[str, Any] | None:
    return None if snapshot is None else rules.wire(rules.stored(snapshot))


def _meta(entry: Entry, site: Site, title: Any, **extra: Any) -> dict[str, Any]:
    return {
        "questionCode": entry.question_code,
        "questionTitle": title,
        "siteId": str(site.pk),
        "siteName": site.name,
        "month": str(entry.month),
        "year": str(entry.year),
        **extra,
    }


def _nothing_written(code: str) -> None:
    """A save that today's rules leave as it was still counts as audited: an unchanged update
    writes no row (audit.md O1 rule 2)."""
    record(action="update", module=MODULE, object_type=_object_type(code), before={}, after={})


def _out(entry: Entry, dry_run: bool) -> SavedEntry:
    return SavedEntry(
        id=None if dry_run else entry.pk,
        question_code=entry.question_code,
        month=entry.month,
        year=entry.year,
        emission=entry.emission,
        approval_status=entry.approval_status,
        info=rules.wire(entry.info),
    )


# Building rows


@dataclass
class _Row:
    """A row to insert, with what its audit row needs."""

    entry: Entry
    title: Any
    source: str = "web"
    meta: dict[str, Any] = field(default_factory=dict)
    # The row this one belongs to (a Q17's Q4), saved first: its id comes from the database.
    parent: _Row | None = None

    def save(self) -> None:
        if self.parent is not None:
            self.entry.parent = self.parent.entry
        self.entry.save(force_insert=True)


@dataclass(frozen=True)
class _At:
    """Where and by whom a batch of rows is saved."""

    org: Organization
    site: Site
    month: int
    year: int
    status: str
    user: User
    import_id: UUID | None = None


def _new_entry(
    at: _At,
    *,
    question: Question | Category,
    info: dict[str, Any],
    snapshot: dict[str, Any],
    remark: Any = None,
) -> Entry:
    return Entry(
        org=at.org,
        site=at.site,
        question_code=question.code,
        scope=question.scope,
        month=at.month,
        year=at.year,
        info=rules.stored(info),
        remark=remark if isinstance(remark, str) else None,
        approval_status=at.status,
        import_id=at.import_id,
        created_by=at.user.pk,
        updated_by=at.user.pk,
        **snapshot,
    )


def _try_calculate(
    code: str, year: int, payload: Mapping[str, Any], config: Mapping[str, Any]
) -> Calculation | None:
    """For the rows today builds in a try block that only logs: the Q17 child, the return leg,
    the paired Q4/Q17 sync."""
    try:
        return calculate(code, year, payload, config)
    except (CalculationError, LookupError, TypeError, ValueError, ArithmeticError) as err:
        log.info("ghg_linked_row_skipped", code=code, reason=str(err))
        return None


def _q17_child(
    caller: Caller, parent_payload: Mapping[str, Any], year: int, month: int, bulk: bool
) -> tuple[dict[str, Any], dict[str, Any], Calculation, Reference] | None:
    """The Q17 today pre-calculates for a Q4: first source of its own factor, and nothing at all
    (only a log line) when that fails (entries.md, "Linked entries")."""
    loaded = _config_or_none("Q17", year, month, bulk)
    if loaded is None:
        return None
    config, resolved = loaded
    payload = _q17_payload(parent_payload)
    calc = _try_calculate("Q17", year, payload, config)
    if calc is None:
        return None
    info = _q17_info(payload, calc, parent_payload)
    return payload, info, calc, _reference("Q17", calc, resolved, config, year)


def _insert(rows: list[_Row], site: Site) -> None:
    for row in rows:
        row.save()
    for row in rows:
        _audit(
            "insert",
            row.entry,
            site,
            verb="Added",
            after={**row.entry.info, "_meta": row.meta},
            source=row.source,
        )


# Files on entries

# An agent can't upload, so it must not hand on a file the person uploaded (agents/AGENTS.md).
AGENT_FILE = OperationError(422, "agent_file", "Agents can't attach Supporting Documents.")


def _take_upload(
    config: Mapping[str, Any], payload: dict[str, Any]
) -> tuple[dict[str, Any], UUID | None]:
    """The payload without its file field when that names a fresh upload: today's browser sent
    the file beside the payload, never in it (formClient.tsx:145)."""
    field_ = attachments.file_field(config)
    field_id = field_.get("id") if field_ is not None else None
    if not isinstance(field_id, str):
        return payload, None
    upload = attachments.upload_id(payload.get(field_id))
    if upload is None:
        return payload, None
    return {k: v for k, v in payload.items() if k != field_id}, upload


def _claim(upload: UUID, caller: Caller, config: Mapping[str, Any], folder: str) -> str:
    field_ = attachments.file_field(config) or {}
    try:
        return uploads.claim(
            upload, user_id=caller.user.pk, folder=folder, limits=attachments.limits(config)
        )
    except UploadRefused as err:
        raise OperationError(
            422,
            "file_refused",
            str(err),
            errors=[{"field": f"formPayload.{field_.get('id')}", "message": str(err)}],
        ) from err


def _delete_unused_after_commit(org: Organization, key: str, edited: UUID) -> None:
    """Today the edit deleted the old object at once, even when the other leg of a return flight
    still used it, so that leg's download failed. It goes after commit, only when no undeleted
    entry uses it; a failure is logged, as today. A bill serves every entry read from it, some of
    them not confirmed yet: `documents.discard_old` removes it when none is left."""
    if key.startswith(f"{DOCUMENTS_FOLDER}/"):
        return
    in_use = (
        Entry.objects.filter(org_id=org.pk, file_key=key, deleted_at__isnull=True)
        .exclude(pk=edited)
        .exists()
    )
    if in_use:
        return

    def remove() -> None:
        try:
            store().delete([key])
        except Exception:
            log.exception("entry_file_delete_failed", key=key)

    transaction.on_commit(remove)


def _with_file(info: dict[str, Any], key: str | None) -> dict[str, Any]:
    return info if key is None else {**info, "supporting_doc": key}


# Create


@register
class CreateEntry(Operation[CreateEntryIn, SavedEntries]):
    """E2 insert: one entry, its Q17 for a Q4, its return leg for a return flight (Q10, and C6
    air travel). A C row has no Q17 and no parent."""

    name = "ghg.create_entry"
    agent_proposable = True
    input = CreateEntryIn
    output = SavedEntries

    def authorize(self, ctx: Context, data: CreateEntryIn) -> None:
        ctx.signed_in()

    def execute(self, ctx: Context, data: CreateEntryIn) -> SavedEntries:
        body = rules.exact(data.model_dump())
        site_id, month_raw, year_raw = body["site_id"], body["month"], body["year"]
        code_raw, payload = body["question_code"], body["form_payload"]
        if not all(truthy(v) for v in (site_id, month_raw, year_raw, code_raw, payload)):
            raise MISSING
        caller = _caller(ctx)
        code = _code(code_raw)
        _require_feature(caller, code)
        month, year = _period(month_raw, year_raw)
        site = _site_for(caller, site_id)
        org = caller.require_org()
        question = _question_for(code)
        config, resolved = _config(question.code, year, month, False)
        if not isinstance(payload, dict):
            raise _validation_failed({"formPayload": "Form payload must be an object"})
        payload, upload = _take_upload(config, payload)
        if upload is not None and ctx.actor.kind == "agent":
            raise AGENT_FILE
        errors = validate(config, payload, year=year)
        if errors:
            raise _validation_failed(errors)
        try:
            priced = _price(
                code,
                year,
                payload,
                config,
                resolved,
                insert=True,
                cv_override=_site_cv(code, site.pk, payload),
            )
        except CalculationError as err:
            raise _calculation_failed(err) from err
        # Claimed once everything else passed (today stored the file first: files.md, FIX).
        key = (
            _claim(upload, caller, config, attachments.folder(org, site, year, month))
            if upload is not None
            else ctx.attachment_key
        )

        status = rules.approval_status(caller.user, org)
        title = config.get("title")
        at = _At(org, site, month, year, status, caller.user)
        main = _Row(
            _new_entry(
                at,
                question=question,
                info=_with_file(priced.info, key),
                snapshot=priced.snapshot,
            ),
            title,
        )
        main.entry.file_key = key
        rows = [main]

        if code == "Q4" and caller.feature_on("ghg.scope3.defra"):
            child = _q17_child(caller, payload, year, month, False)
            q17 = lookup("Q17")
            if child is not None and q17 is not None:
                q17_payload, info, q17_calc, ref = child
                rows.append(
                    _Row(
                        _new_entry(
                            at,
                            question=q17,
                            info=info,
                            snapshot=_snapshot(q17_calc, ref),
                            remark=q17_payload["remark"],
                        ),
                        Q17_TITLE,
                        source="system",
                        parent=main,
                    )
                )

        if (
            rules.get(payload, "return_flight") == "yes"
            and truthy(rules.get(payload, "origin_airport"))
            and truthy(rules.get(payload, "destination_airport"))
        ):
            remark = rules.get(payload, "remark")
            back = {
                **payload,
                "origin_airport": payload["destination_airport"],
                "destination_airport": payload["origin_airport"],
                "return_flight": "no",
                "remark": f"{jsnum.js_string(remark)} (Return Flight)"
                if truthy(remark)
                else "Return Flight",
            }
            back_priced = _price_or_none(code, year, back, config, resolved)
            if back_priced is not None:
                back_row = _Row(
                    _new_entry(
                        at,
                        question=question,
                        info=_with_file(back_priced.info, key),
                        snapshot=back_priced.snapshot,
                        remark=back["remark"],
                    ),
                    title,
                )
                # insert/route.ts:351: the way back points at the same object.
                back_row.entry.file_key = key
                rows.append(back_row)

        for row in rows:
            row.meta = _meta(row.entry, site, row.title)
            if row.source == "system":
                row.meta.update(questionCode="Q17", autoGenerated=True)
        _insert(rows, site)
        return SavedEntries(entries=[_out(row.entry, ctx.dry_run) for row in rows])


# Update


def _file_removed(
    config: Mapping[str, Any], old: Mapping[str, Any], new: Mapping[str, Any], entry: Entry
) -> bool:
    """update/route.ts:193: a file field the stored entry had and the edit leaves empty."""
    for f in config.get("fields") or []:
        if not isinstance(f, Mapping) or f.get("type") != "file":
            continue
        had = (
            any(
                truthy(rules.get(old, key))
                for key in (f.get("id"), "supporting_doc", "supporting_document")
                if isinstance(key, str)
            )
            or truthy(rules.get(old, "supporting_document_url"))
            or bool(entry.file_key)
        )
        value = rules.get(new, f["id"]) if isinstance(f.get("id"), str) else UNDEFINED
        has_now = value is not UNDEFINED and value is not None and value != ""
        if had and not has_now:
            return True
    return False


def _drop_files(info: dict[str, Any], config: Mapping[str, Any]) -> None:
    for key in ("supporting_doc", "supporting_document", "supporting_document_url", "file_url"):
        info.pop(key, None)
    for f in config.get("fields") or []:
        if isinstance(f, Mapping) and f.get("type") == "file":
            info.pop(str(f.get("id")), None)
            break


@dataclass
class _Paired:
    entry: Entry
    title: Any
    before: dict[str, Any]
    info: dict[str, Any]
    calc: Calculation
    ref: Reference


def _lock_with_partner(org_id: Any, pk: UUID) -> Entry | None:
    """The live entry, locked together with its Q4/Q17 partner in primary-key order, so a Q4 edit
    and an edit of its Q17 can't deadlock, and the sync reads the partner only once it holds the
    lock (no lost update)."""
    live = Entry.objects.live().filter(org_id=org_id)
    entry = live.filter(pk=pk).first()
    if entry is None:
        return None
    ids = [entry.pk]
    if entry.question_code == "Q4":
        child = live.filter(parent_id=entry.pk).order_by("created_at", "pk").first()
        if child is not None:
            ids.append(child.pk)
    elif entry.question_code == "Q17" and entry.parent_id is not None:
        ids.append(entry.parent_id)
    locked = {
        e.pk: e for e in live.filter(pk__in=ids).order_by("pk").select_for_update(of=("self",))
    }
    return locked.get(entry.pk)


def _paired_sync(caller: Caller, entry: Entry, payload: Mapping[str, Any]) -> _Paired | None:
    """update/route.ts:274: a Q4 edit rewrites its first live Q17, a Q17 edit with a parent
    rewrites the Q4, only when the partner's own values change. Any failure only logs."""
    org = caller.require_org()
    live = Entry.objects.live().filter(org_id=org.pk)
    if entry.question_code == "Q4":
        partner = live.filter(parent_id=entry.pk).order_by("created_at", "pk").first()
        partner_code = "Q17"
    elif entry.question_code == "Q17" and entry.parent_id is not None:
        partner = live.filter(pk=entry.parent_id).first()
        partner_code = "Q4"
    else:
        return None
    if partner is None:
        return None
    loaded = _config_or_none(partner_code, partner.year, partner.month, False)
    if loaded is None:
        return None
    config, resolved = loaded
    old: dict[str, Any] = dict(partner.info) if isinstance(partner.info, dict) else {}
    remark = (
        or_(rules.get(payload, "remark"), rules.get(old, "remark"))
        if entry.question_code == "Q4"
        else rules.get(old, "remark")
    )
    paired_payload = {
        **old,
        "type": rules.get(payload, "type"),
        "unit": rules.get(payload, "unit"),
        "consumption": rules.get(payload, "consumption"),
        "remark": remark,
    }
    calc = _try_calculate(
        partner_code,
        partner.year,
        rules.stored({**paired_payload, **_immutable(config, old, paired_payload)}),
        config,
    )
    if calc is None:
        return None
    info = dict(paired_payload)
    _named(
        info,
        calc,
        paired_payload,
        source_fallback=rules.get(old, "emissionSource"),
        label_fallback=rules.get(old, "emissionSourceLabel"),
        unit_label_fallback=rules.get(old, "unitLabel"),
    )
    if not truthy(info["unitLabel"]) and rules.get(old, "unitLabel") is UNDEFINED:
        # `r.unitLabel || old.unitLabel`: no null default here, unlike the other writers.
        info["unitLabel"] = or_(calc.unit_label, UNDEFINED)
    changed = any(not rules.same_value(v, rules.get(old, k)) for k, v in info.items())
    if not changed:
        return None
    return _Paired(
        entry=partner,
        title=config.get("title"),
        before=old,
        info=info,
        calc=calc,
        ref=_reference(partner_code, calc, resolved, config, partner.year),
    )


def _write_snapshot(entry: Entry, calc: Calculation, ref: Reference) -> list[str]:
    return _apply_snapshot(entry, _snapshot(calc, ref), keep_reference=calc.reused_stored_factor)


_VALUE_COLUMNS: Final = ("emission", "factor_value", "factor_source_key", "factor_source_name")
_REFERENCE_COLUMNS: Final = (
    "factor_unit",
    "factor_context_key",
    "factor_year_set",
    "factor_dataset",
    "factor_dated",
)
_FOREIGN_KEYS: Final = frozenset({"factor_year_set", "factor_dataset", "factor_dated"})


def _apply_snapshot(entry: Entry, snapshot: dict[str, Any], *, keep_reference: bool) -> list[str]:
    """The calculation's snapshot; a reused stored factor keeps the row's reference."""
    columns = list(_VALUE_COLUMNS) + ([] if keep_reference else list(_REFERENCE_COLUMNS))
    for column in columns:
        attribute = f"{column}_id" if column in _FOREIGN_KEYS else column
        setattr(entry, attribute, snapshot[attribute])
    return columns


def _resubmit(entry: Entry, status: str, user: User) -> list[str]:
    entry.approval_status = status
    entry.approved_by = None
    entry.approved_at = None
    entry.approval_comment = None
    entry.updated_by = user.pk
    return ["approval_status", "approved_by", "approved_at", "approval_comment", "updated_by"]


@register
class UpdateEntry(Operation[UpdateEntryIn, EntryUpdate]):
    """E3. Kept as today: no period checks, the config year from the body and the month from the
    entry, the stored select, unit and factor values priced while the submitted ones are saved
    (only Q1 to Q11 and Q19 reuse the stored factor itself; Q12 to Q18 and C1 to C15 look it up
    again). A C row compares `info.emissions`, the JavaScript text, in the unchanged check."""

    name = "ghg.update_entry"
    agent_proposable = True
    input = UpdateEntryIn
    output = EntryUpdate

    def authorize(self, ctx: Context, data: UpdateEntryIn) -> None:
        ctx.signed_in()

    def execute(self, ctx: Context, data: UpdateEntryIn) -> EntryUpdate:
        body = rules.exact(data.model_dump())
        entry_id, payload = body["entry_id"], body["form_payload"]
        code_raw, year_raw = body["question_code"], body["year"]
        if not all(truthy(v) for v in (entry_id, payload, code_raw, year_raw)):
            raise MISSING
        caller = _caller(ctx)
        code = _code(code_raw)
        _require_feature(caller, code)
        org = caller.require_org()
        pk = rules.as_uuid(entry_id)
        entry = _lock_with_partner(org.pk, pk) if pk else None
        if entry is None or entry.question_code != code:
            raise ENTRY_NOT_FOUND
        if not rules.reaches(caller.user, entry.site_id):
            raise NO_SITE_ACCESS
        if lock := rules.review_lock(org, [entry.pk], linked=not is_protocol_code(code)):
            raise OperationError(409, "review_lock", lock)
        year = rules.year_number(year_raw)
        loaded = _config_or_none(entry.question_code, year, entry.month, False)
        if loaded is None or year is None:
            raise CONFIG_NOT_FOUND
        config, resolved = loaded
        if not isinstance(payload, dict):
            raise _validation_failed({"formPayload": "Form payload must be an object"})
        payload, upload = _take_upload(config, payload)
        if upload is not None and ctx.actor.kind == "agent":
            raise AGENT_FILE
        errors = validate(config, payload, year=year)
        if errors:
            raise _validation_failed(errors)
        old: dict[str, Any] = dict(entry.info) if isinstance(entry.info, dict) else {}
        priced_payload = {**payload, **_immutable(config, old, payload)}
        try:
            priced = _price(
                code,
                year,
                priced_payload,
                config,
                resolved,
                insert=False,
                stored_payload=payload,
                cv_override=_site_cv(code, entry.site_id, priced_payload),
            )
        except CalculationError as err:
            raise _calculation_failed(err) from err
        site = Site.objects.get(pk=entry.site_id, org_id=org.pk)
        # The entry's own site and month, as today's key (update/route.ts:125).
        new_key = (
            _claim(upload, caller, config, attachments.folder(org, site, entry.year, entry.month))
            if upload is not None
            else None
        )

        info = dict(priced.info)
        removed = _file_removed(config, old, payload, entry)
        if new_key is not None or removed:
            _drop_files(info, config)
        if new_key is not None:
            # update/route.ts:210: under the file field, or supporting_doc without one.
            file_field = attachments.file_field(config) or {}
            info[str(file_field.get("id") or "supporting_doc")] = new_key
        file_ids = {
            f.get("id")
            for f in config.get("fields") or []
            if isinstance(f, Mapping) and f.get("type") == "file"
        }
        answer_keys = dict.fromkeys(
            [f.get("id") for f in config.get("fields") or [] if isinstance(f, Mapping)]
            + list(payload)
        )
        changed = (
            new_key is not None
            or removed
            or any(
                not rules.same_value(rules.get(payload, k), rules.get(old, k))
                for k in answer_keys
                if isinstance(k, str) and k not in file_ids
            )
            or not rules.same_value(priced.emissions, rules.get(old, "emissions"))
            or not rules.same_value(priced.factor, rules.get(old, "emissionFactor"))
        )
        if not changed and entry.approval_status == ApprovalStatus.APPROVED:
            _nothing_written(entry.question_code)
            return EntryUpdate(changed=False, entries=[_out(entry, False)])

        status = rules.approval_status(caller.user, org)
        paired = _paired_sync(caller, entry, payload)

        entry.info = rules.stored(info)
        columns = ["info", "updated_at"]
        columns += _apply_snapshot(entry, priced.snapshot, keep_reference=priced.keep_reference)
        columns += _resubmit(entry, status, caller.user)
        if new_key is not None or removed:
            # A new upload wins over a cleared field (update/route.ts:252).
            gone = entry.file_key
            entry.file_key = new_key
            columns.append("file_key")
            if gone and gone != new_key:
                _delete_unused_after_commit(org, gone, entry.pk)
        entry.save(update_fields=columns)
        _audit(
            "update",
            entry,
            site,
            verb="Updated",
            before=old,
            after={**entry.info, "_meta": _meta(entry, site, config.get("title"))},
        )
        if paired is not None:
            partner = paired.entry
            partner.info = rules.stored(paired.info)
            columns = ["info", "updated_at"]
            columns += _write_snapshot(partner, paired.calc, paired.ref)
            columns += _resubmit(partner, status, caller.user)
            partner.save(update_fields=columns)
            _audit(
                "update",
                partner,
                site,
                verb="Updated",
                before=paired.before,
                after={
                    **partner.info,
                    "_meta": {
                        "questionCode": partner.question_code,
                        "questionTitle": paired.title,
                        "siteId": str(site.pk),
                        "autoSynced": True,
                    },
                },
                source="system",
            )
        saved = [_out(entry, False)]
        if paired is not None:
            saved.append(_out(paired.entry, False))
        return EntryUpdate(changed=True, entries=saved)


# Delete


def _linked_live(org: Organization, ids: list[UUID]) -> list[Entry]:
    """Live children of these rows and the live parents of these rows (delete/route.ts:94)."""
    parents = Entry.objects.filter(org_id=org.pk, pk__in=ids).values("parent_id")
    return list(
        Entry.objects.live()
        .filter(org_id=org.pk)
        .filter(Q(parent_id__in=ids) | Q(pk__in=parents))
        .order_by("created_at", "pk")
    )


def _soft_delete(org: Organization, entries: list[Entry], user: User) -> None:
    now = timezone.now()
    Entry.objects.filter(org_id=org.pk, pk__in=[e.pk for e in entries]).update(
        deleted_at=now, deleted_by=user.pk, updated_at=now
    )


def _audit_deletions(org: Organization, entries: list[Entry], *, source: str) -> None:
    sites = {
        s.pk: s for s in Site.objects.filter(org_id=org.pk, pk__in={e.site_id for e in entries})
    }
    for e in entries:
        _audit("delete", e, sites[e.site_id], verb="Deleted", before=e.info, source=source)


def _delete_with_links(org: Organization, entries: list[Entry], user: User) -> int:
    _soft_delete(org, entries, user)
    linked = _linked_live(org, [e.pk for e in entries])
    if linked:
        _soft_delete(org, linked, user)
    _audit_deletions(org, entries, source="web")
    if linked:
        _audit_deletions(org, linked, source="system")
    return len(entries) + len(linked)


# Site changes (sites.md "Delete site", "Unlock site")


def delete_site_entries(org_id: UUID, site: Site, user_id: UUID) -> int:
    """Deleting a site soft-deletes its undeleted entries in the same transaction, locked or not
    (site/delete/route.tsx:145). No row per entry: the site's audit row carries the count."""
    now = timezone.now()
    return Entry.objects.filter(org_id=org_id, site_id=site.pk, deleted_at__isnull=True).update(
        deleted_at=now, deleted_by=user_id, updated_at=now
    )


UNLOCK_DETAIL: Final = "Rejected, removed when the site was unlocked with approvals off"
CHILD_DETAIL: Final = "Its Q4 entry was rejected"
APPROVE_DETAIL: Final = "Approved when the site was unlocked with approvals off"


def catch_up_unlocked_site(org: Organization, site: Site, user_id: UUID) -> None:
    """applyMakerCheckerToUnlockedSite (maker-checker/setting.ts:51): with maker-checker off, an
    unlocked site drops its rejected entries (and the Q17s of rejected Q4s) and approves the rest,
    as if it had been live when the switch was turned off."""
    if org.maker_checker_enabled:
        return
    undeleted = Entry.objects.filter(org_id=org.pk, deleted_at__isnull=True)
    rejected = list(
        undeleted.select_for_update()
        .filter(site_id=site.pk, approval_status=ApprovalStatus.REJECTED)
        .order_by("created_at", "pk")
    )
    children = (
        list(
            undeleted.select_for_update()
            .exclude(approval_status=ApprovalStatus.REJECTED)
            .filter(parent_id__in=[e.pk for e in rejected])
            .order_by("created_at", "pk")
        )
        if rejected
        else []
    )
    gone = rejected + children
    if gone:
        now = timezone.now()
        Entry.objects.filter(org_id=org.pk, pk__in=[e.pk for e in gone]).update(
            deleted_at=now, deleted_by=user_id, updated_at=now
        )
        sites = {
            s.pk: s for s in Site.objects.filter(org_id=org.pk, pk__in={e.site_id for e in gone})
        }
        for e in rejected:
            _audit(
                "maker_checker_disabled_delete",
                e,
                sites[e.site_id],
                verb="Deleted",
                before=e.info,
                detail=UNLOCK_DETAIL,
            )
        for e in children:
            _audit(
                "maker_checker_disabled_delete",
                e,
                sites[e.site_id],
                verb="Deleted",
                before=e.info,
                detail=CHILD_DETAIL,
                source="system",
            )
    waiting = list(
        undeleted.select_for_update()
        .filter(site_id=site.pk)
        .exclude(approval_status=ApprovalStatus.APPROVED)
        .order_by("created_at", "pk")
    )
    if not waiting:
        return
    Entry.objects.filter(org_id=org.pk, pk__in=[e.pk for e in waiting]).update(
        approval_status=ApprovalStatus.APPROVED,
        approved_by=None,
        approved_at=None,
        approval_comment=None,
    )
    # Today's bulk approval writes no audit row; every write here does (AGENTS.md, "Audit").
    # The action is not one the revision history lists, as today's history never showed it.
    for e in waiting:
        _audit(
            "maker_checker_unlock_approve",
            e,
            site,
            verb="Approved",
            before={"approval_status": e.approval_status},
            after={"approval_status": ApprovalStatus.APPROVED.value},
            source="system",
            detail=APPROVE_DETAIL,
        )


def _protocol_table(code: Any) -> bool:
    """A C code of at most three characters names the GHG Protocol table."""
    return isinstance(code, str) and code.upper().startswith("C") and len(code) <= 3


def _table_rows(question_code: Any, *, fallback: bool) -> Q:
    """The rows today's table choice reaches now that both families share `ghg_entry`
    (ADR 0019): a C code the GHG Protocol rows, any other code the DEFRA rows, and no code both
    when the route falls back to the other table (single delete) or the DEFRA rows when it
    doesn't (bulk delete)."""
    if truthy(question_code):
        return PROTOCOL_CODES if _protocol_table(question_code) else DEFRA_CODES
    return Q() if fallback else DEFRA_CODES


@register
class DeleteEntry(Operation[DeleteEntryIn, DeletedEntries]):
    """E4: soft delete; a Q4 takes its Q17s with it and a Q17 its Q4. The feature is checked
    after the review lock, on the entry's own code only (bulk delete differs, kept). A C code
    reaches only C rows, another code only Q rows, and no code either."""

    name = "ghg.delete_entry"
    agent_proposable = True
    input = DeleteEntryIn
    output = DeletedEntries

    def authorize(self, ctx: Context, data: DeleteEntryIn) -> None:
        ctx.signed_in()

    def execute(self, ctx: Context, data: DeleteEntryIn) -> DeletedEntries:
        body = rules.exact(data.model_dump())
        if not truthy(body["entry_id"]):
            raise _refusal(400, "missing_fields", "Missing entryId")
        caller = _caller(ctx)
        org = caller.org
        pk = rules.as_uuid(body["entry_id"])
        entry = None
        if org is not None and pk is not None:
            entry = (
                Entry.objects.live()
                .select_for_update(of=("self",))
                .filter(_table_rows(body["question_code"], fallback=True))
                .filter(org_id=org.pk, pk=pk)
                .first()
            )
        if entry is None or org is None:
            raise ENTRY_NOT_FOUND
        if not rules.reaches(caller.user, entry.site_id):
            raise NO_SITE_ACCESS
        linked = not is_protocol_code(entry.question_code)
        if lock := rules.review_lock(org, [entry.pk], linked=linked):
            raise OperationError(409, "review_lock", lock)
        _require_feature(caller, entry.question_code)
        return DeletedEntries(deleted=_delete_with_links(org, [entry], caller.user))


@register
class BulkDeleteEntries(Operation[BulkDeleteIn, DeletedEntries]):
    """E5: every distinct code's feature, plus Scope 3 DEFRA for a Q4 and Scope 2 for a Q17."""

    name = "ghg.bulk_delete_entries"
    input = BulkDeleteIn
    output = DeletedEntries

    def authorize(self, ctx: Context, data: BulkDeleteIn) -> None:
        ctx.signed_in()

    def execute(self, ctx: Context, data: BulkDeleteIn) -> DeletedEntries:
        body = rules.exact(data.model_dump())
        ids_raw = body["entry_ids"]
        missing = _refusal(400, "missing_fields", "Missing entryIds")
        if not isinstance(ids_raw, list) or not ids_raw:
            raise missing
        requested = list(dict.fromkeys(pk for pk in map(rules.as_uuid, ids_raw) if pk is not None))
        if not requested:
            raise missing
        caller = _caller(ctx)
        org = caller.org
        entries: list[Entry] = []
        protocol = _protocol_table(body["question_code"])
        if org is not None:
            entries = list(
                Entry.objects.live()
                .select_for_update(of=("self",))
                .filter(_table_rows(body["question_code"], fallback=False))
                .filter(org_id=org.pk, pk__in=requested)
                .order_by("created_at", "pk")
            )
        if not entries or org is None:
            raise _refusal(404, "not_found", "Entries not found")
        if len(entries) != len(requested):
            raise _refusal(404, "not_found", "Some selected entries could not be deleted")
        if any(not rules.reaches(caller.user, e.site_id) for e in entries):
            raise NO_SITE_ACCESS
        if lock := rules.review_lock(org, [e.pk for e in entries], linked=not protocol):
            raise OperationError(409, "review_lock", lock)
        features: dict[str | None, None] = {}
        for e in entries:
            feature = feature_for_code(e.question_code)
            if feature is None:
                raise FEATURE_OFF
            features[feature] = None
            if e.question_code.upper() == "Q4":
                features["ghg.scope3.defra"] = None
            elif e.question_code.upper() == "Q17":
                features["ghg.scope2"] = None
        if not all(caller.feature_on(f) for f in features):
            raise FEATURE_OFF
        return DeletedEntries(deleted=_delete_with_links(org, entries, caller.user))


# Skip


@register
class SkipEntry(Operation[SkipEntryIn, EntryChange]):
    """E7. No period check; a no-op when any live row exists for the site, question and month
    (for a C code, of any methodology). Today writes no audit row; here the skip row is audited
    under its own action, which the revision history does not list."""

    name = "ghg.skip_entry"
    agent_proposable = True
    input = SkipEntryIn
    output = EntryChange

    def authorize(self, ctx: Context, data: SkipEntryIn) -> None:
        ctx.signed_in()

    def execute(self, ctx: Context, data: SkipEntryIn) -> EntryChange:
        body = rules.exact(data.model_dump())
        site_id, month_raw, year_raw, code_raw = (
            body["site_id"],
            body["month"],
            body["year"],
            body["question_code"],
        )
        if not all(truthy(v) for v in (site_id, month_raw, year_raw, code_raw)):
            raise MISSING
        caller = _caller(ctx)
        code = _code(code_raw)
        _require_feature(caller, code)
        site = _site_for(caller, site_id)
        org = caller.require_org()
        question = _question_for(code)
        # The month is stored as a number (ADR 0016); a value with no month in it can't be.
        month, year = _row_month(month_raw), rules.year_number(year_raw)
        if month is None or year is None or not 0 < year < 32768:
            raise INVALID_PERIOD
        exists = (
            Entry.objects.live()
            .filter(org_id=org.pk, site_id=site.pk, question_code=question.code)
            .filter(month=month, year=year)
            .exists()
        )
        if exists:
            _nothing_written(question.code)
            return EntryChange(changed=False)
        version = None
        if question.code not in UNVERSIONED and _config_or_none(question.code, year, None, False):
            version = FORM_VERSION
        remark = body["remark"]
        entry = Entry(
            org=org,
            site=site,
            question_code=question.code,
            scope=question.scope,
            month=month,
            year=year,
            info={
                "status": "skipped",
                "skipRemark": remark,
                "questionCode": code,
                "formVersion": version,
            },
            emission=None,
            remark=remark if isinstance(remark, str) else None,
            approval_status=rules.approval_status(caller.user, org),
            created_by=caller.user.pk,
            updated_by=caller.user.pk,
        )
        entry.save(force_insert=True)
        _audit("skip", entry, site, verb="Skipped", after=entry.info)
        return EntryChange(changed=True)


def _period(month_raw: Any, year_raw: Any) -> tuple[int, int]:
    """isValidDate, then isFutureDate, as insert and bulk insert check the body's period."""
    month, year = rules.month_number(month_raw), rules.year_number(year_raw)
    if month is None or year is None or not rules.valid_period(month_raw, year_raw):
        raise INVALID_PERIOD
    if rules.future_period(month_raw, year_raw):
        raise FUTURE_PERIOD
    return month, year


def _row_month(value: Any) -> int | None:
    """A month as the entry routes accept it, or a short name as bulk files carry it."""
    month = rules.month_number(value)
    if month is None and isinstance(value, str):
        mapped = MONTH_MAP_TO_NUM.get(jsnum.trim(value).lower())
        month = int(mapped) if mapped else None
    return month


# Bulk create


def _bulk_failed(detail: str, failures: list[tuple[int | None, str]]) -> OperationError:
    return OperationError(
        422,
        "bulk_failed",
        detail,
        errors=[
            {"field": f"entries.{'' if index is None else index}", "message": text}
            for index, text in failures
        ],
    )


def _entries_word(n: int) -> str:
    return f"{n} entr{'y' if n == 1 else 'ies'}"


def _grid_index(value: Any) -> int | None:
    number = jsnum.number(value)
    return int(number) if math.isfinite(number) and number == int(number) else None


def _not_saved_yet(org: Organization, import_id: UUID) -> None:
    with connection.cursor() as cursor:
        # The first try may still be running.
        cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", [f"import:{import_id}"])
    if Entry.objects.filter(org_id=org.pk, import_id=import_id).exists():
        raise _refusal(409, "already_saved", "These entries were already saved")


@register
class BulkCreateEntries(Operation[BulkCreateIn, BulkSaved]):
    """E8: every row validated before any is calculated, the first calculation error stops the
    batch, and the batch is saved whole or not at all. Rows may carry their own month and year
    (`month` or `_month`, `year` or `_year`), which are not date-checked, as today."""

    name = "ghg.bulk_create_entries"
    input = BulkCreateIn
    output = BulkSaved

    def authorize(self, ctx: Context, data: BulkCreateIn) -> None:
        ctx.signed_in()

    def execute(self, ctx: Context, data: BulkCreateIn) -> BulkSaved:
        body = rules.exact(data.model_dump())
        import_id: UUID | None = None
        if "import_id" in data.model_fields_set:
            raw = body["import_id"]
            if not isinstance(raw, str) or not _is_zod_uuid(raw):
                raise _refusal(400, "invalid_import_id", "Invalid importId")
            import_id = UUID(raw)
        site_id, month_raw, year_raw, code_raw = (
            body["site_id"],
            body["month"],
            body["year"],
            body["question_code"],
        )
        rows_raw = body["entries"]
        if not all(truthy(v) for v in (site_id, month_raw, year_raw, code_raw)) or not (
            isinstance(rows_raw, list) and rows_raw
        ):
            raise _refusal(
                400, "missing_fields", "Missing required fields or invalid entries array"
            )
        caller = _caller(ctx)
        code = _code(code_raw)
        feature = feature_for_code(code)
        if (
            not feature
            or not caller.feature_on("ghg.bulk_import")
            or not caller.feature_on(feature)
        ):
            raise FEATURE_OFF
        month, year = _period(month_raw, year_raw)
        indices: list[Any] | None = None
        if "row_indices" in data.model_fields_set:
            given = body["row_indices"]
            if not isinstance(given, list) or len(given) != len(rows_raw):
                raise _refusal(400, "invalid_row_indices", "Invalid rowIndices array")
            indices = given

        def index_of(i: int) -> int | None:
            return _grid_index(indices[i]) if indices is not None else data.start_index + i

        org = caller.require_org()
        # Before anything that may have changed since: a site locked after the first try would
        # otherwise read as "not saved".
        if data.once and import_id is not None:
            _not_saved_yet(org, import_id)
        site = _site_for(caller, site_id)
        question = _question_for(code)
        _config(question.code, year, month, True)
        q17_on = code == "Q4" and caller.feature_on("ghg.scope3.defra")
        q17 = lookup("Q17") if q17_on else None
        if q17 is not None and _config_or_none("Q17", year, month, True) is None:
            q17 = None

        configs: dict[tuple[Any, Any], tuple[dict[str, Any], Resolved] | None] = {}
        failures: list[tuple[int | None, str]] = []
        ready: list[tuple[int, dict[str, Any], int, int, tuple[dict[str, Any], Resolved]]] = []
        for i, given_row in enumerate(rows_raw):
            row: dict[str, Any] = given_row if isinstance(given_row, dict) else {}
            row_month_raw = or_(rules.get(row, "month"), rules.get(row, "_month"), month_raw)
            row_year_raw = or_(rules.get(row, "year"), rules.get(row, "_year"), year_raw)
            row_month, row_year = _row_month(row_month_raw), rules.year_number(row_year_raw)
            if row_month is None or row_year is None or not 0 < row_year < 32768:
                failures.append((index_of(i), INVALID_PERIOD.detail))
                continue
            key = (row_year, row_month)
            if key not in configs:
                configs[key] = _config_or_none(question.code, row_year, row_month, True)
            loaded = configs[key]
            if loaded is None:
                failures.append(
                    (
                        index_of(i),
                        f"Form config not found for {jsnum.js_string(row_year_raw)}-"
                        f"{jsnum.js_string(row_month_raw)}",
                    )
                )
                continue
            errors = validate(loaded[0], row, year=row_year, bulk=True)
            if errors:
                failures.append((index_of(i), next(iter(errors.values()))))
            else:
                ready.append((i, row, row_month, row_year, loaded))
        if failures:
            raise _bulk_failed(f"{_entries_word(len(failures))} failed validation", failures)

        status = rules.approval_status(caller.user, org)
        built: list[tuple[int | None, _Row, _Row | None]] = []
        for i, row, row_month, row_year, (config, resolved) in ready:
            try:
                priced = _price(
                    code,
                    row_year,
                    row,
                    config,
                    resolved,
                    insert=False,
                    cv_override=_site_cv(code, site.pk, row),
                )
            except CalculationError as err:
                raise _bulk_failed(
                    "Emission calculation failed", [(index_of(i), str(err))]
                ) from err
            at = _At(org, site, row_month, row_year, status, caller.user, import_id)
            main = _Row(
                _new_entry(at, question=question, info=priced.info, snapshot=priced.snapshot),
                config.get("title"),
                source="bulk_import",
            )
            child_row = None
            if q17 is not None:
                child = _q17_child(caller, row, row_year, row_month, True)
                if child is not None:
                    q17_payload, info, q17_calc, ref = child
                    child_row = _Row(
                        _new_entry(
                            at,
                            question=q17,
                            info=info,
                            snapshot=_snapshot(q17_calc, ref),
                            remark=q17_payload["remark"],
                        ),
                        Q17_TITLE,
                        source="system",
                        parent=main,
                    )
            built.append((index_of(i), main, child_row))

        scope = current()
        audit_scope = replace(scope, request_id=str(import_id)) if import_id else scope
        with scoped(audit_scope):
            for index, main, child_row in built:
                try:
                    with transaction.atomic():
                        main.save()
                        if child_row is not None:
                            child_row.save()
                except DatabaseError as err:
                    log.exception("ghg_bulk_insert_failed", index=index)
                    raise _bulk_failed(
                        "Entry insert failed", [(index, "Failed to insert entry")]
                    ) from err
            for index, main, child_row in built:
                main.meta = {
                    **_meta(main.entry, site, main.title),
                    "bulkImport": True,
                    "bulkImportIndex": index,
                }
                _audit(
                    "insert",
                    main.entry,
                    site,
                    verb="Added",
                    after={**main.entry.info, "_meta": main.meta},
                    source="bulk_import",
                )
                if child_row is not None:
                    _audit(
                        "insert",
                        child_row.entry,
                        site,
                        verb="Added",
                        after={
                            **child_row.entry.info,
                            "_meta": {
                                **main.meta,
                                "questionCode": "Q17",
                                "questionTitle": Q17_TITLE,
                                "autoGenerated": True,
                            },
                        },
                        source="system",
                    )
        return BulkSaved(
            results=[
                BulkSavedRow(index=index, entry=_out(main.entry, ctx.dry_run))
                for index, main, _ in built
            ],
            total=len(built),
        )


# Supporting documents (files.md; ADR 0003 B6)


class StartUploadIn(Schema):
    site_id: Any = None
    year: Any = None
    month: Any = None
    question_code: Any = None
    file_name: Any = None
    size: Any = None


class StartedUpload(Schema):
    # None in a dry run.
    upload_id: UUID | None
    # The one-time PUT link, valid 300 s, and the headers the browser sends with the file.
    url: str | None
    headers: dict[str, str]


def _file_refused(err: UploadRefused) -> OperationError:
    return OperationError(422, "file_refused", str(err))


@register
class StartUpload(Operation[StartUploadIn, StartedUpload]):
    """A link for the browser to upload one entry's Supporting Document to. Today the file came
    with the entry request and was stored before any check; here it is stored by the browser and
    checked when the entry write claims it (`create_entry`, `update_entry`). For an edit, the
    entry's own site, year and month."""

    name = "ghg.start_upload"
    input = StartUploadIn
    output = StartedUpload

    def authorize(self, ctx: Context, data: StartUploadIn) -> None:
        ctx.signed_in()

    def execute(self, ctx: Context, data: StartUploadIn) -> StartedUpload:
        body = data.model_dump()
        site_id, month_raw, year_raw = body["site_id"], body["month"], body["year"]
        code_raw, file_name, size = body["question_code"], body["file_name"], body["size"]
        if not all(truthy(v) for v in (site_id, month_raw, year_raw, code_raw, file_name)):
            raise MISSING
        if not isinstance(file_name, str) or not isinstance(size, int) or isinstance(size, bool):
            raise MISSING
        caller = _caller(ctx)
        code = _code(code_raw)
        _require_feature(caller, code)
        month, year = _period(month_raw, year_raw)
        site = _site_for(caller, site_id)
        org = caller.require_org()
        question = _question_for(code)
        config, _ = _config(question.code, year, month, False)
        try:
            started = uploads.start(
                org_id=org.pk,
                user_id=caller.user.pk,
                folder=attachments.folder(org, site, year, month),
                file_name=file_name,
                size=size,
                limits=attachments.limits(config),
            )
        except UploadRefused as err:
            raise _file_refused(err) from err
        upload = started.upload
        record(
            action="insert",
            module="files",
            object_type="uploads",
            object_id=upload.pk,
            summary=f"Started upload {file_name}",
            after={"key": upload.key, "fileName": file_name, "size": size},
            site_id=site.pk,
            ques_code=question.code,
        )
        return StartedUpload(
            upload_id=None if ctx.dry_run else upload.pk,
            url=None if ctx.dry_run else started.link.url,
            headers=started.link.headers,
        )


def _is_zod_uuid(text: str) -> bool:
    return _UUID_TEXT.fullmatch(text) is not None


__all__ = [
    "BulkCreateEntries",
    "BulkDeleteEntries",
    "CreateEntry",
    "DeleteEntry",
    "SkipEntry",
    "StartUpload",
    "UpdateEntry",
]
