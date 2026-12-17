from typing import ClassVar

from django.db import models

from core.db import uuidv7_pk
from tenancy.kinds import Kind
from tenancy.managers import OrgScopedManager


class Upload(models.Model):
    """A presigned upload handed to the browser (ADR 0003 B6), until a write claims it.

    The object already sits at its final key; an upload nobody claims within a day is removed with
    its object by the daily cleanup (`files.tasks`).
    """

    tenancy: ClassVar[Kind] = "org"

    id = uuidv7_pk()
    org = models.ForeignKey("orgs.Organization", on_delete=models.PROTECT, related_name="+")
    user = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    key = models.TextField(unique=True)
    file_name = models.CharField(max_length=255)
    # As declared when the link was asked for; the claim compares the stored object with it.
    size = models.BigIntegerField()
    content_type = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    claimed_at = models.DateTimeField(null=True, blank=True)

    objects: ClassVar[OrgScopedManager[Upload]] = OrgScopedManager()  # type: ignore[assignment]

    class Meta:
        db_table = "files_upload"
        indexes = [models.Index(fields=["created_at"], name="files_upload_created")]

    def __str__(self) -> str:
        return self.key
