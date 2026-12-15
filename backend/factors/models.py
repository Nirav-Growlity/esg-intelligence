"""Emission factors as published year sets (proposal `question-and-factor-data.md`, 5.2).

Platform-wide reference data: no org, no row security. Anyone signed in reads published sets;
only the staff publication flow writes (ADR 0013).
"""

from typing import ClassVar

from django.db import models

from core.db import uuidv7_pk
from factors.fields import OrderedJSONField
from tenancy.kinds import Kind


class Method(models.TextChoices):
    DEFRA = "defra"  # Q1 to Q19
    GHGP = "ghgp"  # GHG Protocol C1 to C15


class Publisher(models.TextChoices):
    DEFRA = "defra"
    CEA = "cea"
    ECOINVENT = "ecoinvent"
    CADI = "cadi"
    EPA_HUB = "epa_hub"
    # Imported from today's data where the source key doesn't say who published it.
    LEGACY = "legacy"


class ValidityKind(models.TextChoices):
    CALENDAR_YEAR = "calendar_year"
    FINANCIAL_YEAR = "financial_year"
    OPEN = "open"


class DatasetStatus(models.TextChoices):
    DRAFT = "draft"
    APPROVED = "approved"
    PUBLISHED = "published"
    RETIRED = "retired"


class FactorDataset(models.Model):
    """One publication a factor came from ("DEFRA 2025 v1.0"). Provenance only: never read
    by the lookup or the calculation."""

    tenancy: ClassVar[Kind] = "global"

    id = uuidv7_pk()
    publisher = models.CharField(max_length=20, choices=Publisher.choices)
    edition = models.TextField()
    version = models.TextField(blank=True)
    published_on = models.DateField(null=True, blank=True)
    validity_kind = models.CharField(max_length=20, choices=ValidityKind.choices)
    valid_from = models.DateField(null=True, blank=True)
    valid_to = models.DateField(null=True, blank=True)
    source_file_sha256 = models.CharField(max_length=64, blank=True)
    source_file_key = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=DatasetStatus.choices)
    created_by = models.UUIDField(null=True, blank=True)
    approved_by = models.UUIDField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "factors_dataset"

    def __str__(self) -> str:
        return f"{self.publisher} {self.edition} {self.version}".strip()


class YearSetStatus(models.TextChoices):
    DRAFT = "draft"
    PUBLISHED = "published"
    SUPERSEDED = "superseded"


class FactorYearSet(models.Model):
    """Everything one (method, question, year) offers: choice lists and factors. Published
    whole and never changed afterwards; a correction is a new revision (ADR 0013)."""

    tenancy: ClassVar[Kind] = "global"

    id = uuidv7_pk()
    method = models.CharField(max_length=10, choices=Method.choices)
    question_code = models.CharField(max_length=10)
    year = models.SmallIntegerField()
    revision = models.IntegerField(default=1)
    status = models.CharField(max_length=20, choices=YearSetStatus.choices)
    created_by = models.UUIDField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    approved_by = models.UUIDField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    published_by = models.UUIDField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    # The published set a draft was copied from; publishing refuses a draft whose year has
    # since gained another published set (ADR 0013).
    base_set = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    # Everyone who started, edited or imported into the draft: none of them may approve or
    # publish it, so one person alone can never publish a set (ADR 0013).
    # User ids as strings.
    contributors = models.JSONField(default=list, blank=True)
    # The dataset that records hand edits made in this draft, created on the first edit.
    edit_dataset = models.ForeignKey(
        "FactorDataset", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        db_table = "factors_year_set"
        constraints = [
            models.UniqueConstraint(
                fields=["method", "question_code", "year"],
                condition=models.Q(status="draft"),
                name="factors_year_set_one_draft",
            ),
            models.UniqueConstraint(
                fields=["method", "question_code", "year", "revision"],
                name="factors_year_set_revision_unique",
            ),
            models.UniqueConstraint(
                fields=["method", "question_code", "year"],
                condition=models.Q(status="published"),
                name="factors_year_set_one_published",
            ),
        ]
        indexes = [
            models.Index(
                fields=["method", "question_code", "status", "year"],
                name="factors_year_set_lookup",
            )
        ]

    def __str__(self) -> str:
        return f"{self.method} {self.question_code} {self.year} r{self.revision}"


class WorkbookUpload(models.Model):
    """One DESNZ flat-file workbook staff uploaded: its hash and the rows the mapping profile
    does not map (proposal 5.4, steps 2 and 3). The file itself is not kept yet."""

    tenancy: ClassVar[Kind] = "global"

    id = uuidv7_pk()
    file_name = models.TextField()
    sha256 = models.CharField(max_length=64)
    year = models.SmallIntegerField()
    version = models.TextField(blank=True)
    created_by = models.UUIDField()
    created_at = models.DateTimeField(auto_now_add=True)
    # Workbook rows (kg CO2e totals) the profile maps to nothing, in workbook order.
    unmapped = models.JSONField(default=list)

    class Meta:
        db_table = "factors_workbook_upload"

    def __str__(self) -> str:
        return f"{self.file_name} {self.sha256[:12]}"


class FactorImport(models.Model):
    """What one upload did to one draft. Each draft gets its own dataset, so discarding a
    draft never touches a dataset another set still uses."""

    tenancy: ClassVar[Kind] = "global"

    id = uuidv7_pk()
    upload = models.ForeignKey(WorkbookUpload, on_delete=models.PROTECT, related_name="+")
    year_set = models.ForeignKey(FactorYearSet, on_delete=models.CASCADE, related_name="+")
    dataset = models.ForeignKey(FactorDataset, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    # Counts, plus this question's empty, renamed and missing workbook rows.
    summary = models.JSONField(default=dict)

    class Meta:
        db_table = "factors_import"

    def __str__(self) -> str:
        return f"{self.upload_id} {self.year_set_id}"


class ChoiceList(models.Model):
    """One option list of a year set: a field's fixed options (`field:<id>`, path empty) or
    one leaf of a resolver tree (`resolver:<name>`, path = the keys down to the leaf)."""

    tenancy: ClassVar[Kind] = "global"

    id = uuidv7_pk()
    year_set = models.ForeignKey(FactorYearSet, on_delete=models.CASCADE, related_name="+")
    name = models.TextField()
    path = models.JSONField(default=list)
    # Order of the lists within the year set, so trees rebuild in today's key order.
    position = models.IntegerField()

    class Meta:
        db_table = "factors_choice_list"
        constraints = [
            models.UniqueConstraint(
                fields=["year_set", "position"], name="factors_choice_list_position_unique"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} {self.path}"


class ChoiceItem(models.Model):
    """One option, kept whole (`value`, `label`, and `group` or `disabled` where today's has
    them). Duplicates are kept as they are today."""

    tenancy: ClassVar[Kind] = "global"

    id = uuidv7_pk()
    choice_list = models.ForeignKey(ChoiceList, on_delete=models.CASCADE, related_name="+")
    position = models.IntegerField()
    value = models.TextField()
    option = OrderedJSONField()

    class Meta:
        db_table = "factors_choice_item"
        constraints = [
            models.UniqueConstraint(
                fields=["choice_list", "position"], name="factors_choice_item_position_unique"
            ),
        ]

    def __str__(self) -> str:
        return self.value


class ResolverData(models.Model):
    """A resolver entry that is not an option tree (today's C2 carries factor buckets there).
    Nothing reads it for a calculation; it is kept so the form rebuilds exactly."""

    tenancy: ClassVar[Kind] = "global"

    id = uuidv7_pk()
    year_set = models.ForeignKey(FactorYearSet, on_delete=models.CASCADE, related_name="+")
    name = models.TextField()
    position = models.IntegerField()
    data = OrderedJSONField()

    class Meta:
        db_table = "factors_resolver_data"
        constraints = [
            models.UniqueConstraint(
                fields=["year_set", "name"], name="factors_resolver_data_name_unique"
            ),
        ]

    def __str__(self) -> str:
        return self.name


class FactorUnit(models.Model):
    """One unit a context offers in its year. A unit exists even with no sources (today's
    empty source maps still appear in the unit dropdown)."""

    tenancy: ClassVar[Kind] = "global"

    id = uuidv7_pk()
    year_set = models.ForeignKey(FactorYearSet, on_delete=models.CASCADE, related_name="+")
    context_key = models.TextField()
    unit_key = models.TextField()
    label = models.TextField()
    # Today's object key order: units are offered, and sources defaulted, in this order.
    context_position = models.IntegerField()
    unit_position = models.IntegerField()

    class Meta:
        db_table = "factors_unit"
        constraints = [
            models.UniqueConstraint(
                fields=["year_set", "context_key", "unit_key"], name="factors_unit_unique"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.context_key} {self.unit_key}"


class Factor(models.Model):
    """One number: kg CO₂e per unit from one source."""

    tenancy: ClassVar[Kind] = "global"

    id = uuidv7_pk()
    unit = models.ForeignKey(FactorUnit, on_delete=models.CASCADE, related_name="+")
    source_key = models.TextField()
    name = models.TextField()
    # The lowest position is today's "first key", the default source.
    position = models.IntegerField()
    # Unconstrained numeric: the exact digits imported, so float() matches today's Number().
    # Null where today's value is null (kept, never "fixed").
    factor = models.DecimalField(null=True, blank=True)
    attrs = OrderedJSONField(default=dict, blank=True)
    dataset = models.ForeignKey(FactorDataset, on_delete=models.PROTECT, related_name="+")

    class Meta:
        db_table = "factors_factor"
        constraints = [
            models.UniqueConstraint(fields=["unit", "source_key"], name="factors_factor_unique"),
            models.UniqueConstraint(
                fields=["unit", "position"], name="factors_factor_position_unique"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.source_key} {self.factor}"


class DatedFactor(models.Model):
    """A factor valid for a month window: today's India CEA financial-year rows
    (factors.md, "CEA"). Months are kept as today stores them, because the lookup compares
    (year, month) pairs and treats a missing end month its own way."""

    tenancy: ClassVar[Kind] = "global"

    id = uuidv7_pk()
    dataset = models.ForeignKey(FactorDataset, on_delete=models.PROTECT, related_name="+")
    question_code = models.CharField(max_length=10)
    context_key = models.TextField()
    unit_key = models.TextField()
    period_key = models.TextField()
    factor = models.DecimalField()
    source_name = models.TextField()
    source_code = models.TextField()
    from_year = models.SmallIntegerField()
    from_month = models.SmallIntegerField()
    to_year = models.SmallIntegerField(null=True, blank=True)
    to_month = models.SmallIntegerField(null=True, blank=True)
    active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "factors_dated_factor"
        constraints = [
            # A deactivated period may be created again (factors.md, edge case 13).
            models.UniqueConstraint(
                fields=["question_code", "context_key", "period_key"],
                condition=models.Q(active=True),
                name="factors_dated_factor_active_period",
            ),
            models.CheckConstraint(
                condition=models.Q(from_month__gte=1, from_month__lte=12),
                name="factors_dated_factor_from_month",
            ),
            models.CheckConstraint(
                condition=models.Q(to_month__isnull=True)
                | models.Q(to_month__gte=1, to_month__lte=12),
                name="factors_dated_factor_to_month",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.question_code} {self.context_key} {self.period_key}"
