"""Reading one document on the worker (ADR 0037), as fixed steps:

1. the model reads the file into lines, choosing a site and question from the person's own;
2. it fills each line's form (`filling`), which the form's own rules check;
3. one transaction stores the lines and submits the proposals.

The model has no tools and saves nothing. The person's access and the switch are checked again
before the file is sent, every few seconds while the lines are filled and before anything is
stored, and no transaction is open during a request. A run that dies leaves nothing behind but
the document's status, so running it again is safe.
"""

import base64
import hashlib
from collections.abc import Iterator, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
from threading import Event
from typing import Any, Final
from uuid import UUID

import structlog
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from accounts.principal import Principal, live_check, staff_context
from agents.auth import PROPOSE, agents_enabled
from agents.builtin import DOCUMENTS_CLIENT
from agents.operations import ProposeIn, submit
from audit.writer import record
from documents import model as model_module
from documents.filling import Filled, fill
from documents.model import Answer, DocumentModel, TooLong, Unreadable
from documents.models import Document, DocumentError, DocumentLine, DocumentStatus, LineProblem
from documents.prompts import FORMS, READ, read_schema
from factors.models import Method
from files.storage import store
from ghg import entry_rules as rules
from ghg.config import ConfigNotFound, entry_config
from ghg.legacy_config import MissingFormData
from ghg.questions import feature_for_code
from operations.core import Actor, Context, OperationError
from orgs.models import Organization
from sites.access import reachable_sites
from tenancy.scope import Scope, scoped

log = structlog.get_logger(__name__)

# More lines than this on one bill are read, but wait for the person unfilled.
MAX_FILLED: Final = 40
SIDE_BY_SIDE: Final = 4
CHECK_SECONDS: Final = 2.0
UNFINISHED: Final = (DocumentStatus.QUEUED, DocumentStatus.READING)


class Stopped(Exception):
    """The switch went off, or the person may no longer act."""


@dataclass(frozen=True)
class _Place:
    id: UUID
    text: str


@dataclass
class _Line:
    read: dict[str, Any]
    site_id: UUID | None
    period: tuple[int, int] | None
    form_year: int
    code: str
    filled: Filled

    @property
    def problem(self) -> str:
        """The first thing the person has to settle."""
        if not self.code:
            return LineProblem.QUESTION
        if self.filled.problem == LineProblem.FLIGHT:
            return LineProblem.FLIGHT
        if self.site_id is None:
            return LineProblem.SITE
        if self.period is None:
            return LineProblem.PERIOD
        return self.filled.problem


@contextmanager
def _system(org_id: UUID) -> Iterator[None]:
    with (
        transaction.atomic(),
        scoped(Scope(kind="org", org_id=org_id, actor_kind="system")),
    ):
        yield


def _principal(org_id: UUID, user_id: UUID) -> Principal:
    """The person the reader acts for, with the checks a session gets on every request."""
    with transaction.atomic(), scoped(Scope(kind="auth", user_id=user_id)):
        user = User.objects.filter(pk=user_id).first()
        if (
            user is None
            or user.org_id != org_id
            or live_check(user) is not None
            or staff_context(user) is not None
            or not agents_enabled(org_id, DOCUMENTS_CLIENT)
        ):
            raise Stopped
    return Principal(
        user=user,
        staff=None,
        agent_client_id=DOCUMENTS_CLIENT,
        agent_scopes=frozenset({PROPOSE}),
    )


def run(document_id: UUID, org_id: UUID, user_id: UUID) -> None:
    with _system(org_id):
        document = Document.objects.select_for_update().filter(pk=document_id).first()
        # A reading one had its worker die: jobs of one lane never run at the same time.
        if document is None or document.status not in UNFINISHED:
            return
        before = document.status
        document.status = DocumentStatus.READING
        document.started_at = timezone.now()
        document.save(update_fields=["status", "started_at"])
        _record(document, {"status": before}, {"status": document.status})
    try:
        _read(document, org_id, user_id)
    except Stopped:
        fail(document_id, org_id, DocumentError.STOPPED)
    except TooLong:
        fail(document_id, org_id, DocumentError.TOO_LONG)
    except Unreadable:
        log.warning("document_unreadable", document_id=str(document_id), exc_info=True)
        fail(document_id, org_id, DocumentError.UNREADABLE)
    except Exception:
        log.exception("document_failed", document_id=str(document_id))
        fail(document_id, org_id, DocumentError.FAILED)


def fail(document_id: UUID, org_id: UUID, error: DocumentError) -> None:
    with _system(org_id):
        document = Document.objects.select_for_update().filter(pk=document_id).first()
        if document is None or document.status not in UNFINISHED:
            return
        document.error = error
        _finish(document, DocumentStatus.FAILED)


def _finish(document: Document, status: DocumentStatus, lines: Sequence[DocumentLine] = ()) -> None:
    before = document.status
    document.status = status
    document.finished_at = timezone.now()
    document.save()
    stored = [
        {
            "id": line.pk,
            "questionCode": line.question_code,
            "problem": line.problem,
            "actionId": line.action_id,
        }
        for line in lines
    ]
    _record(
        document,
        {"status": before},
        {"status": status, "error": document.error, "lines": stored},
    )


def _record(document: Document, before: dict[str, Any], after: dict[str, Any]) -> None:
    record(
        action="update",
        module="documents",
        object_type="document",
        object_id=document.pk,
        summary=document.file_name,
        before=before,
        after=after,
        site_id=document.site_id,
        source="agent",
    )


def _read(document: Document, org_id: UUID, user_id: UUID) -> None:
    ask = model_module.model()
    _principal(org_id, user_id)
    with _system(org_id):
        org = Organization.objects.get(pk=org_id)
        user = User.objects.get(pk=user_id)
        places = [
            _Place(s.pk, ", ".join(part for part in (s.name, s.address, s.city) if part))
            for s in reachable_sites(user).order_by("name", "pk")
        ]
        codes = codes_offered(org)
    body = store().get(document.key)
    if body is None:
        raise Unreadable
    document.sha256 = hashlib.sha256(body).hexdigest()
    found = ask.ask(
        system=READ,
        content=[
            _file(document.content_type, body),
            # The person's other sites are nobody's business once they chose one.
            _choices([] if document.site_id else places, codes),
        ],
        schema=read_schema(codes),
        effort="medium",
    )
    lines = [_line(raw, document.site_id, places, codes) for raw in found.data["lines"]]
    _fill_all(ask, lines, org_id, user_id)

    document.supplier = found.data["supplier"].strip()[:200]
    document.invoice_number = found.data["invoice_number"].strip()[:100]
    document.input_tokens = found.input_tokens + sum(x.filled.input_tokens for x in lines)
    document.output_tokens = found.output_tokens + sum(x.filled.output_tokens for x in lines)
    principal = _principal(org_id, user_id)
    with _system(org_id):
        # A worker taken for dead may still be reading: whoever finishes first counts.
        current = Document.objects.select_for_update().filter(pk=document.pk).first()
        if current is None or current.status not in UNFINISHED:
            return
        document.repeat_of = _repeated(document)
        stored = [_store(document, n, line, principal) for n, line in enumerate(lines)]
        _finish(document, DocumentStatus.READY, stored)


def codes_offered(org: Organization) -> list[str]:
    """The questions the org has on. With both Scope 3 methods on, the DEFRA ones: one bill must
    not be entered under each."""
    on = [code for code in FORMS if rules.feature_on(org, feature_for_code(code))]
    if any(code.startswith("Q") and int(code[1:]) >= 6 for code in on):
        return [code for code in on if code.startswith("Q")]
    return on


def _file(content_type: str, body: bytes) -> dict[str, Any]:
    return {
        "type": "document" if content_type == "application/pdf" else "image",
        "source": {
            "type": "base64",
            "media_type": content_type,
            "data": base64.b64encode(body).decode(),
        },
    }


def _choices(places: list[_Place], codes: list[str]) -> dict[str, Any]:
    sites = "\n".join(f"{n}. {place.text}" for n, place in enumerate(places, 1)) or "none"
    questions = "\n".join(f"{code}: {FORMS[code]}" for code in codes)
    return {"type": "text", "text": f"Sites:\n{sites}\n\nQuestions:\n{questions}"}


def _day(text: str) -> date | None:
    try:
        return date.fromisoformat(text.strip())
    except ValueError:
        return None


def form_year(read: Mapping[str, Any]) -> int:
    """The year whose form a line is filled in: its period's, or this year's without one."""
    last = _day(read["period_end"]) or _day(read["period_start"]) or timezone.localdate()
    return last.year


def _line(
    raw: dict[str, Any], chosen: UUID | None, places: list[_Place], codes: list[str]
) -> _Line:
    start, end = _day(raw["period_start"]), _day(raw["period_end"])
    period = None
    if start and end and (start.year, start.month) == (end.year, end.month):
        period = (end.year, end.month)
    site = raw["site"].strip()
    site_id = chosen
    if site_id is None and site.isdecimal() and 1 <= int(site) <= len(places):
        site_id = places[int(site) - 1].id
    # The API may return an allowed value in another case.
    code = raw["question"].upper()
    code = code if code in codes else ""
    # Until its form is filled, a line with a question waits for its values.
    return _Line(raw, site_id, period, form_year(raw), code, Filled(problem=LineProblem.VALUES))


def _fill_all(ask: DocumentModel, lines: list[_Line], org_id: UUID, user_id: UUID) -> None:
    """Lines are filled side by side; every form is loaded first, so no thread needs the
    database except to check the person's access."""
    work: list[tuple[_Line, Mapping[str, Any]]] = []
    with _system(org_id):
        for line in lines[:MAX_FILLED]:
            month = line.period[1] if line.period else None
            config = load_config(line.code, line.form_year, month) if line.code else None
            if config is not None:
                work.append((line, config))
    if not work:
        return
    until = _Until(ask, Event())
    for start in range(0, len(work), SIDE_BY_SIDE):
        _principal(org_id, user_id)
        batch = work[start : start + SIDE_BY_SIDE]
        with ThreadPoolExecutor(max_workers=SIDE_BY_SIDE) as pool:
            jobs = [pool.submit(_filled, until, line, config) for line, config in batch]
            try:
                while wait(jobs, timeout=CHECK_SECONDS).not_done:
                    _principal(org_id, user_id)
            except BaseException:
                until.over.set()
                raise
            for (line, _), job in zip(batch, jobs, strict=True):
                line.filled = job.result()


@dataclass(frozen=True)
class _Until:
    """The model until the run is stopped. A request already sent still finishes."""

    model: DocumentModel
    over: Event

    def ask(self, **request: Any) -> Answer:
        if self.over.is_set():
            raise Stopped
        return self.model.ask(**request)


def _filled(ask: DocumentModel, line: _Line, config: Mapping[str, Any]) -> Filled:
    """A line the model fails on waits for the person; the bill's other lines are kept."""
    # Slow to load, so not at startup.
    from anthropic import AnthropicError

    try:
        return fill(ask, config, line.read, year=line.form_year)
    except (TooLong, Unreadable, AnthropicError) as err:
        log.warning("document_line_unfilled", code=line.code, reason=type(err).__name__)
        return Filled(problem=LineProblem.VALUES)


def load_config(code: str, year: int, month: int | None) -> Mapping[str, Any] | None:
    method = Method.GHGP if code.startswith("C") else Method.DEFRA
    try:
        config, _ = entry_config(code, year, month, False, method=method)
    except ConfigNotFound, MissingFormData:
        return None
    return config


def _repeated(document: Document) -> UUID | None:
    others = (
        Document.objects.filter(org_id=document.org_id, status=DocumentStatus.READY)
        .exclude(pk=document.pk)
        .order_by("created_at", "pk")
    )
    same = others.filter(sha256=document.sha256).first()
    if same is None and document.supplier and document.invoice_number:
        same = others.filter(
            supplier__iexact=document.supplier, invoice_number__iexact=document.invoice_number
        ).first()
    return same.pk if same else None


def _store(document: Document, position: int, line: _Line, principal: Principal) -> DocumentLine:
    year, month = line.period or (None, None)
    row = DocumentLine(
        org_id=document.org_id,
        document=document,
        position=position,
        read=line.read,
        site_id=line.site_id,
        year=year,
        month=month,
        question_code=line.code,
        payload=line.filled.payload,
        problem=line.problem,
        errors=line.filled.errors,
    )
    if not row.problem:
        try:
            row.action_id = _propose(document, row, principal)
        except (OperationError, PermissionDenied) as err:
            row.problem = LineProblem.VALUES
            row.errors = {"": str(err)}
    row.save()
    return row


def _propose(document: Document, row: DocumentLine, principal: Principal) -> UUID | None:
    ctx = Context(
        actor=Actor(kind="agent", user_id=principal.user.pk), dry_run=False, principal=principal
    )
    scope = Scope(
        kind="org",
        org_id=document.org_id,
        user_id=principal.user.pk,
        actor_kind="agent",
        agent_client_id=DOCUMENTS_CLIENT,
    )
    with scoped(scope):
        out = submit(ctx, proposal(document, row, str(row.position)), attachment_key=document.key)
    return out.id


def proposal(document: Document, row: DocumentLine, key: str) -> ProposeIn:
    return ProposeIn(
        operation="ghg.create_entry",
        input={
            "siteId": str(row.site_id),
            "year": row.year,
            "month": row.month,
            "questionCode": row.question_code,
            "formPayload": row.payload,
        },
        idempotency_key=f"{document.pk}:{key}",
        batch_id=document.pk,
    )
