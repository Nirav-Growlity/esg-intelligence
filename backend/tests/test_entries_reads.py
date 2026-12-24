"""Entry reads (entries.md E1, E9, E10, E11) with the site-assignment check S30 adds."""

from collections.abc import Callable
from dataclasses import replace
from decimal import Decimal
from typing import Any

import pytest
from django.test import Client

from accounts.models import User
from audit.writer import record
from ghg.models import Entry
from orgs.models import FeatureAccess, Organization
from sites.models import Site, SiteStatus
from tenancy.scope import scoped
from tests.factories import assign_sites, make_entry, make_org, make_site, make_user, org_scope

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
ENTRIES = "/api/v1/ghg/entries"
QUESTIONS = "/api/v1/ghg/questions"
REVISIONS = "/api/v1/ghg/revisions"


@pytest.fixture
def org() -> Organization:
    return make_org(maker_checker_enabled=True)


@pytest.fixture
def site(org: Organization) -> Site:
    return make_site(org)


@pytest.fixture
def admin(org: Organization) -> User:
    return make_user(org, role="org_admin")


@pytest.fixture
def client(signed_in: SignIn, admin: User) -> Client:
    return signed_in(admin)


def entries_url(site: Site, code: str = "Q2", month: Any = 1, year: Any = 2025) -> str:
    return f"{ENTRIES}?siteId={site.pk}&questionCode={code}&month={month}&year={year}"


def audit(org: Organization, entry: Entry, action: str, **over: Any) -> None:
    scope = org_scope(org)
    if impersonator := over.pop("impersonator", None):
        scope = replace(scope, impersonator_id=impersonator)
    with scoped(scope):
        record(
            action=action,
            module="ghg",
            object_type="entries",
            object_id=entry.pk,
            before=over.get("before"),
            after=over.get("after", {"consumption": "40"}),
            site_id=entry.site_id,
            ques_code=entry.question_code,
        )


def test_the_grid_lists_live_entries_newest_first_without_skips(
    client: Client, org: Organization, site: Site
) -> None:
    older = make_entry(org, site, approval_status="review")
    newer = make_entry(org, site)
    make_entry(org, site, info={"status": "skipped"}, emission=None)
    make_entry(org, site, deleted_at="2025-02-01T00:00:00Z")
    make_entry(org, site, month=2)
    make_entry(org, site, question_code="Q1")
    response = client.get(entries_url(site, month="january"))
    assert response.status_code == 200, response.content
    items = response.json()["items"]
    assert [i["id"] for i in items] == [str(newer.pk), str(older.pk)]
    assert items[1]["approvalStatus"] == "review"
    assert items[0]["info"]["emissionFactor"] == 2.1
    assert items[0]["emission"] == "0.084"


def test_the_grid_hides_the_status_while_maker_checker_is_off(signed_in: SignIn) -> None:
    org = make_org()
    site = make_site(org)
    make_entry(org, site, approval_status="review")
    client = signed_in(make_user(org, role="org_admin"))
    [item] = client.get(entries_url(site)).json()["items"]
    assert item["approvalStatus"] is None


def test_the_grid_checks_feature_site_and_assignment(
    signed_in: SignIn, org: Organization, site: Site
) -> None:
    manager = make_user(org, role="manager")
    response = signed_in(manager).get(entries_url(site))
    assert response.status_code == 403
    assert response.json()["detail"] == "You do not have access to this site."
    other = make_site(make_org())
    assert signed_in(make_user(org, role="org_admin")).get(entries_url(other)).status_code == 404
    with scoped(org_scope(org)):
        FeatureAccess.objects.create(org=org, feature_key="ghg.scope1", state="disabled")
    assert signed_in(make_user(org, role="org_admin")).get(entries_url(site)).status_code == 403


def test_a_locked_sites_entries_are_invisible(
    client: Client, org: Organization, site: Site
) -> None:
    make_entry(org, site)
    with scoped(org_scope(org)):
        Site.objects.filter(pk=site.pk).update(status=SiteStatus.LOCKED)
    assert client.get(entries_url(site)).status_code == 404


def test_filled_months_name_the_months_that_hold_entries(
    client: Client, signed_in: SignIn, org: Organization, site: Site
) -> None:
    make_entry(org, site, month=3)
    make_entry(org, site, month=3)
    make_entry(org, site, month=5, approval_status="review")
    make_entry(org, site, month=6, info={"status": "skipped"}, emission=None)
    make_entry(org, site, month=7, deleted_at="2025-08-01T00:00:00Z")
    make_entry(org, site, month=8, question_code="Q1")
    make_entry(org, site, month=9, year=2024)
    far = make_site(org)
    make_entry(org, far, month=4)
    make_entry(make_org(), month=1)
    url = f"{ENTRIES}/months?questionCode=q2&year=2025"

    def months(at: Client) -> list[tuple[str, int]]:
        response = at.get(url)
        assert response.status_code == 200, response.content
        return [(i["siteId"], i["month"]) for i in response.json()["items"]]

    here, there = str(site.pk), str(far.pk)
    assert sorted(months(client)) == sorted([(here, 3), (here, 5), (there, 4)])

    manager = make_user(org, role="manager")
    assign_sites(manager, site)
    assert months(signed_in(manager)) == [(here, 3), (here, 5)]

    with scoped(org_scope(org)):
        FeatureAccess.objects.create(org=org, feature_key="ghg.scope1", state="disabled")
    assert client.get(url).status_code == 403


def test_scope_questions_mark_filled_and_count_progress(
    client: Client, org: Organization, site: Site
) -> None:
    make_entry(org, site, question_code="Q1", emission=Decimal("1"))
    make_entry(org, site, question_code="Q2", info={"status": "skipped"}, emission=None)
    make_entry(org, site, question_code="Q3", month=2)
    url = f"{QUESTIONS}?scope=1&siteId={site.pk}&year=2025&month=1"
    response = client.get(url)
    assert response.status_code == 200, response.content
    body = response.json()
    assert [(q["code"], q["filled"]) for q in body["questions"]] == [
        ("Q1", True),
        ("Q2", False),
        ("Q3", False),
    ]
    # A skip counts as attempted in the progress bar, not in the filled marker (quirk 13).
    assert body["progress"] == {"answered": 2, "total": 3}


def test_scope_questions_refusals(signed_in: SignIn, org: Organization, site: Site) -> None:
    admin = signed_in(make_user(org, role="org_admin"))
    missing = admin.get(f"{QUESTIONS}?scope=1&siteId={site.pk}&year=2025")
    assert missing.status_code == 400
    assert missing.json()["detail"] == "Missing required parameters: siteId, year, month"
    unknown = admin.get(f"{QUESTIONS}?scope=4&siteId={site.pk}&year=2025&month=1")
    assert unknown.status_code == 403
    manager = make_user(org, role="manager")
    denied = signed_in(manager).get(f"{QUESTIONS}?scope=1&siteId={site.pk}&year=2025&month=1")
    assert denied.status_code == 403
    assign_sites(manager, site)
    allowed = signed_in(manager).get(f"{QUESTIONS}?scope=1&siteId={site.pk}&year=2025&month=1")
    assert allowed.status_code == 200


def test_entry_history_lists_todays_actions_newest_first(
    client: Client, admin: User, org: Organization, site: Site
) -> None:
    entry = make_entry(org, site)
    audit(org, entry, "insert")
    audit(org, entry, "update", before={"consumption": "40"}, after={"consumption": "50"})
    audit(org, entry, "skip")
    audit(org, entry, "update", after={"consumption": "60"}, before={}, impersonator=admin.pk)
    response = client.get(f"/api/v1/ghg/entries/{entry.pk}/revisions?questionCode=Q2")
    assert response.status_code == 200, response.content
    body = response.json()
    assert body["total"] == 2
    assert [r["action"] for r in body["revisions"]] == ["update", "insert"]
    assert body["revisions"][0]["changedFields"] == ["consumption"]
    assert body["revisions"][0]["before"] == {"consumption": "40"}


def test_entry_history_refusals(signed_in: SignIn, org: Organization, site: Site) -> None:
    entry = make_entry(org, site)
    admin = signed_in(make_user(org, role="org_admin"))
    assert admin.get("/api/v1/ghg/entries/abc/revisions").json()["detail"] == "Invalid entry ID"
    gone = make_entry(org, site, deleted_at="2025-02-01T00:00:00Z")
    assert admin.get(f"/api/v1/ghg/entries/{gone.pk}/revisions").status_code == 404
    manager = signed_in(make_user(org, role="manager"))
    assert manager.get(f"/api/v1/ghg/entries/{entry.pk}/revisions").status_code == 403


def test_question_history_pages_by_twenty_and_drops_deleted_entries(
    client: Client, org: Organization, site: Site
) -> None:
    live = make_entry(org, site)
    gone = make_entry(org, site, deleted_at="2025-02-01T00:00:00Z")
    for n in range(21):
        audit(org, live, "update", before={"n": n}, after={"n": n + 1})
    audit(org, gone, "insert")
    url = f"{REVISIONS}?questionCode=Q2&month=1&year=2025&siteId={site.pk}"
    first = client.get(url).json()
    assert (first["total"], first["page"], first["limit"], len(first["revisions"])) == (
        21,
        1,
        20,
        20,
    )
    second = client.get(f"{url}&page=2").json()
    assert len(second["revisions"]) == 1
    empty = client.get(f"{REVISIONS}?questionCode=Q2&month=3&year=2025&siteId={site.pk}").json()
    assert empty == {"revisions": [], "total": 0, "page": 1, "limit": 20}
    missing = client.get(f"{REVISIONS}?questionCode=Q2&month=1&year=2025")
    assert missing.json()["detail"] == "Missing required parameters"


def test_the_grid_matches_the_code_in_any_case_as_mysql_does(
    client: Client, org: Organization, site: Site
) -> None:
    entry = make_entry(org, site)
    response = client.get(entries_url(site, code="q2"))
    assert response.status_code == 200, response.content
    assert [i["id"] for i in response.json()["items"]] == [str(entry.pk)]
