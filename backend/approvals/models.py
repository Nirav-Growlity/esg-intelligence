"""Staff change requests and edit-access requests (approvals.md, "Admin change requests" and
"Admin access requests"). Both are platform rows: only staff read them, in platform scope; the
sign-in path reads a staff member's own grants (accounts.principal)."""

from typing import ClassVar

from django.db import models
from django.db.models import Q

from core.db import uuidv7_pk
from tenancy.kinds import Kind
from tenancy.managers import PlatformManager


class ChangeStatus(models.TextChoices):
    PENDING = "pending"
    # Never written here: an approve runs in one transaction. Kept for migrated rows that a
    # cut-off approve left behind (ChangeRequests.ts:17-20).
    APPLYING = "applying"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


WAITING = (ChangeStatus.PENDING, ChangeStatus.APPLYING)


class ChangeRequest(models.Model):
    """A change by Admin or Admin User, held until a Super Admin approves or rejects it.

    `payload` holds only the differing fields for an update (plus the record id), the whole
    input for a create, and the input as sent for delete, lock and unlock. `before` holds the
    old values of those fields, or the whole record for delete, lock and unlock.
    """

    tenancy: ClassVar[Kind] = "platform"

    id = uuidv7_pk()
    requester = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    # Today's keys ("site.update"); approvals.holds maps each to its one operation.
    change_type = models.CharField(max_length=40)
    # organizations, sites or users; empty for a create.
    target_type = models.CharField(max_length=20, blank=True)
    target_id = models.UUIDField(null=True, blank=True)
    org = models.ForeignKey(
        "orgs.Organization", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    summary = models.CharField(max_length=500)
    payload = models.JSONField()
    before = models.JSONField(null=True, blank=True)
    # A held logo as uploaded: {"key", "name", "type"} under the org's pending folder
    # (today's file_json). Deleted once the request is decided.
    file = models.JSONField(null=True, blank=True)
    status = models.CharField(
        max_length=10, choices=ChangeStatus.choices, default=ChangeStatus.PENDING
    )
    decided_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_note = models.TextField(blank=True, default="")
    # Why the last approve did not apply; cleared when one does.
    last_error = models.CharField(max_length=500, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects: ClassVar[PlatformManager[ChangeRequest]] = PlatformManager()  # type: ignore[assignment]

    class Meta:
        db_table = "approvals_change_request"
        constraints = [
            # One open request per record (approvals.md); creates have no record yet.
            models.UniqueConstraint(
                fields=["target_type", "target_id"],
                condition=Q(status__in=WAITING) & Q(target_id__isnull=False),
                name="change_request_one_open",
            ),
        ]
        indexes = [models.Index(fields=["status", "created_at"], name="change_request_status")]

    def __str__(self) -> str:
        return self.summary


class AccessStatus(models.TextChoices):
    """Stored states. "expired" is never stored: an approved grant past `expires_at`, judged
    by the database clock, reads as expired (access-requests.ts:4)."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    REVOKED = "revoked"
    CANCELLED = "cancelled"


ACCESS_HOURS = (1, 2, 4, 8, 24, 48)


class AccessRequest(models.Model):
    """A staff member's request to edit an organization while logged in as it."""

    tenancy: ClassVar[Kind] = "platform"

    id = uuidv7_pk()
    requester = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    org = models.ForeignKey("orgs.Organization", on_delete=models.PROTECT, related_name="+")
    reason = models.TextField()
    requested_hours = models.PositiveSmallIntegerField()
    granted_hours = models.PositiveSmallIntegerField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=10, choices=AccessStatus.choices, default=AccessStatus.PENDING
    )
    decided_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_note = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects: ClassVar[PlatformManager[AccessRequest]] = PlatformManager()  # type: ignore[assignment]

    class Meta:
        db_table = "approvals_access_request"
        constraints = [
            # Two sends at once must not both pass the "already pending" check.
            models.UniqueConstraint(
                fields=["requester", "org"],
                condition=Q(status="pending"),
                name="access_request_one_pending",
            ),
            models.CheckConstraint(
                condition=Q(requested_hours__in=ACCESS_HOURS), name="access_request_hours"
            ),
        ]
        indexes = [
            models.Index(fields=["requester", "org", "status"], name="access_request_grant"),
        ]

    def __str__(self) -> str:
        return f"{self.requester_id} {self.org_id} {self.status}"
