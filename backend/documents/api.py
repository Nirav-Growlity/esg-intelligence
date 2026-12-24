"""The documents a person sent, and one with its lines beside the file. Session sign-in only."""

from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final
from uuid import UUID

from django.http import HttpRequest, HttpResponseRedirect
from ninja import Router
from ninja.errors import HttpError

from accounts.http_auth import SessionAuth
from accounts.models import ClientRole, User
from accounts.principal import Principal
from agents.models import PendingAction
from core.problems import Problem
from core.schema import Schema
from documents.lines import state_of
from documents.models import Document, DocumentLine
from documents.reading import form_year, load_config
from files.storage import store
from ghg.brief import answered
from sites.models import Site

router = Router(tags=["documents"], by_alias=True, auth=SessionAuth())

ERRORS: dict[int, Any] = {401: Problem, 403: Problem, 404: Problem}
LIST_LIMIT: Final = 200
LINK_SECONDS: Final = 300


class DocumentRow(Schema):
    id: UUID
    file_name: str
    status: str
    error: str
    supplier: str
    invoice_number: str
    sent_by: str
    # Only the person who sent it settles and confirms its lines.
    mine: bool
    # Another document of the org looks like the same bill.
    repeated: bool
    created_at: datetime
    # Lines by state (documents.lines).
    open: int
    ready: int
    confirmed: int
    dismissed: int


class DocumentsOut(Schema):
    items: list[DocumentRow]


class DocumentReadValues(Schema):
    description: str
    period_start: str
    period_end: str
    quantity: str
    unit: str
    amount: str
    currency: str


class DocumentValue(Schema):
    id: str
    label: str
    value: str


class DocumentLineRow(Schema):
    id: UUID
    state: str
    problem: str
    errors: dict[str, str]
    read: DocumentReadValues
    site_id: UUID | None
    site_name: str | None
    year: int | None
    month: int | None
    question_code: str
    form_payload: dict[str, Any]
    # The same answers in the form's own words.
    values: list[DocumentValue]
    action_id: UUID | None
    # The entry's dry run, and why confirming it was refused.
    preview: dict[str, Any] | None
    action_error: dict[str, Any] | None


class DocumentOut(DocumentRow):
    content_type: str
    file_url: str
    # Only when this person may see that document.
    repeat_name: str | None
    lines: list[DocumentLineRow]


def _visible(request: HttpRequest) -> tuple[User, Any]:
    principal: Principal = request.auth  # type: ignore[attr-defined]
    user = principal.user
    if user.org_id is None:
        raise HttpError(404, "Organization not found.")
    documents = Document.objects.filter(org_id=user.org_id)
    if user.role != ClientRole.ORG_ADMIN:
        documents = documents.filter(user=user)
    return user, documents


def _actions(lines: list[DocumentLine]) -> dict[UUID, PendingAction]:
    ids = [line.action_id for line in lines if line.action_id]
    return {a.pk: a for a in PendingAction.objects.filter(pk__in=ids)}


def _row(document: Document, user: User, name: str, states: Counter[str]) -> dict[str, Any]:
    return {
        "id": document.pk,
        "file_name": document.file_name,
        "status": document.status,
        "error": document.error,
        "supplier": document.supplier,
        "invoice_number": document.invoice_number,
        "sent_by": name,
        "mine": document.user_id == user.pk,
        "repeated": document.repeat_of is not None,
        "created_at": document.created_at,
        "open": states["open"],
        "ready": states["ready"],
        "confirmed": states["confirmed"],
        "dismissed": states["dismissed"],
    }


@dataclass(frozen=True)
class _Entry:
    """The entry a line makes: its proposal's input, which the person may have edited, or what
    the reader stored."""

    site_id: UUID | None
    year: int | None
    month: int | None
    code: str
    payload: dict[str, Any]


def _entry(line: DocumentLine, action: PendingAction | None) -> _Entry:
    if action is None:
        return _Entry(line.site_id, line.year, line.month, line.question_code, line.payload)
    sent = action.input
    return _Entry(
        action.site_id,
        action.year,
        action.month,
        action.question_code,
        sent.get("formPayload") or {},
    )


def _values(
    entry: _Entry, line: DocumentLine, forms: dict[tuple[str, int], Any]
) -> list[DocumentValue]:
    year = entry.year or form_year(line.read)
    if not entry.code or not entry.payload:
        return []
    key = (entry.code, year)
    if key not in forms:
        forms[key] = load_config(entry.code, year, entry.month)
    if not forms[key]:
        return []
    return [DocumentValue(**v) for v in answered(forms[key], entry.payload, year=year)]


@router.get("/list", response={200: DocumentsOut, **ERRORS}, operation_id="documents_list")
def document_list(request: HttpRequest) -> DocumentsOut:
    user, visible = _visible(request)
    documents = list(visible.select_related("user").order_by("-created_at", "-pk")[:LIST_LIMIT])
    lines = list(DocumentLine.objects.filter(document__in=documents))
    actions = _actions(lines)
    states: dict[UUID, Counter[str]] = {d.pk: Counter() for d in documents}
    for line in lines:
        action = actions.get(line.action_id) if line.action_id else None
        states[line.document_id][state_of(line, action)] += 1
    return DocumentsOut(
        items=[DocumentRow(**_row(d, user, d.user.name, states[d.pk])) for d in documents]
    )


@router.get(
    "/document/{document_id}",
    response={200: DocumentOut, **ERRORS},
    operation_id="documents_document",
)
def document(request: HttpRequest, document_id: UUID) -> DocumentOut:
    user, visible = _visible(request)
    found = visible.select_related("user").filter(pk=document_id).first()
    if found is None:
        raise HttpError(404, "Document not found.")
    lines = list(DocumentLine.objects.filter(document=found).order_by("position"))
    actions = _actions(lines)
    entries = [
        _entry(line, actions.get(line.action_id) if line.action_id else None) for line in lines
    ]
    sites = dict(
        Site.objects.filter(pk__in={e.site_id for e in entries if e.site_id}).values_list(
            "pk", "name"
        )
    )
    rows = []
    forms: dict[tuple[str, int], Any] = {}
    for line, entry in zip(lines, entries, strict=True):
        action = actions.get(line.action_id) if line.action_id else None
        rows.append(
            DocumentLineRow(
                id=line.pk,
                state=state_of(line, action),
                problem=line.problem,
                errors=line.errors,
                read=DocumentReadValues.model_validate(line.read),
                site_id=entry.site_id,
                site_name=sites.get(entry.site_id) if entry.site_id else None,
                year=entry.year,
                month=entry.month,
                question_code=entry.code,
                form_payload=entry.payload,
                values=_values(entry, line, forms),
                action_id=line.action_id,
                preview=action.preview if action else None,
                action_error=action.error if action else None,
            )
        )
    repeated = visible.filter(pk=found.repeat_of).first() if found.repeat_of else None
    return DocumentOut(
        **_row(found, user, found.user.name, Counter(row.state for row in rows)),
        content_type=found.content_type,
        file_url=store().signed_get(found.key, found.file_name, LINK_SECONDS, inline=True),
        repeat_name=repeated.file_name if repeated else None,
        lines=rows,
    )


@router.get(
    "/document/{document_id}/file",
    response={302: None, **ERRORS},
    operation_id="documents_file",
)
def document_file(request: HttpRequest, document_id: UUID) -> HttpResponseRedirect:
    """The file under a link signed now: the one the review page came with lasts 300 seconds."""
    _, visible = _visible(request)
    found = visible.filter(pk=document_id).first()
    if found is None:
        raise HttpError(404, "Document not found.")
    return HttpResponseRedirect(
        store().signed_get(found.key, found.file_name, LINK_SECONDS, inline=True)
    )
