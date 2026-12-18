"""Intensity over HTTP: the reads (O1, O2, O5), the org operating figures (O3, O4) and a site's
monthly operating figures, with permissions, dry runs and messages."""

from collections.abc import Callable
from decimal import Decimal
from typing import Any

import pytest
from django.test import Client

from audit.models import AuditLog
from intensity.models import OrgIntensityMetric, SiteOperationalMetric
from orgs.models import FeatureAccess, Organization
from sites.models import Site
from tenancy.scope import Scope, scoped
from tests.conftest import post_json
from tests.factories import (
    assign_sites,
    make_entry,
    make_org,
    make_org_metric,
    make_site,
    make_site_metric,
    make_user,
    org_scope,
)

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
ORG = "/api/v1/intensity/org"
CALC = "/api/v1/intensity/calculate"
ORG_METRICS = "/api/v1/intensity/org-metrics"
SITE_METRICS = "/api/v1/intensity/site-metrics"
CREATE_ORG = "/api/v1/intensity/create_org_metrics"
UPDATE_ORG = "/api/v1/intensity/update_org_metrics"
CREATE_SITE = "/api/v1/intensity/create_site_metrics"
UPDATE_SITE = "/api/v1/intensity/update_site_metrics"
DELETE_SITE = "/api/v1/intensity/delete_site_metrics"
ADMIN_ONLY = "Forbidden: Only org_admin can view intensity metrics"


@pytest.fixture
def org() -> Organization:
    return make_org()


@pytest.fixture
def admin(signed_in: SignIn, org: Organization) -> Client:
    return signed_in(make_user(org, role="org_admin"))


def turn_off(org: Organization, key: str) -> None:
    with scoped(org_scope(org)):
        FeatureAccess.objects.create(org=org, feature_key=key, state="hidden")


def platform_rows(model: Any, **filters: Any) -> list[Any]:
    with scoped(Scope(kind="platform")):
        return list(model.objects.filter(**filters))


def audits(object_type: str) -> list[AuditLog]:
    with scoped(Scope(kind="platform")):
        return list(AuditLog.objects.filter(object_type=object_type).order_by("action_at", "id"))


# GET /intensity/org (O2)


def test_org_intensity_for_a_financial_year(org: Organization, admin: Client) -> None:
    site = make_site(org)
    make_entry(org, site, question_code="Q1", scope="1", year=2026, month=3, emission=Decimal(50))
    make_org_metric(org, reporting_year=2025, revenue=Decimal(20), revenue_currency="INR")

    body = admin.get(ORG, {"year": 2026}).json()

    assert body["startDate"] == "2025-04-01"
    assert body["endDate"] == "2026-03-31"
    assert body["financialYear"] is True
    assert body["scope3Methodology"] == "GHG Protocol"
    assert body["wasteMethodology"] == "waste_type_specific_method"
    assert len(body["metrics"]) == 26
    first = body["metrics"][0]
    assert first["metricName"] == "GHG per Revenue (Scope 1 + Scope 2)"
    assert Decimal(first["value"]) == Decimal("2.5")
    assert first["unit"] == "tCO₂e/INR"
    assert first["hasData"] is True
    assert list(body["groupedMetrics"]) == ["GHG"]
    # S12 per revenue and Scope 3 (GHG Protocol, 0 without rows) per revenue.
    assert body["summary"]["metricsWithData"] == 2
    assert body["summary"]["totalMetrics"] == 26


def test_org_intensity_honours_myear_and_the_scope3_choice(
    org: Organization, admin: Client
) -> None:
    body = admin.get(ORG, {"year": "2025", "myear": "cy", "scope3Methodology": "DEFRA"}).json()

    assert body["startDate"] == "2025-01-01"
    assert body["financialYear"] is False
    assert body["scope3Methodology"] == "DEFRA"
    assert body["metrics"][5]["metricName"] == "GHG per Revenue (Scope 3 - DEFRA)"


def test_an_org_set_to_one_method_always_gets_it(signed_in: SignIn) -> None:
    org = make_org(scope_3_selection="ghg_protocol")
    client = signed_in(make_user(org, role="org_admin"))

    body = client.get(ORG, {"scope3Methodology": "DEFRA"}).json()

    assert body["scope3Methodology"] == "GHG Protocol"


@pytest.mark.parametrize("role", ["owner", "manager", "user"])
def test_only_the_org_admin_reads_intensity(
    signed_in: SignIn, org: Organization, role: str
) -> None:
    client = signed_in(make_user(org, role=role))

    response = client.get(ORG)

    assert response.status_code == 403
    assert response.json()["detail"] == ADMIN_ONLY


def test_the_feature_gate_comes_before_the_role(signed_in: SignIn, org: Organization) -> None:
    turn_off(org, "ghg.intensity")
    client = signed_in(make_user(org, role="manager"))

    response = client.get(ORG)

    assert response.status_code == 403
    assert response.json()["detail"] == "Feature unavailable"


def test_staff_and_strangers_are_refused(signed_in: SignIn, api: Client) -> None:
    assert api.get(ORG).status_code == 401
    staff = signed_in(make_user(None, platform_role="super_admin"))
    assert staff.get(ORG).status_code == 403


# GET /intensity/calculate (O1)


@pytest.mark.parametrize(
    ("query", "message"),
    [
        ({"start": "2025-01-01"}, "Missing required parameters: start, end"),
        (
            {"start": "2025-01-01", "end": "soon"},
            "Invalid date format. Use YYYY-MM-DD for start and end",
        ),
        ({"start": "2025-02-01", "end": "2025-01-31"}, "Start date must be before end date"),
    ],
)
def test_calculate_keeps_its_messages_with_400(
    admin: Client, query: dict[str, str], message: str
) -> None:
    response = admin.get(CALC, query)

    assert response.status_code == 400
    assert response.json()["detail"] == message


def test_calculate_uses_the_months_and_always_ghg_protocol(signed_in: SignIn) -> None:
    org = make_org(scope_3_selection="defra")
    client = signed_in(make_user(org, role="org_admin"))
    site = make_site(org)
    make_entry(org, site, question_code="Q1", scope="1", year=2025, month=4, emission=Decimal(9))
    make_org_metric(org, revenue=Decimal(3))

    body = client.get(CALC, {"start": "2025-04-15", "end": "2025-04-15"}).json()

    assert body["scope3Methodology"] == "GHG Protocol"
    assert Decimal(body["metrics"][0]["value"]) == Decimal(3)


def test_calculate_is_org_admin_only(signed_in: SignIn, org: Organization) -> None:
    client = signed_in(make_user(org, role="owner"))

    response = client.get(CALC, {"start": "2025-01-01", "end": "2025-12-31"})

    assert response.status_code == 403
    assert response.json()["detail"] == ADMIN_ONLY


# GET /intensity/org-metrics (O5)


def test_org_metrics_returns_the_newest_row_or_null(signed_in: SignIn, org: Organization) -> None:
    client = signed_in(make_user(org, role="manager"))
    make_org_metric(org, revenue=Decimal(1))
    newest = make_org_metric(org, revenue=Decimal(2))

    found = client.get(ORG_METRICS, {"year": 2025, "month": 4}).json()
    missing = client.get(ORG_METRICS, {"year": 2025, "month": 1}).json()

    assert found["metric"]["id"] == str(newest.pk)
    assert Decimal(found["metric"]["revenue"]) == Decimal(2)
    assert missing == {"metric": None}


def test_org_metrics_is_not_for_plain_users(signed_in: SignIn, org: Organization) -> None:
    client = signed_in(make_user(org, role="user"))

    assert client.get(ORG_METRICS, {"year": 2025, "month": 4}).status_code == 403


def test_org_metrics_reads_only_the_callers_org(signed_in: SignIn, org: Organization) -> None:
    make_org_metric(make_org(), revenue=Decimal(5))
    client = signed_in(make_user(org, role="org_admin"))

    assert client.get(ORG_METRICS, {"year": 2025, "month": 4}).json() == {"metric": None}


# intensity.create_org_metrics (O3)


def payload(org: Organization, **over: Any) -> dict[str, Any]:
    return {
        "orgId": str(org.pk),
        "reportingYear": 2025,
        "reportingMonth": 4,
        "revenue": 500,
        "revenueCurrency": "USD",
        "employeeCount": 250,
        "productionUnit": "Unit",
        **over,
    }


def test_create_saves_a_row_and_audits(org: Organization, admin: Client) -> None:
    response = post_json(admin, CREATE_ORG, payload(org, turnover=450.5))

    assert response.status_code == 200
    result = response.json()["result"]
    assert result["updated"] is False
    [row] = platform_rows(OrgIntensityMetric)
    assert str(row.pk) == result["id"]
    assert (row.revenue, row.turnover, row.employee_count) == (Decimal(500), Decimal("450.5"), 250)
    assert row.ppp_adjusted_revenue is None
    [audit] = audits("org_intensity_metrics")
    assert audit.action == "create"
    assert audit.module == "operational_metrics"
    assert audit.summary == "Created organization operational metrics · Apr 2025"


def test_create_dry_run_saves_nothing(org: Organization, admin: Client) -> None:
    response = post_json(admin, f"{CREATE_ORG}?dryRun=true", payload(org))

    assert response.json() == {"dryRun": True, "result": {"id": None, "updated": False}}
    assert platform_rows(OrgIntensityMetric) == []


def test_a_second_create_updates_the_given_fields(org: Organization, admin: Client) -> None:
    first = post_json(admin, CREATE_ORG, payload(org, turnover=10)).json()["result"]

    again = post_json(admin, CREATE_ORG, payload(org, revenue=600, employeeCount=None))
    assert again.status_code == 422  # null is refused, even on the second save
    again = post_json(
        admin,
        CREATE_ORG,
        {"orgId": str(org.pk), "reportingYear": 2025, "reportingMonth": 4, "revenue": 600},
    ).json()["result"]

    assert again == {"id": first["id"], "updated": True}
    [row] = platform_rows(OrgIntensityMetric)
    assert (row.revenue, row.turnover, row.employee_count) == (Decimal(600), Decimal(10), 250)


@pytest.mark.parametrize(
    "over",
    [
        {"revenue": None},
        {"revenue": "500"},
        {"revenue": -1},
        {"employeeCount": 2.5},
        {"reportingMonth": 2},
        {"reportingYear": 1999},
        {"revenueCurrency": "DOLLARSPLUS"},
        {"revenue": True},
    ],
)
def test_create_refuses_invalid_data(
    org: Organization, admin: Client, over: dict[str, Any]
) -> None:
    response = post_json(admin, CREATE_ORG, payload(org, **over))

    assert response.status_code == 422
    assert {e["message"] for e in response.json()["errors"]} == {"Invalid operational data"}


def test_create_for_another_org_is_unauthorized(admin: Client) -> None:
    response = post_json(admin, CREATE_ORG, payload(make_org()))

    assert response.status_code == 403
    assert response.json()["detail"] == "Unauthorized"


def test_any_org_user_may_save_but_the_feature_must_be_on(
    signed_in: SignIn, org: Organization
) -> None:
    # E13, kept: no role check on the write.
    client = signed_in(make_user(org, role="user"))
    assert post_json(client, CREATE_ORG, payload(org)).status_code == 200

    turn_off(org, "ghg.intensity")
    refused = post_json(client, CREATE_ORG, payload(org))
    assert refused.status_code == 403
    assert refused.json()["detail"] == "Feature unavailable"


# intensity.update_org_metrics (O4)


def test_update_sets_given_fields_and_null_clears(org: Organization, admin: Client) -> None:
    row = make_org_metric(org, revenue=Decimal(5), turnover=Decimal(7), employee_count=3)

    response = post_json(admin, UPDATE_ORG, {"id": str(row.pk), "revenue": -2, "turnover": None})

    assert response.json()["result"] == {"id": str(row.pk), "updated": True}
    [saved] = platform_rows(OrgIntensityMetric)
    assert (saved.revenue, saved.turnover, saved.employee_count) == (Decimal(-2), None, 3)
    [audit] = audits("org_intensity_metrics")
    assert audit.changed_fields == ["revenue", "turnover"]


def test_update_without_id_or_of_another_org(org: Organization, admin: Client) -> None:
    other = make_org_metric(make_org())

    missing = post_json(admin, UPDATE_ORG, {"revenue": 1})
    foreign = post_json(admin, UPDATE_ORG, {"id": str(other.pk), "revenue": 1})

    assert (missing.status_code, missing.json()["detail"]) == (400, "ID is required")
    assert (foreign.status_code, foreign.json()["detail"]) == (403, "Unauthorized")
    assert platform_rows(OrgIntensityMetric, pk=other.pk)[0].revenue is None


def test_update_dry_run_changes_nothing(org: Organization, admin: Client) -> None:
    row = make_org_metric(org, revenue=Decimal(5))

    response = post_json(admin, f"{UPDATE_ORG}?dryRun=true", {"id": str(row.pk), "revenue": 9})

    assert response.json()["dryRun"] is True
    assert platform_rows(OrgIntensityMetric)[0].revenue == Decimal(5)
    assert audits("org_intensity_metrics") == []


# A site's monthly operating figures


@pytest.fixture
def site(org: Organization) -> Site:
    return make_site(org)


def site_payload(site: Site, **over: Any) -> dict[str, Any]:
    return {"siteId": str(site.pk), "reportingYear": 2025, "reportingMonth": 5, **over}


def test_create_site_metrics_defaults_the_currency(
    signed_in: SignIn, org: Organization, site: Site
) -> None:
    user = make_user(org, role="user")
    assign_sites(user, site)
    client = signed_in(user)

    response = post_json(client, CREATE_SITE, site_payload(site, revenue=12.345, employeeCount=9))

    assert response.status_code == 200
    [row] = platform_rows(SiteOperationalMetric)
    assert (row.revenue, row.revenue_currency, row.employee_count) == (Decimal("12.35"), "USD", 9)
    assert row.created_by == user.pk
    [audit] = audits("site_operational_metrics")
    assert audit.summary == f"Created operational metrics · {site.name} · May 2025"
    assert audit.site_id == site.pk


def test_create_site_metrics_rules(signed_in: SignIn, org: Organization, site: Site) -> None:
    admin_client = signed_in(make_user(org, role="org_admin"))
    post_json(admin_client, CREATE_SITE, site_payload(site))

    duplicate = post_json(admin_client, CREATE_SITE, site_payload(site))
    missing = post_json(admin_client, CREATE_SITE, site_payload(site, reportingMonth=13))
    unknown = post_json(admin_client, CREATE_SITE, site_payload(make_site(make_org())))

    assert duplicate.status_code == 409
    assert duplicate.json()["detail"] == (
        "Operational metrics already exist for this site for 2025-5"
    )
    assert missing.status_code == 400
    assert missing.json()["detail"] == (
        "Missing or invalid site_id, reporting_year or reporting_month"
    )
    assert (unknown.status_code, unknown.json()["detail"]) == (404, "Site not found")


def test_a_user_needs_the_site(signed_in: SignIn, org: Organization, site: Site) -> None:
    client = signed_in(make_user(org, role="manager"))

    response = post_json(client, CREATE_SITE, site_payload(site))

    assert response.status_code == 403
    assert response.json()["detail"] == "You do not have access to this site."


def test_create_site_metrics_dry_run(admin: Client, site: Site) -> None:
    response = post_json(admin, f"{CREATE_SITE}?dryRun=true", site_payload(site))

    assert response.json() == {"dryRun": True, "result": {"id": None}}
    assert platform_rows(SiteOperationalMetric) == []


def test_update_and_delete_site_metrics(admin: Client, site: Site) -> None:
    row = make_site_metric(site, revenue=Decimal(1), revenue_currency="INR")

    updated = post_json(admin, UPDATE_SITE, {"id": str(row.pk), "revenue": 2})
    assert updated.status_code == 200
    [saved] = platform_rows(SiteOperationalMetric)
    assert (saved.revenue, saved.revenue_currency) == (Decimal(2), "INR")

    deleted = post_json(admin, DELETE_SITE, {"id": str(row.pk)})
    assert deleted.status_code == 200
    assert platform_rows(SiteOperationalMetric)[0].deleted_at is not None
    gone = post_json(admin, UPDATE_SITE, {"id": str(row.pk), "revenue": 3})
    assert (gone.status_code, gone.json()["detail"]) == (404, "Operational metrics not found")
    # The month is free again.
    again = post_json(admin, CREATE_SITE, site_payload(site, reportingMonth=4))
    assert again.status_code == 200

    summaries = [a.summary for a in audits("site_operational_metrics")]
    assert summaries[:2] == [
        f"Updated operational metrics · {site.name} · Apr 2025 · 1 field",
        f"Deleted operational metrics · {site.name} · Apr 2025",
    ]


def test_another_orgs_site_metrics_are_not_found(admin: Client) -> None:
    row = make_site_metric(make_site(make_org()), revenue=Decimal(1))

    for url in (UPDATE_SITE, DELETE_SITE):
        response = post_json(admin, url, {"id": str(row.pk), "revenue": 5})
        assert response.status_code == 404
    assert platform_rows(SiteOperationalMetric)[0].revenue == Decimal(1)


def test_missing_id_messages(admin: Client) -> None:
    assert post_json(admin, UPDATE_SITE, {}).json()["detail"] == "Missing required field: id"
    assert post_json(admin, DELETE_SITE, {}).json()["detail"] == "Missing required parameter: id"


def test_site_metrics_list(signed_in: SignIn, org: Organization, site: Site) -> None:
    for year, month in ((2024, 12), (2025, 2), (2025, 1)):
        make_site_metric(site, reporting_year=year, reporting_month=month)
    make_site_metric(site, reporting_month=3, deleted_at="2025-03-02T00:00Z")
    admin_client = signed_in(make_user(org, role="org_admin"))

    def months(**query: Any) -> list[tuple[int, int]]:
        body = admin_client.get(SITE_METRICS, {"siteId": str(site.pk), **query}).json()
        return [(i["reportingYear"], i["reportingMonth"]) for i in body["items"]]

    assert months() == [(2025, 2), (2025, 1), (2024, 12)]
    assert months(year=2025) == [(2025, 1), (2025, 2)]
    assert months(year=2025, month=2) == [(2025, 2)]

    stranger = signed_in(make_user(org, role="user"))
    response = stranger.get(SITE_METRICS, {"siteId": str(site.pk)})
    assert (response.status_code, response.json()["detail"]) == (404, "Site not found")


# Verify a site's month (today's PATCH /api/operational-metrics/update)

VERIFY_SITE = "/api/v1/intensity/verify_site_metrics"


def test_the_org_admin_verifies_a_month(org: Organization, admin: Client, site: Site) -> None:
    metric = make_site_metric(site)

    response = post_json(admin, VERIFY_SITE, {"id": str(metric.pk)})

    assert response.status_code == 200, response.content
    [row] = platform_rows(SiteOperationalMetric, pk=metric.pk)
    assert row.verified is True
    assert row.verified_by is not None
    assert row.verified_at is not None
    [audit] = [a for a in audits("site_operational_metrics") if a.action == "verify"]
    assert audit.summary == f"Verified operational metrics · {site.name} · Apr 2025"
    listed = admin.get(SITE_METRICS, {"siteId": str(site.pk)}).json()["items"]
    assert listed[0]["verified"] is True


def test_only_the_org_admin_verifies(signed_in: SignIn, org: Organization, site: Site) -> None:
    metric = make_site_metric(site)
    manager = signed_in(make_user(org, role="manager"))

    response = post_json(manager, VERIFY_SITE, {"id": str(metric.pk)})

    assert response.status_code == 403
    assert response.json()["detail"] == "Only an org admin can verify operational metrics."
    assert platform_rows(SiteOperationalMetric, pk=metric.pk)[0].verified is False


def test_verify_messages(admin: Client) -> None:
    other = make_site_metric(make_site(make_org()))

    missing = post_json(admin, VERIFY_SITE, {})
    foreign = post_json(admin, VERIFY_SITE, {"id": str(other.pk)})

    assert (missing.status_code, missing.json()["detail"]) == (400, "Missing required field: id")
    assert (foreign.status_code, foreign.json()["detail"]) == (
        404,
        "Operational metrics not found",
    )


def test_verify_dry_run_changes_nothing(admin: Client, site: Site) -> None:
    metric = make_site_metric(site)

    response = post_json(admin, f"{VERIFY_SITE}?dryRun=true", {"id": str(metric.pk)})

    assert response.json()["dryRun"] is True
    assert platform_rows(SiteOperationalMetric, pk=metric.pk)[0].verified is False


# GET /intensity/site (O6, on the GHG dashboard)

SITE = "/api/v1/intensity/site"


def test_site_intensity_divides_by_the_sites_months(
    org: Organization, admin: Client, site: Site
) -> None:
    make_entry(org, site, question_code="Q1", scope="1", year=2025, month=5, emission=Decimal(66))
    make_entry(org, make_site(org), scope="1", year=2025, month=5, emission=Decimal(1000))
    for month, revenue in ((4, 10), (5, 12), (6, 8)):
        make_site_metric(site, reporting_month=month, revenue=Decimal(revenue))

    body = admin.get(SITE, {"siteId": str(site.pk), "year": "2025"}).json()

    assert (body["startDate"], body["endDate"]) == ("2025-04-01", "2026-03-31")
    assert body["financialYear"] is True
    assert body["scope3Methodology"] == "GHG Protocol"
    per_revenue = next(
        m for m in body["metrics"] if m["metricName"] == "GHG per Revenue (Scope 1 + Scope 2)"
    )
    assert Decimal(per_revenue["value"]) == Decimal("2.2")


def test_site_intensity_for_a_calendar_year(admin: Client, site: Site) -> None:
    body = admin.get(SITE, {"siteId": str(site.pk), "year": "2025", "yearType": "CY"}).json()

    assert (body["startDate"], body["endDate"]) == ("2025-01-01", "2025-12-31")
    assert body["financialYear"] is False


def test_site_intensity_needs_a_reachable_live_site(
    signed_in: SignIn, org: Organization, site: Site
) -> None:
    unassigned = signed_in(make_user(org, role="user")).get(SITE, {"siteId": str(site.pk)})
    locked = make_site(org, status="locked")
    hidden = signed_in(make_user(org, role="org_admin")).get(SITE, {"siteId": str(locked.pk)})

    for response in (unassigned, hidden):
        assert (response.status_code, response.json()["detail"]) == (404, "Site not found")


def test_site_intensity_is_gated_like_the_dashboard(
    org: Organization, admin: Client, site: Site
) -> None:
    turn_off(org, "dashboards.ghg")

    response = admin.get(SITE, {"siteId": str(site.pk)})

    assert (response.status_code, response.json()["detail"]) == (403, "Feature unavailable")


def test_site_intensity_over_the_dashboards_timeframe(admin: Client, site: Site) -> None:
    window = {"fromYear": "2025", "fromMonth": "2", "toYear": "2025", "toMonth": "7"}

    body = admin.get(SITE, {"siteId": str(site.pk), **window}).json()
    backwards = admin.get(SITE, {"siteId": str(site.pk), **window, "fromYear": "2026"})

    assert (body["startDate"], body["endDate"]) == ("2025-02-01", "2025-07-31")
    assert body["financialYear"] is False
    assert backwards.status_code == 400
