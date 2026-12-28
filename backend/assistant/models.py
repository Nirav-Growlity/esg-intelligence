"""The assistant's conversations (ADR 0038): private to one person, kept until they delete them."""

from typing import ClassVar

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.db.models.functions import Now

from core.db import uuidv7_pk
from tenancy.kinds import Kind
from tenancy.managers import OrgScopedManager, PersonScopedManager


class Conversation(models.Model):
    tenancy: ClassVar[Kind] = "person"

    id = uuidv7_pk()
    org = models.ForeignKey("orgs.Organization", on_delete=models.CASCADE, related_name="+")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    title = models.CharField(max_length=60)
    created_at = models.DateTimeField(db_default=Now())
    updated_at = models.DateTimeField(db_default=Now())

    objects: ClassVar[PersonScopedManager[Conversation]] = PersonScopedManager()  # type: ignore[assignment]

    class Meta:
        db_table = "assistant_conversation"
        indexes = [models.Index(fields=["user", "-updated_at"], name="assistant_conv_list")]
        # What a message's own org and person are held to (migration 0002).
        constraints = [
            models.UniqueConstraint(fields=["org", "user", "id"], name="assistant_conv_owner")
        ]

    def __str__(self) -> str:
        return str(self.pk)


class Role(models.TextChoices):
    USER = "user"
    ASSISTANT = "assistant"


class MessageStatus(models.TextChoices):
    # Asked, but the browser has not opened the answer's stream yet.
    WAITING = "waiting"
    RUNNING = "running"
    DONE = "done"
    # The person stopped it, closed the tab or asked something else.
    STOPPED = "stopped"
    FAILED = "failed"


UNFINISHED = (MessageStatus.WAITING, MessageStatus.RUNNING)


class MessageError(models.TextChoices):
    # Claude could not be reached or took too long.
    UNAVAILABLE = "unavailable"
    DECLINED = "declined"
    # The conversation, or the answer, no longer fits.
    TOO_LONG = "too_long"
    DAILY_LIMIT = "daily_limit"
    # The feature went off or the person's access ended while it was answering.
    NO_ACCESS = "no_access"
    FAILED = "failed"


class Message(models.Model):
    """What the person asked, or the answer to it. `parts` is what the panel shows, in order:
    text, results built by the server and links (assistant.parts)."""

    tenancy: ClassVar[Kind] = "person"

    id = uuidv7_pk()
    org = models.ForeignKey("orgs.Organization", on_delete=models.CASCADE, related_name="+")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="messages"
    )
    role = models.CharField(max_length=10, choices=Role.choices)
    parts = models.JSONField(default=list)
    # A question's page, site and month, as the person had them open.
    context = models.JSONField(default=dict)
    status = models.CharField(
        max_length=10, choices=MessageStatus.choices, default=MessageStatus.DONE
    )
    error = models.CharField(max_length=20, choices=MessageError.choices, blank=True, default="")
    # The tools an answer used, in order: {tool, ok}.
    steps = models.JSONField(default=list)
    # Figures in the answer's text that none of its sources hold (assistant.figures).
    unverified = models.JSONField(default=list)
    input_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(db_default=Now())
    started_at = models.DateTimeField(null=True)
    finished_at = models.DateTimeField(null=True)

    objects: ClassVar[PersonScopedManager[Message]] = PersonScopedManager()  # type: ignore[assignment]

    class Meta:
        db_table = "assistant_message"
        indexes = [models.Index(fields=["conversation", "id"], name="assistant_msg_order")]
        constraints = [
            models.UniqueConstraint(
                fields=["user"],
                condition=Q(status__in=("waiting", "running")),
                name="assistant_one_answer",
            )
        ]

    def __str__(self) -> str:
        return str(self.pk)


class DailyUse(models.Model):
    """The organization's tokens of one day, counted for its limit. Holds no text and names no
    person, so it is the organization's while the conversations are not."""

    tenancy: ClassVar[Kind] = "org"

    id = uuidv7_pk()
    org = models.ForeignKey("orgs.Organization", on_delete=models.CASCADE, related_name="+")
    day = models.DateField()
    tokens = models.PositiveBigIntegerField(default=0)

    objects: ClassVar[OrgScopedManager[DailyUse]] = OrgScopedManager()  # type: ignore[assignment]

    class Meta:
        db_table = "assistant_daily_use"
        constraints = [models.UniqueConstraint(fields=["org", "day"], name="assistant_day_once")]

    def __str__(self) -> str:
        return f"{self.org_id} {self.day}"


class SheetAnswer(models.Model):
    """What a word of the organization's spreadsheets was entered as, for its next file
    (ADR 0041). Of the whole organization: a colleague's file uses the same words."""

    tenancy: ClassVar[Kind] = "org"

    id = uuidv7_pk()
    org = models.ForeignKey("orgs.Organization", on_delete=models.CASCADE, related_name="+")
    # Empty for a site: its name means the same in every entry type.
    question = models.CharField(max_length=4, blank=True)
    field = models.CharField(max_length=60)
    # As the browser compares words: lower case, single spaces.
    text = models.CharField(max_length=200)
    # An option's value or a site's id. Checked when it is used: either can be gone by then.
    value = models.CharField(max_length=300)
    updated_at = models.DateTimeField(db_default=Now())

    objects: ClassVar[OrgScopedManager[SheetAnswer]] = OrgScopedManager()  # type: ignore[assignment]

    class Meta:
        db_table = "assistant_sheet_answer"
        constraints = [
            models.UniqueConstraint(
                fields=["org", "question", "field", "text"], name="assistant_sheet_answer_once"
            )
        ]

    def __str__(self) -> str:
        return f"{self.question} {self.field}: {self.text}"
