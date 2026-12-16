from typing import Any, ClassVar, cast

from django.db import models

from core.db import uuidv7_pk
from ghg.fields import ExactJSONField
from tenancy.kinds import Kind
from tenancy.managers import OrgScopedManager


class ApprovalStatus(models.TextChoices):
    REVIEW = "review"
    APPROVED = "approved"
    REJECTED = "rejected"


class EntryQuerySet(models.QuerySet["Entry"]):
    def live(self) -> EntryQuerySet:
        """Undeleted entries of live sites: what every read and every edit sees. Today's site-lock
        plugin hides a locked site's rows from every select, the lookups of edit and delete
        included (sites.md, "Enforcement of locks on reads"); a deleted site's entries are
        soft-deleted with it."""
        return self.filter(deleted_at__isnull=True, site__status="live")


class EntryManager(OrgScopedManager["Entry"]):
    _queryset_class = EntryQuerySet

    def get_queryset(self) -> EntryQuerySet:
        return cast(EntryQuerySet, super().get_queryset())

    def live(self) -> EntryQuerySet:
        return self.get_queryset().live()


class Entry(models.Model):
    """One monthly GHG entry: a DEFRA question Q1 to Q19 (today's `entries` row) or a GHG
    Protocol category C1 to C15 (today's `ghg_protocol_entries` row, scope "3-ghg", ADR 0019).
    The two families are told apart by `question_code`, never by `scope`.

    `info` is today's payload: the submitted answers plus `emissionFactor`, `emissionSource`,
    `emissionSourceLabel`, `emissions`, `unitLabel` and `energy` (json-shapes.md). The `factor_*`
    columns are the factor snapshot and its reference (proposal 5.5); the update path reads the
    snapshot in `info`, never the reference.
    """

    tenancy: ClassVar[Kind] = "org"

    id = uuidv7_pk()
    org = models.ForeignKey("orgs.Organization", on_delete=models.PROTECT, related_name="+")
    site = models.ForeignKey("sites.Site", on_delete=models.PROTECT, related_name="+")
    question_code = models.CharField(max_length=4)
    # The question's scope at save, as today (`questions.scope` copied to the row).
    scope = models.CharField(max_length=8)
    month = models.PositiveSmallIntegerField()
    year = models.PositiveSmallIntegerField()
    info = ExactJSONField()
    # The text JavaScript stored, as numeric with the same digits (ADR 0016); null for a skip.
    emission = models.DecimalField(null=True, blank=True)
    # Null and empty differ in today's rows and API (a skip without a remark is null), so the
    # text columns stay nullable.
    remark = models.TextField(null=True, blank=True)  # noqa: DJ001

    factor_value = models.DecimalField(null=True, blank=True)
    factor_unit = models.TextField(null=True, blank=True)  # noqa: DJ001
    factor_source_key = models.TextField(null=True, blank=True)  # noqa: DJ001
    factor_source_name = models.TextField(null=True, blank=True)  # noqa: DJ001
    factor_context_key = models.TextField(null=True, blank=True)  # noqa: DJ001
    factor_year_set = models.ForeignKey(
        "factors.FactorYearSet", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    factor_dataset = models.ForeignKey(
        "factors.FactorDataset", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    factor_dated = models.ForeignKey(
        "factors.DatedFactor", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )

    approval_status = models.CharField(max_length=10, choices=ApprovalStatus.choices)
    approved_by = models.UUIDField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    approval_comment = models.TextField(null=True, blank=True)  # noqa: DJ001

    # The Q4 row an auto-created Q17 belongs to (today's `entries_parent_id`).
    parent = models.ForeignKey(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="children"
    )
    import_id = models.UUIDField(null=True, blank=True)
    # The uploaded file's storage key; files arrive with M9.
    file_key = models.TextField(null=True, blank=True)  # noqa: DJ001

    created_by = models.UUIDField(null=True, blank=True)
    updated_by = models.UUIDField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    deleted_by = models.UUIDField(null=True, blank=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    objects: ClassVar[EntryManager] = EntryManager()

    class Meta:
        db_table = "ghg_entry"
        constraints = [
            # Target of the Q17 child's same-org parent key (ghg/migrations/0002).
            models.UniqueConstraint(fields=["org", "id"], name="entry_org_id_unique"),
        ]
        indexes = [
            models.Index(
                fields=["org", "site", "question_code", "year", "month"], name="entry_site_period"
            ),
            models.Index(fields=["org", "year", "month"], name="entry_org_period"),
        ]

    def __str__(self) -> str:
        return f"{self.question_code} {self.year}-{self.month:02d}"

    @property
    def skipped(self) -> bool:
        info: Any = self.info
        return isinstance(info, dict) and info.get("status") == "skipped"
