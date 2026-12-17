"""The in-app inboxes, both in one table (notifications.md, "Data").

A user-inbox row belongs to the recipient's org. A Super Admin's row has no org: only platform
scope reads or changes it, and `about_org` names the organization it concerns (today's text
`org_id`, empty when there is none)."""

from typing import ClassVar

from django.db import models
from django.db.models import Q
from django.db.models.functions import Now

from core.db import uuidv7_pk
from tenancy.kinds import Kind
from tenancy.managers import OrgScopedManager

ADMIN_TYPES = ("admin.organization.changed", "admin.change.requested", "admin.org_access.requested")


class Notification(models.Model):
    tenancy: ClassVar[Kind] = "org"

    id = uuidv7_pk()
    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="+")
    org = models.ForeignKey(
        "orgs.Organization", null=True, blank=True, on_delete=models.CASCADE, related_name="+"
    )
    about_org = models.ForeignKey(
        "orgs.Organization", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    type = models.CharField(max_length=120)
    title = models.CharField(max_length=255)
    message = models.TextField()
    data = models.JSONField(default=dict, blank=True)
    dedupe_key = models.CharField(max_length=255, null=True, blank=True)  # noqa: DJ001
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(db_default=Now())

    objects: ClassVar[OrgScopedManager[Notification]] = OrgScopedManager()  # type: ignore[assignment]

    class Meta:
        db_table = "notifications"
        constraints = [
            # Today's unique (user, org, key): a NULL key never collides, a missing org does.
            models.UniqueConstraint(
                "user",
                "org",
                "dedupe_key",
                name="notification_dedupe",
                nulls_distinct=False,
                condition=Q(dedupe_key__isnull=False),
            ),
        ]
        indexes = [
            models.Index(fields=["user", "org", "-created_at", "-id"], name="notification_inbox"),
            models.Index(
                fields=["user", "org", "read_at", "-created_at", "-id"], name="notification_unread"
            ),
        ]

    def __str__(self) -> str:
        return self.title
