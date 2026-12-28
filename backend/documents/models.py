"""Bills and invoices the built-in agent reads into proposals (ADR 0037)."""

from typing import ClassVar

from django.conf import settings
from django.db import models
from django.db.models.functions import Now

from core.db import uuidv7_pk
from tenancy.kinds import Kind
from tenancy.managers import OrgScopedManager


class DocumentStatus(models.TextChoices):
    QUEUED = "queued"
    READING = "reading"
    READY = "ready"
    FAILED = "failed"


class DocumentError(models.TextChoices):
    # More than one request may hold.
    TOO_LONG = "too_long"
    # The model could not open it, or declined to.
    UNREADABLE = "unreadable"
    # The switch went off or the person's access ended before it was read.
    STOPPED = "stopped"
    FAILED = "failed"


class Document(models.Model):
    """One uploaded file and the run that reads it. The file sits at `key`; an entry confirmed
    from it keeps that object as its Supporting Document."""

    tenancy: ClassVar[Kind] = "org"

    id = uuidv7_pk()
    org = models.ForeignKey("orgs.Organization", on_delete=models.CASCADE, related_name="+")
    # Who sent it: the agent acts for them, and only they confirm.
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    # The site the person chose for every line, if they did.
    site_id = models.UUIDField(null=True)
    key = models.TextField(unique=True)
    file_name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    sha256 = models.CharField(max_length=64, blank=True, default="")
    status = models.CharField(
        max_length=10, choices=DocumentStatus.choices, default=DocumentStatus.QUEUED
    )
    error = models.CharField(max_length=20, choices=DocumentError.choices, blank=True, default="")
    supplier = models.CharField(max_length=200, blank=True, default="")
    invoice_number = models.CharField(max_length=100, blank=True, default="")
    # An earlier document of the org with the same file, or the same supplier and invoice.
    repeat_of = models.UUIDField(null=True)
    input_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(db_default=Now())
    started_at = models.DateTimeField(null=True)
    finished_at = models.DateTimeField(null=True)

    objects: ClassVar[OrgScopedManager[Document]] = OrgScopedManager()  # type: ignore[assignment]

    class Meta:
        db_table = "documents_document"
        indexes = [
            models.Index(fields=["org", "-created_at"], name="document_list"),
            models.Index(fields=["org", "sha256"], name="document_same_file"),
            models.Index(fields=["created_at"], name="document_age"),
        ]

    def __str__(self) -> str:
        return self.file_name


class LineProblem(models.TextChoices):
    """Why a line has no proposal and waits for the person."""

    SITE = "site"
    PERIOD = "period"
    QUESTION = "question"
    # The browser works out a flight's distance; the server can't (ADR 0018).
    FLIGHT = "flight"
    VALUES = "values"


class DocumentLine(models.Model):
    """One amount read from a document, and the entry it would make."""

    tenancy: ClassVar[Kind] = "org"

    id = uuidv7_pk()
    org = models.ForeignKey("orgs.Organization", on_delete=models.CASCADE, related_name="+")
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="lines")
    position = models.PositiveSmallIntegerField()
    # What the document says, as read: description, period, quantity, unit, amount, currency.
    read = models.JSONField()
    site_id = models.UUIDField(null=True)
    year = models.PositiveSmallIntegerField(null=True)
    month = models.PositiveSmallIntegerField(null=True)
    question_code = models.CharField(max_length=4, blank=True, default="")
    payload = models.JSONField(default=dict)
    problem = models.CharField(max_length=10, choices=LineProblem.choices, blank=True, default="")
    # {field: message} the form still reports.
    errors = models.JSONField(default=dict)
    # The proposal in the review queue (agents.PendingAction).
    action_id = models.UUIDField(null=True)
    dismissed_at = models.DateTimeField(null=True)

    objects: ClassVar[OrgScopedManager[DocumentLine]] = OrgScopedManager()  # type: ignore[assignment]

    class Meta:
        db_table = "documents_line"
        constraints = [
            models.UniqueConstraint(fields=["document", "position"], name="document_line_once")
        ]

    def __str__(self) -> str:
        return f"{self.document_id}:{self.position}"
