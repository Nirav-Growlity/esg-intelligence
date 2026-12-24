"""The person's own conversations, and the stream that writes an answer. Session sign-in only."""

from datetime import datetime, timedelta
from typing import Any, Final, Literal
from uuid import UUID

from django.http import HttpRequest, HttpResponse, StreamingHttpResponse
from django.utils import timezone
from ninja import Router
from ninja.errors import HttpError

from accounts.http_auth import SessionAuth
from assistant.access import person
from assistant.answering import claim, stream
from assistant.models import Conversation, Message, MessageStatus
from assistant.parts import Part, Private
from core.locale import request_locale
from core.problems import Problem
from core.schema import Schema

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
