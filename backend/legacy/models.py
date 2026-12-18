from typing import ClassVar

from django.db import models

from core.db import uuidv7_pk
from tenancy.kinds import Kind


class IdMap(models.Model):
    """Which new row an old row became (ADR 0025). Keyed by the old table as well, because
    `entries` and `ghg_protocol_entries` reuse the same ids. Holds ids only, no client data.

    Rows of tables a later module imports (an audit row pointing at an ESG submission) are
    entered here first, so that module reuses the id instead of making a new one.
    """

    tenancy: ClassVar[Kind] = "global"

    id = uuidv7_pk()
    source_table = models.CharField(max_length=64)
    # Text, because today's notifications use CHAR(36) ids.
    legacy_id = models.CharField(max_length=64)
    new_id = models.UUIDField(unique=True)

    class Meta:
        db_table = "legacy_id_map"
        constraints = [
            models.UniqueConstraint(fields=["source_table", "legacy_id"], name="id_map_unique")
        ]

    def __str__(self) -> str:
        return f"{self.source_table}#{self.legacy_id}"
