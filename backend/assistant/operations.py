"""What a person does with the assistant: ask, and delete a conversation. Writing the answer is
not an operation: it saves nothing but its own message (assistant.answering)."""

from datetime import datetime, timedelta
from typing import Any, Final
from uuid import UUID

from django.core.cache import cache
from django.db import connection
from django.utils import timezone
from pydantic import Field

from accounts.models import User
from assistant.access import person
from assistant.answering import DAILY_TOKENS
from assistant.models import (
    UNFINISHED,
    Conversation,
    DailyUse,
    Message,
    MessageStatus,
    Role,
)
from assistant.tools import YEAR_MONTH
from audit.writer import record
from core.schema import Schema
from core.text import storable
from operations.core import Context, Operation, OperationError
from operations.registry import register
from orgs.models import Organization
from sites.access import reachable_sites

MAX_TEXT: Final = 4_000
QUESTIONS_PER_WINDOW: Final = 30
WINDOW: Final = timedelta(minutes=5)
TITLE: Final = 55

NOT_FOUND = OperationError(404, "not_found", "Conversation not found.")
NOT_THE_LAST = OperationError(409, "not_the_last", "Only the last question can be changed.")
TOO_MANY = OperationError(429, "too_many", "Too many questions. Try again in a few minutes.")
DAILY_LIMIT = OperationError(
    429, "daily_limit", "Your organization has reached today's limit for the assistant."
)


def _now() -> datetime:
    return timezone.now()


class AskContext(Schema):
    """What the person has open."""

    page: str = Field(default="", max_length=40, pattern=r"^[a-z0-9-]*$")
    site_id: UUID | None = None
    # The first and last month on show.
    start: str | None = Field(default=None, pattern=YEAR_MONTH)
    end: str | None = Field(default=None, pattern=YEAR_MONTH)


class AskIn(Schema):
    text: str = Field(max_length=MAX_TEXT, pattern=r"\S")
    conversation_id: UUID | None = None
    context: AskContext = AskContext()
    # The conversation's last question, which this one takes the place of.
    replaces: UUID | None = None


class AskOut(Schema):
    # All None in a dry run.
    conversation_id: UUID | None
    question_id: UUID | None
    # Opening its stream starts the answer (assistant.api).
    answer_id: UUID | None


@register
class Ask(Operation[AskIn, AskOut]):
    name = "assistant.ask"
    input = AskIn
    output = AskOut

    def authorize(self, ctx: Context, data: AskIn) -> None:
        person(ctx.signed_in())

    def execute(self, ctx: Context, data: AskIn) -> AskOut:
        user = ctx.signed_in().user
        org = person(ctx.signed_in())
        one_at_a_time(user)
        if not ctx.dry_run:
            within_limits(user, org, "asked", QUESTIONS_PER_WINDOW, TOO_MANY)
        now = _now()
        text = storable(data.text).strip()
        conversation = _conversation(data, user, org, text)
        if data.replaces:
            _take_back(conversation, data.replaces)
        Message.objects.filter(user=user, status__in=UNFINISHED).update(
            status=MessageStatus.STOPPED, finished_at=now
        )
        whose: dict[str, Any] = {"org": org, "user": user, "conversation": conversation}
        question = Message.objects.create(
            **whose,
            role=Role.USER,
            parts=[{"type": "text", "text": text}],
            context=_opened(data.context, user),
        )
        answer = Message.objects.create(**whose, role=Role.ASSISTANT, status=MessageStatus.WAITING)
        Conversation.objects.filter(pk=conversation.pk).update(updated_at=now)
        record(
            action="insert",
            module="assistant",
            object_type="questions",
            object_id=question.pk,
            summary="Asked the assistant",
            after={"conversation": conversation.pk, "characters": len(text)},
        )
        if ctx.dry_run:
            return AskOut(conversation_id=None, question_id=None, answer_id=None)
        return AskOut(conversation_id=conversation.pk, question_id=question.pk, answer_id=answer.pk)


def one_at_a_time(user: User) -> None:
    """Two requests sent at once would both count the same earlier ones."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", [f"assistant:{user.pk}"])


def within_limits(
    user: User, org: Organization, what: str, most: int, refusal: OperationError
) -> None:
    today = DailyUse.objects.filter(org=org, day=timezone.localdate()).first()
    if today is not None and today.tokens >= DAILY_TOKENS:
        raise DAILY_LIMIT
    # In the cache, not counted from the messages, so deleting a conversation gives none back.
    key, now = f"assistant:{what}:{user.pk}", _now()
    recent = [at for at in cache.get(key) or [] if at > now - WINDOW]
    if len(recent) >= most:
        raise refusal
    cache.set(key, [*recent, now], timeout=WINDOW.total_seconds())


def _conversation(data: AskIn, user: User, org: Organization, text: str) -> Conversation:
    if data.conversation_id is None:
        if data.replaces:
            raise NOT_THE_LAST
        return Conversation.objects.create(org=org, user=user, title=_title(text))
    found = Conversation.objects.filter(pk=data.conversation_id).first()
    if found is None:
        raise NOT_FOUND
    return found


def _title(text: str) -> str:
    line = " ".join(text.split())
    return line if len(line) <= TITLE else f"{line[:TITLE].rstrip()}..."


def _take_back(conversation: Conversation, question_id: UUID) -> None:
    messages = Message.objects.filter(conversation=conversation)
    last = messages.filter(role=Role.USER).order_by("-pk").first()
    if last is None or last.pk != question_id:
        raise NOT_THE_LAST
    messages.filter(pk__gte=question_id).delete()


def _opened(context: AskContext, user: User) -> dict[str, Any]:
    site = (
        reachable_sites(user).filter(pk=context.site_id).first()
        if context.site_id is not None
        else None
    )
    return {
        "date": timezone.localdate().isoformat(),
        "page": context.page,
        "site": site.name if site else "",
        "start": context.start or "",
        "end": context.end or "",
    }


class DeleteConversationIn(Schema):
    id: UUID


class DeleteConversationOut(Schema):
    id: UUID


@register
class DeleteConversation(Operation[DeleteConversationIn, DeleteConversationOut]):
    """For good: conversations are kept until their owner deletes them, then nowhere."""

    name = "assistant.delete_conversation"
    input = DeleteConversationIn
    output = DeleteConversationOut

    def authorize(self, ctx: Context, data: DeleteConversationIn) -> None:
        person(ctx.signed_in())

    def execute(self, ctx: Context, data: DeleteConversationIn) -> DeleteConversationOut:
        conversation = Conversation.objects.filter(pk=data.id).first()
        if conversation is None:
            raise NOT_FOUND
        messages = Message.objects.filter(conversation=conversation).count()
        conversation.delete()
        record(
            action="delete",
            module="assistant",
            object_type="conversations",
            object_id=data.id,
            summary="Deleted an assistant conversation",
            before={"messages": messages},
        )
        return DeleteConversationOut(id=data.id)
