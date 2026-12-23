from typing import ClassVar

from django.db import models

from core.db import uuidv7_pk
from tenancy.kinds import Kind
from tenancy.managers import OrgScopedManager, TenantManager


class Plan(models.TextChoices):
    BASIC = "basic"
    PRO = "pro"
    PREMIUM = "premium"
    ENTERPRISE = "enterprise"
    CUSTOM = "custom"


class MeasurementYear(models.TextChoices):
    CALENDAR = "Calendar Year"
    FINANCIAL = "Financial Year"


class Scope3Method(models.TextChoices):
    DEFRA = "defra"
    GHG_PROTOCOL = "ghg_protocol"
    BOTH = "both"


class Organization(models.Model):
    """The tenant (organizations.md, "Data")."""

    tenancy: ClassVar[Kind] = "tenant"

    id = uuidv7_pk()
    # Immutable after create; not unique, as today (organizations.md OQ8).
    org_code = models.CharField(max_length=25)
    company_name = models.CharField(max_length=50)
    address = models.CharField(max_length=100)
    country = models.CharField(max_length=100)
    state = models.CharField(max_length=100, blank=True)
    city = models.CharField(max_length=50)
    zip_code = models.CharField(max_length=20)
    website = models.CharField(max_length=255)
    # ISIC names run to 152 characters.
    sector = models.CharField(max_length=255)
    sub_sector = models.CharField(max_length=255)
    industry = models.CharField(max_length=255, blank=True)
    employee = models.CharField(max_length=50)
    about = models.TextField(blank=True)
    # Storage key of the logo, or None as today (orgs.logo); today's column name.
    company_image = models.CharField(max_length=500, null=True, blank=True)  # noqa: DJ001
    # Empty is "Not Set": orgs today may have no plan (organizations.md, admin list).
    subscription = models.CharField(max_length=20, choices=Plan.choices, blank=True)
    # None means no limit.
    site_limit = models.PositiveIntegerField(null=True, blank=True)
    user_limit = models.PositiveIntegerField(null=True, blank=True)
    # Sign-in is refused once now is later than this (accounts.md, sign-in rule 1).
    expiry_date = models.DateTimeField()
    measurement_year = models.CharField(max_length=20, choices=MeasurementYear.choices)
    scope_3_selection = models.CharField(max_length=20, choices=Scope3Method.choices)
    maker_checker_enabled = models.BooleanField(default=False)
    # Legacy column, always written "all" (organizations.md, edge case 7).
    access = models.CharField(max_length=20, default="all")
    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by = models.UUIDField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects: ClassVar[TenantManager[Organization]] = TenantManager()  # type: ignore[assignment]
    unscoped: ClassVar[models.Manager[Organization]] = models.Manager()

    class Meta:
        db_table = "orgs_organization"

    def __str__(self) -> str:
        return f"{self.org_code} {self.company_name}"


class FeatureState(models.TextChoices):
    ENABLED = "enabled"
    LOCKED = "locked"
    HIDDEN = "hidden"


class FeatureAccess(models.Model):
    """One saved state per catalog key; saving replaces every row of the org (permissions.md)."""

    tenancy: ClassVar[Kind] = "org"

    id = uuidv7_pk()
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="+")
    feature_key = models.CharField(max_length=120)
    state = models.CharField(max_length=10, choices=FeatureState.choices)
    updated_by = models.UUIDField(null=True, blank=True)

    objects: ClassVar[OrgScopedManager[FeatureAccess]] = OrgScopedManager()  # type: ignore[assignment]

    class Meta:
        db_table = "orgs_feature_access"
        constraints = [
            models.UniqueConstraint(fields=["org", "feature_key"], name="feature_access_unique_key")
        ]

    def __str__(self) -> str:
        return f"{self.feature_key}={self.state}"
