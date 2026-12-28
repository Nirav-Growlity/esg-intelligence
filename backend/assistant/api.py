"""The person's own conversations, and the stream that writes an answer. Session sign-in only."""

from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import Any, Final, Literal
from uuid import UUID

from django.http import HttpRequest, HttpResponse, StreamingHttpResponse
from django.utils import timezone
from ninja import Router
from ninja.errors import HttpError

from accounts.http_auth import SessionAuth
from assistant import sheets
from assistant.access import person, sheet_person
from assistant.answering import claim, stream
from assistant.models import Conversation, Message, MessageStatus
from assistant.models import SheetAnswer as Remembered
from assistant.operations import MOST_REMEMBERED, SheetAnswer
from assistant.parts import Part, Private
from core.locale import request_locale
from core.problems import Problem
from core.schema import Schema
from sites.access import reachable_sites

router = Router(tags=["assistant"], by_alias=True, auth=SessionAuth())

ERRORS: Final[dict[int, Any]] = {401: Problem, 403: Problem, 404: Problem, 409: Problem}
LIST_LIMIT: Final = 100
# Longer than any answer runs: its process ended without storing it.
LOST_AFTER: Final = {
    # The panel asks for the stream as soon as it has the answer's name.
    MessageStatus.WAITING: timedelta(seconds=30),
    MessageStatus.RUNNING: timedelta(minutes=5),
}
PRIVATE: Final = "private, no-store"


class ConversationRow(Schema):
    id: UUID
    title: str
    updated_at: datetime


class ConversationsOut(Schema):
    items: list[ConversationRow]


class Step(Schema):
    tool: str
    ok: bool


class MessageRow(Private):
    id: UUID
    role: Literal["user", "assistant"]
    parts: list[Part]
    status: Literal["waiting", "running", "done", "stopped", "failed"]
    error: str
    steps: list[Step]
    # Figures in the text that no source of the answer holds.
    unverified: list[str]
    created_at: datetime


class ConversationOut(Schema):
    id: UUID
    title: str
    messages: list[MessageRow]


@router.get(
    "/conversations",
    response={200: ConversationsOut, **ERRORS},
    operation_id="assistant_conversations",
)
def conversations(request: HttpRequest, response: HttpResponse) -> ConversationsOut:
    person(request.auth)  # type: ignore[attr-defined]
    response["Cache-Control"] = PRIVATE
    return ConversationsOut(
        items=[
            ConversationRow(id=c.pk, title=c.title, updated_at=c.updated_at)
            for c in Conversation.objects.order_by("-updated_at")[:LIST_LIMIT]
        ]
    )


@router.get(
    "/conversations/{conversation_id}",
    response={200: ConversationOut, **ERRORS},
    operation_id="assistant_conversation",
)
def conversation(
    request: HttpRequest, response: HttpResponse, conversation_id: UUID
) -> ConversationOut:
    person(request.auth)  # type: ignore[attr-defined]
    response["Cache-Control"] = PRIVATE
    found = Conversation.objects.filter(pk=conversation_id).first()
    if found is None:
        raise HttpError(404, "Conversation not found.")
    return ConversationOut(
        id=found.pk,
        title=found.title,
        messages=[_row(m) for m in Message.objects.filter(conversation=found).order_by("pk")],
    )


def _row(message: Message) -> MessageRow:
    limit = LOST_AFTER.get(MessageStatus(message.status))
    lost = limit is not None and message.created_at < timezone.now() - limit
    return MessageRow.model_validate(
        {
            "id": message.pk,
            "role": message.role,
            "parts": message.parts,
            "status": MessageStatus.STOPPED if lost else message.status,
            "error": message.error,
            "steps": message.steps,
            "unverified": message.unverified,
            "created_at": message.created_at,
        }
    )


def _later(body: Iterator[bytes]) -> StreamingHttpResponse:
    """JSON that is made once the request is over, so nothing is held while Claude works."""
    return StreamingHttpResponse(
        body, content_type="application/json", headers={"Cache-Control": PRIVATE}
    )


SHEET_ERRORS: Final[dict[int, Any]] = {**ERRORS, 422: Problem, 429: Problem}


@router.post(
    "/sheets/question",
    response={200: sheets.SheetReads, **SHEET_ERRORS},
    operation_id="assistant_sheet_question",
)
def sheet_question(request: HttpRequest, data: sheets.SheetSample) -> StreamingHttpResponse:
    return _later(sheets.question(request.auth, data))  # type: ignore[attr-defined]


@router.post(
    "/sheets/columns",
    response={200: sheets.SheetColumns, **SHEET_ERRORS},
    operation_id="assistant_sheet_columns",
)
def sheet_columns(request: HttpRequest, data: sheets.SheetColumnsIn) -> StreamingHttpResponse:
    return _later(sheets.columns(request.auth, data))  # type: ignore[attr-defined]


@router.post(
    "/sheets/words",
    response={200: sheets.SheetWords, **SHEET_ERRORS},
    operation_id="assistant_sheet_words",
)
def sheet_words(request: HttpRequest, data: sheets.SheetWordsIn) -> StreamingHttpResponse:
    return _later(sheets.words(request.auth, data))  # type: ignore[attr-defined]


class SheetAnswers(Schema):
    items: list[SheetAnswer]


@router.get(
    "/sheets/answers",
    response={200: SheetAnswers, **ERRORS},
    operation_id="assistant_sheet_answers",
)
def sheet_answers(request: HttpRequest, response: HttpResponse) -> SheetAnswers:
    """What the organization's words were entered as before. An operation saves them."""
    sheet_person(request.auth)  # type: ignore[attr-defined]
    response["Cache-Control"] = PRIVATE
    sites = {str(pk) for pk in reachable_sites(request.auth.user).values_list("pk", flat=True)}  # type: ignore[attr-defined]
    return SheetAnswers(
        items=[
            SheetAnswer(question=a.question, field=a.field, text=a.text, value=a.value)
            for a in Remembered.objects.order_by("-updated_at", "-pk")[:MOST_REMEMBERED]
            # A site the person can't work on, or one that is gone.
            if a.question or a.value in sites
        ]
    )


# Events, not JSON, so the generated client can't call it: frontend/src/lib/assistant.
@router.post("/answers/{answer_id}/stream", response={200: None, **ERRORS}, include_in_schema=False)
def answer(request: HttpRequest, answer_id: UUID) -> StreamingHttpResponse:
    run = claim(request.auth, answer_id, request_locale(request))  # type: ignore[attr-defined]
    return StreamingHttpResponse(
        stream(run),
        content_type="text/event-stream",
        headers={
            # A proxy that buffers or compresses would hold the words back.
            "Cache-Control": f"{PRIVATE}, no-transform",
            "X-Accel-Buffering": "no",
        },
    )
