from typing import ClassVar

from django.db import models

from core.db import uuidv7_pk
from tenancy.kinds import Kind
from tenancy.managers import OrgScopedManager


class OrgIntensityMetric(models.Model):
    """The organization's denominators for one period (today's `org_intensity_metrics`).

    A period is a calendar year (month 1) or a financial year (month 4), keyed by its start.
    There is no unique key, as today (intensity.md E12): readers take the newest `updated_at`.
    """

    tenancy: ClassVar[Kind] = "org"

    id = uuidv7_pk()
    org = models.ForeignKey("orgs.Organization", on_delete=models.CASCADE, related_name="+")
    reporting_year = models.IntegerField()
    reporting_month = models.IntegerField()
    revenue = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True)
    revenue_currency = models.CharField(max_length=10, null=True, blank=True)  # noqa: DJ001
    turnover = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True)
    ppp_adjusted_revenue = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    facility_area_sqm = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True)
    employee_count = models.IntegerField(null=True, blank=True)
    production_output = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True)
    production_unit = models.CharField(max_length=50, null=True, blank=True)  # noqa: DJ001
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects: ClassVar[OrgScopedManager[OrgIntensityMetric]] = OrgScopedManager()  # type: ignore[assignment]

    class Meta:
        db_table = "intensity_org_metric"
        indexes = [
            models.Index(
                fields=["org", "reporting_year", "reporting_month"], name="org_metric_period"
            )
        ]

    def __str__(self) -> str:
        return f"{self.org_id} {self.reporting_year}-{self.reporting_month}"


class SiteOperationalMetric(models.Model):
    """A site's operating figures for one month (today's `site_operational_metrics`), the
    denominators of site intensity. Only the columns intensity reads are kept; today's other
    columns belong to modules outside the first release.

    The database refuses a row whose site belongs to another org (intensity/migrations/0002).
    """

    tenancy: ClassVar[Kind] = "org"

    id = uuidv7_pk()
    org = models.ForeignKey("orgs.Organization", on_delete=models.PROTECT, related_name="+")
    site = models.ForeignKey("sites.Site", on_delete=models.CASCADE, related_name="+")
    reporting_year = models.IntegerField()
    reporting_month = models.IntegerField()
    # Today's column sizes (migrations/2025_03_create_site_operational_metrics.sql); turnover
    # and PPP revenue were added without a migration, so they take the org table's size.
    revenue = models.DecimalField(max_digits=15, decimal_places=2, null=True, blank=True)
    revenue_currency = models.CharField(max_length=10, null=True, blank=True)  # noqa: DJ001
    turnover = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True)
    ppp_adjusted_revenue = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    employee_count = models.IntegerField(null=True, blank=True)
    production_output = models.DecimalField(max_digits=15, decimal_places=3, null=True, blank=True)
    production_unit = models.CharField(max_length=50, null=True, blank=True)  # noqa: DJ001
    # The org admin's check of the month's figures (today's PATCH /api/operational-metrics/update).
    # An edit afterwards leaves it set, as today.
    verified = models.BooleanField(default=False, db_default=False)
    verified_by = models.UUIDField(null=True, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    created_by = models.UUIDField(null=True, blank=True)
    updated_by = models.UUIDField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by = models.UUIDField(null=True, blank=True)

    objects: ClassVar[OrgScopedManager[SiteOperationalMetric]] = OrgScopedManager()  # type: ignore[assignment]

    class Meta:
        db_table = "intensity_site_metric"
        constraints = [
            # Today's key is (site, year, month, is_deleted), which refuses a second delete of
            # the same month; only live rows need to be one per month.
            models.UniqueConstraint(
                fields=["site", "reporting_year", "reporting_month"],
                condition=models.Q(deleted_at__isnull=True),
                name="site_metric_live_period",
            )
        ]

    def __str__(self) -> str:
        return f"{self.site_id} {self.reporting_year}-{self.reporting_month}"
