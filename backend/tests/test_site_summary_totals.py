"""The site list's GHG figures on the totals engine (sites.md "Scope emission"; A9, A10; ADR 0019).

The list now gives the dashboard's numbers: Q19 is in no scope and "3-ghg" is GHG Protocol
Scope 3 by the lowest-method rule. Completion still counts distinct questions with a counted row.
"""

from collections.abc import Callable
from decimal import Decimal

import pytest
from django.test import Client

from ghg.models import Entry
from ghg.site_summary import SiteSummary, site_summaries
from orgs.models import Organization
from sites.models import Site
from tenancy.scope import scoped
from tests.factories import make_org, make_site, make_user, org_scope
from tests.totals_factories import c_row, q_row

pytestmark = pytest.mark.django_db

D = Decimal
LIST = "/api/v1/sites/list"


def summary(org: Organization, site: Site) -> SiteSummary:
    with scoped(org_scope(org)):
        return site_summaries(org, [site.pk], 1, 2025)[site.pk]


def set_status(org: Organization, entry: Entry, status: str) -> None:
    with scoped(org_scope(org)):
        Entry.objects.filter(pk=entry.pk).update(approval_status=status)


def set_site(org: Organization, site: Site, status: str) -> None:
    with scoped(org_scope(org)):
        Site.objects.filter(pk=site.pk).update(status=status)


def test_q19_counts_as_answered_but_leaves_scope_2() -> None:
    org = make_org()
    site = make_site(org)
    q_row(org, site, "Q4", "3")
    q_row(org, site, "Q19", "5")

    s = summary(org, site)

    assert s.answered["2"] == 2
    assert s.emission["2"] == D(3)


def test_ghg_protocol_takes_the_lowest_method_and_counts_categories() -> None:
    org = make_org()
    site = make_site(org)
    c_row(org, site, "C1", "average_data_method", "8")
    c_row(org, site, "C1", "spend_based_method", "5")
    c_row(org, site, "C6", "distance_based_method", "2")
    c_row(org, site, "C7", ..., None)
    q_row(org, site, "Q9", "4")

    s = summary(org, site)

    assert s.answered == {"1": 0, "2": 0, "3": 1, "3-ghg": 3}
    assert s.emission == {"1": 0, "2": 0, "3": D(4), "3-ghg": D(7)}


def test_another_month_is_not_in_the_list() -> None:
    org = make_org()
    site = make_site(org)
    c_row(org, site, "C1", "a", "8", month=2)
    q_row(org, site, "Q1", "1", year=2024)

    s = summary(org, site)

    assert s.answered == dict.fromkeys(("1", "2", "3", "3-ghg"), 0)
    assert s.emission == dict.fromkeys(("1", "2", "3", "3-ghg"), 0)


def test_with_maker_checker_a_row_counts_once_approved_and_stops_when_rejected() -> None:
    org = make_org(maker_checker_enabled=True)
    site = make_site(org)
    q = q_row(org, site, "Q1", "2", approval_status="review")
    c = c_row(org, site, "C1", "a", "6", approval_status="review")

    before = summary(org, site)
    set_status(org, q, "approved")
    set_status(org, c, "approved")
    approved = summary(org, site)
    set_status(org, c, "rejected")
    rejected = summary(org, site)

    assert (before.answered["1"], before.answered["3-ghg"]) == (0, 0)
    assert (before.emission["1"], before.emission["3-ghg"]) == (D(0), D(0))
    assert (approved.answered["1"], approved.answered["3-ghg"]) == (1, 1)
    assert (approved.emission["1"], approved.emission["3-ghg"]) == (D(2), D(6))
    assert (rejected.answered["3-ghg"], rejected.emission["3-ghg"]) == (0, D(0))


def test_without_maker_checker_rows_in_review_count() -> None:
    org = make_org(maker_checker_enabled=False)
    site = make_site(org)
    q_row(org, site, "Q1", "2", approval_status="review")
    c_row(org, site, "C1", "a", "6", approval_status="rejected")

    s = summary(org, site)

    assert (s.emission["1"], s.emission["3-ghg"]) == (D(2), D(6))


def test_locking_a_site_hides_its_rows_until_unlocked() -> None:
    org = make_org()
    site = make_site(org)
    q_row(org, site, "Q1", "2")
    c_row(org, site, "C1", "a", "6")

    set_site(org, site, "locked")
    locked = summary(org, site)
    set_site(org, site, "live")
    unlocked = summary(org, site)

    assert locked.emission == dict.fromkeys(("1", "2", "3", "3-ghg"), 0)
    assert locked.answered["3-ghg"] == 0
    assert (unlocked.emission["1"], unlocked.emission["3-ghg"]) == (D(2), D(6))


def test_the_list_shows_the_engines_figures(signed_in: Callable[..., Client]) -> None:
    org = make_org()
    site = make_site(org)
    q_row(org, site, "Q4", "1.5")
    q_row(org, site, "Q19", "9")
    c_row(org, site, "C1", "a", "0.25")
    c_row(org, site, "C1", "b", "0.5")

    body = signed_in(make_user(org, role="org_admin")).get(f"{LIST}?month=1&year=2025").json()

    [row] = body["items"]
    assert row["emission"] == {"1": "0", "2": "1.5", "3": "0", "3-ghg": "0.25"}
    assert row["completion"]["2"] == {"answered": 2, "total": 3}
    assert row["completion"]["3-ghg"] == {"answered": 1, "total": 15}
