"""What a person does with the assistant: ask, delete a conversation, and have the answers about a
spreadsheet remembered. Writing the answer is not an operation: it saves nothing but its own
message (assistant.answering)."""

from datetime import datetime, timedelta
from typing import Any, Final
from uuid import UUID

from django.core.cache import cache
from django.db import connection
from django.utils import timezone
from pydantic import Field, field_validator, model_validator

from accounts.models import User
from assistant import models
from assistant.access import person, sheet_person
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
from documents.prompts import FORMS
from operations.core import Context, Operation, OperationError
from operations.registry import register
from orgs.models import Organization
from sites.access import reachable_sites
from sites.operations import SITE_NOT_FOUND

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


SITE_FIELD: Final = "site"
MAX_WORD: Final = 200
MAX_ANSWERS: Final = 500
# What the organization can have remembered. Those not used for longest make room.
MOST_REMEMBERED: Final = 5_000


class SheetAnswer(Schema):
    """A word of a spreadsheet and what it is entered as."""

    # Empty for a site.
    question: str = Field(max_length=4)
    field: str = Field(max_length=60, pattern=r"^\w+$")
    text: str = Field(max_length=MAX_WORD)
    # An option's value, or a site's id. "@leave_out" is no option, so it is not remembered.
    value: str = Field(max_length=300)

    @field_validator("text")
    @classmethod
    def _as_it_is_looked_up(cls, text: str) -> str:
        plain = " ".join(storable(text).split()).lower()
        # A capital can be longer in lower case.
        if not 0 < len(plain) <= MAX_WORD:
            raise ValueError("No word to remember")
        return plain

    @field_validator("value")
    @classmethod
    def _an_option(cls, value: str) -> str:
        plain = storable(value).strip()
        if not plain or plain.startswith("@"):
            raise ValueError("Not an option")
        return plain

    @model_validator(mode="after")
    def _of_a_question_or_a_site(self) -> SheetAnswer:
        if self.question not in FORMS and (self.question or self.field != SITE_FIELD):
            raise ValueError("Unknown question")
        return self


class RememberSheetAnswersIn(Schema):
    answers: list[SheetAnswer] = Field(min_length=1, max_length=MAX_ANSWERS)


class RememberSheetAnswersOut(Schema):
    # Those that are new or say something else than before.
    changed: int


@register
class RememberSheetAnswers(Operation[RememberSheetAnswersIn, RememberSheetAnswersOut]):
    """The answers a person's spreadsheet was entered with, for the organization's next one."""

    name = "assistant.remember_sheet_answers"
    input = RememberSheetAnswersIn
    output = RememberSheetAnswersOut

    def authorize(self, ctx: Context, data: RememberSheetAnswersIn) -> None:
        sheet_person(ctx.signed_in())

    def execute(self, ctx: Context, data: RememberSheetAnswersIn) -> RememberSheetAnswersOut:
        user = ctx.signed_in().user
        org = sheet_person(ctx.signed_in())
        answers = {(a.question, a.field, a.text): a.value for a in data.answers}
        sites = {str(pk) for pk in reachable_sites(user).values_list("pk", flat=True)}
        if any(not question and value not in sites for (question, *_), value in answers.items()):
            raise SITE_NOT_FOUND
        known = {
            (row.question, row.field, row.text): row.value
            for row in models.SheetAnswer.objects.filter(text__in={text for *_, text in answers})
        }
        now = _now()
        models.SheetAnswer.objects.bulk_create(
            [
                models.SheetAnswer(
                    org=org, question=question, field=field, text=text, value=value, updated_at=now
                )
                for (question, field, text), value in answers.items()
            ],
            update_conflicts=True,
            unique_fields=["org", "question", "field", "text"],
            update_fields=["value", "updated_at"],
        )
        kept = models.SheetAnswer.objects.order_by("-updated_at", "-pk")[:MOST_REMEMBERED]
        models.SheetAnswer.objects.exclude(pk__in=kept.values("pk")).delete()
        changed = {key: value for key, value in answers.items() if known.get(key) != value}
        record(
            action="update",
            module="assistant",
            object_type="sheet_answers",
            summary="Remembered the answers for a spreadsheet",
            before={_named(key): known.get(key) for key in changed},
            after={_named(key): value for key, value in changed.items()},
        )
        return RememberSheetAnswersOut(changed=len(changed))


def _named(key: tuple[str, str, str]) -> str:
    question, field, text = key
    return f"{question} {field}: {text}".strip()
