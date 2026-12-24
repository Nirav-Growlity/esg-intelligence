"""Agents: the per-org switches and the changes agents propose for a person to confirm."""

from typing import ClassVar

from django.conf import settings
from django.db import models
from django.db.models.functions import Now

from core.db import uuidv7_pk
from tenancy.kinds import Kind
from tenancy.managers import OrgScopedManager


class AgentAccess(models.Model):
    """Whether agents may act for this org's people. No row means the defaults below; only
    staff switch it (agents.set_access)."""

    tenancy: ClassVar[Kind] = "org"

    id = uuidv7_pk()
    org = models.OneToOneField("orgs.Organization", on_delete=models.CASCADE, related_name="+")
    # Outside agents.
    enabled = models.BooleanField(default=False)
    # The built-in document reader, which sends customers' documents to Anthropic. On for every
    # org with the AI assistant (agents.auth) until staff turn it off (ADRs 0037 and 0040).
    documents_enabled = models.BooleanField(default=True, db_default=True)
    changed_by = models.UUIDField(null=True)
    changed_at = models.DateTimeField(db_default=Now())

    objects: ClassVar[OrgScopedManager[AgentAccess]] = OrgScopedManager()  # type: ignore[assignment]

    class Meta:
        db_table = "agents_access"

    def __str__(self) -> str:
        return f"agents {'on' if self.enabled else 'off'}"


class ActionStatus(models.TextChoices):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    EXPIRED = "expired"
    # Confirm ran the operation and it refused (a rule, a lock, or the record changed).
    FAILED = "failed"


class PendingAction(models.Model):
    """One change an agent proposed: the operation, its input and the preview it gave. Nothing
    is saved until the person it acts for confirms (agents.confirm)."""

    tenancy: ClassVar[Kind] = "org"

    id = uuidv7_pk()
    org = models.ForeignKey("orgs.Organization", on_delete=models.CASCADE, related_name="+")
    operation = models.CharField(max_length=60)
    input = models.JSONField()
    preview = models.JSONField(null=True)
    summary = models.CharField(max_length=300, blank=True, default="")
    site_id = models.UUIDField(null=True)
    question_code = models.CharField(max_length=4, blank=True, default="")
    year = models.PositiveSmallIntegerField(null=True)
    month = models.PositiveSmallIntegerField(null=True)
    # The person the agent acts for; only they can confirm.
    on_behalf_of = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+"
    )
    agent_client_id = models.CharField(max_length=100)
    agent_name = models.CharField(max_length=100, blank=True, default="")
    # Proposals sent together (a month of entries), confirmed together from the queue.
    batch_id = models.UUIDField(null=True)
    # The object the entry gets as its Supporting Document. Set by the server's own document
    # reader, never from an agent's input.
    attachment_key = models.TextField(blank=True, default="", db_default="")
    # Sent by the agent; the same key and input returns the stored action instead of a second one.
    idempotency_key = models.CharField(max_length=200)
    input_hash = models.CharField(max_length=64)
    # The record an edit, delete or skip targets, as it was when proposed; confirm refuses
    # if it changed since.
    target_id = models.UUIDField(null=True)
    target_updated_at = models.DateTimeField(null=True)
    status = models.CharField(
        max_length=10, choices=ActionStatus.choices, default=ActionStatus.PENDING
    )
    created_at = models.DateTimeField(db_default=Now())
    expires_at = models.DateTimeField()
    decided_by = models.UUIDField(null=True)
    decided_at = models.DateTimeField(null=True)
    result = models.JSONField(null=True)
    error = models.JSONField(null=True)

    objects: ClassVar[OrgScopedManager[PendingAction]] = OrgScopedManager()  # type: ignore[assignment]

    class Meta:
        db_table = "agents_pending_action"
        constraints = [
            models.UniqueConstraint(
                fields=["agent_client_id", "on_behalf_of", "idempotency_key"],
                name="pending_action_one_per_key",
            )
        ]
        indexes = [
            models.Index(fields=["org", "status", "-created_at"], name="pending_action_queue"),
            models.Index(fields=["batch_id"], name="pending_action_batch"),
            models.Index(fields=["status", "expires_at"], name="pending_action_expiry"),
        ]

    def __str__(self) -> str:
        return f"{self.operation} {self.status}"
