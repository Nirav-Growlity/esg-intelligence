from typing import ClassVar

from django.db import models

from core.db import uuidv7_pk
from tenancy.kinds import Kind
from tenancy.managers import OrgScopedManager


class AuditRecord(models.Model):
    """The columns of an audit row, live or archived."""

    id = uuidv7_pk()
    action = models.CharField(max_length=60)
    action_at = models.DateTimeField(db_default=models.functions.Now())
    # Set by the trigger from app.* settings; whatever the writer passes is replaced.
    actor_id = models.UUIDField(null=True)
    actor_kind = models.CharField(max_length=10, default="anonymous")
    impersonated_by = models.UUIDField(null=True)
    # The agent's OAuth client: on its own proposals, and on the changes a person confirmed
    # from them.
    agent_client_id = models.CharField(max_length=100, null=True)  # noqa: DJ001 (the trigger writes NULL)
    org_id = models.UUIDField(null=True)
    request_id = models.CharField(max_length=64, blank=True, default="")
    # Copied at write time from the scope.
    actor_role = models.CharField(max_length=20, default="unknown")
    actor_name = models.CharField(max_length=100, blank=True, default="")
    actor_email = models.CharField(max_length=254, blank=True, default="")
    ip_address = models.CharField(max_length=45, blank=True, default="")
    user_agent = models.CharField(max_length=255, blank=True, default="")
    module = models.CharField(max_length=40, blank=True, default="")
    object_type = models.CharField(max_length=60)
    object_id = models.UUIDField(null=True)
    site_id = models.UUIDField(null=True)
    ques_code = models.CharField(max_length=20, blank=True, default="")
    period_start = models.DateField(null=True)
    summary = models.CharField(max_length=500, blank=True, default="")
    changed_fields = models.JSONField(null=True)
    old_data = models.JSONField(null=True)
    new_data = models.JSONField(null=True)
    source = models.CharField(max_length=20, default="web")

    class Meta:
        abstract = True


class AuditLog(AuditRecord):
    """Append-only activity evidence (audit.md). A trigger fills the actor, org and request
    columns from the transaction's scope and refuses UPDATE, TRUNCATE and every DELETE but the
    archive command's move of a registered year (`audit_log_archived`)."""

    tenancy: ClassVar[Kind] = "org"
    append_only: ClassVar[bool] = True

    objects: ClassVar[OrgScopedManager[AuditLog]] = OrgScopedManager()  # type: ignore[assignment]

    class Meta:
        db_table = "audit_log"
        indexes = [
            models.Index(fields=["org_id", "-action_at"], name="audit_org_time"),
            models.Index(fields=["object_type", "object_id"], name="audit_object"),
            models.Index(fields=["request_id"], name="audit_request"),
        ]

    def __str__(self) -> str:
        return f"{self.action} {self.object_type}"


class AuditArchive(models.Model):
    """One archived financial year of one org, or of the rows with no org (`platform`)
    (audit.md, `audit_log_archives`). Written only by `archive_audit_log`, as the owner."""

    tenancy: ClassVar[Kind] = "org"
    append_only: ClassVar[bool] = True

    id = uuidv7_pk()
    org_id = models.UUIDField(null=True)
    fy_start = models.PositiveSmallIntegerField()
    label = models.CharField(max_length=12)
    window_start = models.DateTimeField()
    window_end = models.DateTimeField()
    storage_key = models.CharField(max_length=200)
    row_count = models.PositiveIntegerField()
    size_bytes = models.PositiveBigIntegerField()
    sha256 = models.CharField(max_length=64)
    archived_at = models.DateTimeField(db_default=models.functions.Now())

    objects: ClassVar[OrgScopedManager[AuditArchive]] = OrgScopedManager()  # type: ignore[assignment]

    class Meta:
        db_table = "audit_log_archive"
        constraints = (
            models.UniqueConstraint(
                fields=["org_id", "fy_start"], name="audit_archive_year", nulls_distinct=False
            ),
        )

    def __str__(self) -> str:
        return f"{self.org_id or 'platform'} {self.label}"


class ArchivedAuditLog(AuditRecord):
    """An audit row moved out of `audit_log` with its year; read alongside it as today reads
    archive files. Rows keep their id and every column."""

    tenancy: ClassVar[Kind] = "org"
    append_only: ClassVar[bool] = True

    archive = models.ForeignKey(AuditArchive, on_delete=models.PROTECT, related_name="+")

    objects: ClassVar[OrgScopedManager[ArchivedAuditLog]] = OrgScopedManager()  # type: ignore[assignment]

    class Meta:
        db_table = "audit_log_archived"
        indexes = [
            models.Index(fields=["org_id", "-action_at"], name="audit_archived_org_time"),
            models.Index(fields=["archive", "-action_at"], name="audit_archived_year_time"),
            models.Index(fields=["object_type", "object_id"], name="audit_archived_object"),
            models.Index(fields=["request_id"], name="audit_archived_request"),
        ]

    def __str__(self) -> str:
        return f"{self.action} {self.object_type}"


class LoginLog(models.Model):
    """One row per ordinary new session (audit.md O11)."""

    tenancy: ClassVar[Kind] = "identity"

    id = uuidv7_pk()
    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="+")
    device = models.CharField(max_length=100, blank=True)
    browser = models.CharField(max_length=100, blank=True)
    ip_address = models.CharField(max_length=45, blank=True, default="")
    # Filled by an IP lookup service once one is chosen; empty until then.
    ip_check = models.JSONField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "audit_login_log"
        # The staff landing pages and counts the history by date (navigation.md).
        indexes = (models.Index(fields=["-created_at", "-id"], name="login_log_newest"),)

    def __str__(self) -> str:
        return f"login {self.created_at}"
