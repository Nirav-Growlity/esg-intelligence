from typing import ClassVar

from django.db import models

from core.db import uuidv7_pk
from tenancy.kinds import Kind
from tenancy.managers import OrgScopedManager


class SiteStatus(models.TextChoices):
    """Today's `is_deleted`: 0 live, 2 locked, 1 deleted (sites.md, "Data")."""

    LIVE = "live"
    LOCKED = "locked"
    DELETED = "deleted"


class Site(models.Model):
    """One facility of an organization (sites.md)."""

    tenancy: ClassVar[Kind] = "org"

    id = uuidv7_pk()
    org = models.ForeignKey("orgs.Organization", on_delete=models.PROTECT, related_name="+")
    # Written on create only, never on update; not unique, as today (sites.md, edge cases).
    site_code = models.CharField(max_length=25)
    name = models.CharField(max_length=50)
    address = models.CharField(max_length=100)
    landmark = models.CharField(max_length=100)
    # ISO codes (ADR 0012): "IN", and "IN-MH" or empty.
    country = models.CharField(max_length=2)
    state = models.CharField(max_length=10, blank=True)
    city = models.CharField(max_length=50)
    zip_code = models.TextField()
    # The display name the form offers ("Head Quarter"), not a key, as today.
    type = models.TextField()
    about = models.TextField(blank=True)
    facility_area_sqm = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True)
    status = models.CharField(max_length=10, choices=SiteStatus.choices, default=SiteStatus.LIVE)
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by = models.UUIDField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects: ClassVar[OrgScopedManager[Site]] = OrgScopedManager()  # type: ignore[assignment]

    class Meta:
        db_table = "sites_site"
        constraints = [
            # Target of the assignment's same-org foreign key (sites/migrations/0002).
            models.UniqueConstraint(fields=["org", "id"], name="site_org_id_unique"),
        ]
        indexes = [models.Index(fields=["org", "status"], name="site_org_status")]

    def __str__(self) -> str:
        return f"{self.site_code} {self.name}"


class SiteAssignment(models.Model):
    """A user's access to one site; replaces today's `users.site_ids` text (A26).

    Org admins reach every site of their org and need no rows. The database refuses a row
    whose user or site belongs to another org (sites/migrations/0002).
    """

    tenancy: ClassVar[Kind] = "org"

    id = uuidv7_pk()
    org = models.ForeignKey("orgs.Organization", on_delete=models.PROTECT, related_name="+")
    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="+")
    site = models.ForeignKey(Site, on_delete=models.CASCADE, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    objects: ClassVar[OrgScopedManager[SiteAssignment]] = OrgScopedManager()  # type: ignore[assignment]

    class Meta:
        db_table = "sites_assignment"
        constraints = [
            models.UniqueConstraint(fields=["user", "site"], name="site_assignment_unique"),
        ]

    def __str__(self) -> str:
        return f"{self.user_id} -> {self.site_id}"


class SiteFuelCvOverride(models.Model):
    """A site's own calorific value for one fuel and unit (today's `site_fuel_cv_overrides`).

    Q1's energy and energy intensity read it (`sites.cv_overrides`). The database refuses a row
    whose site belongs to another org (sites/migrations/0004).
    """

    tenancy: ClassVar[Kind] = "org"

    id = uuidv7_pk()
    org = models.ForeignKey("orgs.Organization", on_delete=models.PROTECT, related_name="+")
    site = models.ForeignKey(Site, on_delete=models.CASCADE, related_name="+")
    # A key of the fuel table (`ghg/calc/fuel_properties_2025.json`) and a form unit, not checked
    # against either, as today.
    fuel_type_key = models.CharField(max_length=100)
    unit = models.CharField(max_length=50)
    net_cv_value = models.DecimalField(max_digits=12, decimal_places=6)
    gross_cv_value = models.DecimalField(max_digits=12, decimal_places=6, null=True, blank=True)
    created_by = models.UUIDField(null=True, blank=True)
    updated_by = models.UUIDField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects: ClassVar[OrgScopedManager[SiteFuelCvOverride]] = OrgScopedManager()  # type: ignore[assignment]

    class Meta:
        db_table = "sites_fuel_cv_override"
        constraints = [
            models.UniqueConstraint(
                fields=["site", "fuel_type_key", "unit"], name="fuel_cv_override_unique"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.site_id} {self.fuel_type_key}:{self.unit}"
