"""The maker-checker switch's data effects (approvals.md "Maker-checker switch"), ported from
maker-checker.db.test.ts:1565-1729, and the one counted rule every total reads."""

from typing import Any

import pytest
from django.db import transaction
from django.utils import timezone
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from accounts.models import User
from approvals.maker_checker import count_in_review, set_maker_checker
from ghg.models import Entry
from ghg.totals.rows import counted_entries
from operations.core import OperationError
from orgs.models import Organization
from sites.models import Site
from tenancy.scope import scoped
from tests.approvals_ghg_factories import audit_rows, flag, protocol_entry, reload
from tests.factories import make_entry, make_org, make_site, make_user, org_scope

pytestmark = pytest.mark.django_db

IN_REVIEW = (
    "Maker-Checker cannot be turned off while {n} entries are waiting for review"
    " (GHG: {n}, ESG: 0). Approve or reject them first."
)


@pytest.fixture
def org() -> Organization:
    return make_org(maker_checker_enabled=True)


@pytest.fixture
def site(org: Organization) -> Site:
    return make_site(org, name="Pune Plant")


@pytest.fixture
def actor(org: Organization) -> User:
    return make_user(org, platform_role="super_admin")


def switch(org: Organization, enabled: bool, actor: User) -> bool:
    with transaction.atomic(), scoped(org_scope(org, actor)):
        return set_maker_checker(org, enabled, actor.pk)


def deleted(org: Organization, entry: Entry) -> bool:
    return reload(org, entry).deleted_at is not None


# Turning off


def test_off_is_refused_while_an_entry_is_in_review(
    org: Organization, site: Site, actor: User
) -> None:
    make_entry(org, site, approval_status="review")
    protocol_entry(org, site, approval_status="review")
    rejected = make_entry(org, site, approval_status="rejected")

    with pytest.raises(OperationError) as refused:
        switch(org, False, actor)

    assert (refused.value.status, refused.value.detail) == (409, IN_REVIEW.format(n=2))
    assert flag(org) is True
    assert not deleted(org, rejected)


def test_review_rows_of_locked_or_deleted_sites_do_not_block_turning_off(
    org: Organization, site: Site, actor: User
) -> None:
    locked = make_site(org, status="locked")
    in_locked = make_entry(org, locked, approval_status="review")
    locked_rejected = make_entry(org, locked, approval_status="rejected")
    make_entry(org, site, approval_status="review", deleted_at=timezone.now())

    assert switch(org, False, actor) is True

    assert flag(org) is False
    # A locked site keeps its rows exactly as they were; unlocking it catches it up.
    assert reload(org, in_locked).approval_status == "review"
    assert not deleted(org, locked_rejected)


def test_off_soft_deletes_rejected_rows_and_the_q17s_of_rejected_q4s(
    org: Organization, site: Site, actor: User
) -> None:
    approved = make_entry(org, site)
    rejected_q4 = make_entry(org, site, question_code="Q4", scope="2", approval_status="rejected")
    child_of_rejected = make_entry(org, site, question_code="Q17", scope="3", parent=rejected_q4)
    approved_q4 = make_entry(org, site, question_code="Q4", scope="2")
    rejected_child = make_entry(
        org, site, question_code="Q17", scope="3", parent=approved_q4, approval_status="rejected"
    )
    rejected_protocol = protocol_entry(org, site, approval_status="rejected")
    other = make_org(maker_checker_enabled=True)
    other_rejected = make_entry(other, approval_status="rejected")

    switch(org, False, actor)

    for gone in (rejected_q4, child_of_rejected, rejected_child, rejected_protocol):
        row = reload(org, gone)
        assert (row.deleted_at is not None, row.deleted_by) == (True, actor.pk)
    assert not deleted(org, approved)
    assert not deleted(org, approved_q4)
    assert not deleted(other, other_rejected)

    logs = audit_rows(org, action="maker_checker_disabled_delete")
    assert {(log.object_type, log.object_id) for log in logs} == {
        ("entries", rejected_q4.pk),
        ("entries", child_of_rejected.pk),
        ("entries", rejected_child.pk),
        ("ghg_protocol_entries", rejected_protocol.pk),
    }
    by_id = {log.object_id: log for log in logs}
    assert all(log.module == "ghg" for log in logs)
    assert by_id[rejected_q4.pk].summary.endswith(
        "Pune Plant · Jan 2025 · Rejected, removed when approvals were turned off"
    )
    assert by_id[rejected_q4.pk].summary.startswith("Deleted ")
    assert by_id[child_of_rejected.pk].summary.startswith("Auto-deleted ")
    assert by_id[child_of_rejected.pk].summary.endswith("Its Q4 entry was rejected")
    assert by_id[child_of_rejected.pk].source == "system"


def test_a_review_entry_left_after_turning_off_is_counted(
    org: Organization, site: Site, actor: User
) -> None:
    switch(org, False, actor)
    stray = make_entry(org, site, approval_status="review")

    with scoped(org_scope(org)):
        assert stray.pk in set(counted_entries(org).values_list("pk", flat=True))


# Turning on


def test_on_approves_every_row_outside_locked_sites_and_clears_the_approver() -> None:
    org = make_org()
    actor = make_user(org, platform_role="super_admin")
    site = make_site(org)
    locked = make_site(org, status="locked")
    decided = make_entry(
        org,
        site,
        approval_status="rejected",
        approved_by=actor.pk,
        approved_at=timezone.now(),
        approval_comment="Wrong meter",
    )
    waiting = protocol_entry(org, site, approval_status="review")
    in_locked = make_entry(org, locked, approval_status="review")
    gone = make_entry(org, site, approval_status="review", deleted_at=timezone.now())

    assert switch(org, True, actor) is True

    assert flag(org) is True
    for row in (reload(org, decided), reload(org, waiting)):
        assert (row.approval_status, row.approved_by, row.approved_at, row.approval_comment) == (
            "approved",
            None,
            None,
            None,
        )
    assert reload(org, in_locked).approval_status == "review"
    assert reload(org, gone).approval_status == "review"
    logs = audit_rows(org, action="maker_checker_enabled_approve")
    assert {(log.object_type, log.object_id) for log in logs} == {
        ("entries", decided.pk),
        ("ghg_protocol_entries", waiting.pk),
    }


def test_an_unchanged_flag_changes_no_data(org: Organization, site: Site, actor: User) -> None:
    rejected = make_entry(org, site, approval_status="rejected")
    review = make_entry(org, site, approval_status="review")

    assert switch(org, True, actor) is False

    assert not deleted(org, rejected)
    assert reload(org, review).approval_status == "review"
    assert audit_rows(org, action__startswith="maker_checker") == []


def test_the_stored_flag_decides_the_transition_not_the_callers_copy(
    org: Organization, site: Site, actor: User
) -> None:
    rejected = make_entry(org, site, approval_status="rejected")
    stale = Organization(pk=org.pk, maker_checker_enabled=False)

    switch(stale, False, actor)

    assert deleted(org, rejected)
    assert stale.maker_checker_enabled is False


def test_count_in_review_counts_both_families_outside_locked_sites(
    org: Organization, site: Site
) -> None:
    make_entry(org, site, approval_status="review")
    protocol_entry(org, site, approval_status="review")
    make_entry(org, site, approval_status="rejected")
    make_entry(org, make_site(org, status="locked"), approval_status="review")
    make_entry(make_org(), approval_status="review")

    with scoped(org_scope(org)):
        assert count_in_review(org) == 2


# The counted rule


ROW = st.fixed_dictionaries(
    {
        "status": st.sampled_from(["review", "approved", "rejected"]),
        "deleted": st.booleans(),
        "site": st.sampled_from(["live", "locked", "deleted"]),
        "family": st.sampled_from(["Q", "C"]),
        "mine": st.booleans(),
    }
)


@pytest.fixture
def two_orgs() -> tuple[Organization, Organization]:
    return make_org(), make_org()


@settings(
    max_examples=25,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture, HealthCheck.too_slow],
)
@given(rows=st.lists(ROW, max_size=8), enabled=st.booleans())
def test_counted_entries_are_undeleted_rows_of_live_sites_approved_while_the_switch_is_on(
    two_orgs: tuple[Organization, Organization], rows: list[dict[str, Any]], enabled: bool
) -> None:
    mine, theirs = two_orgs
    # Each example in its own savepoint, so examples don't see each other's rows.
    with transaction.atomic():
        with scoped(org_scope(mine)):
            Organization.objects.filter(pk=mine.pk).update(maker_checker_enabled=enabled)
        mine.maker_checker_enabled = enabled
        sites = {
            (org.pk, status): make_site(org, status=status)
            for org in (mine, theirs)
            for status in ("live", "locked", "deleted")
        }
        expected = set()
        for row in rows:
            org = mine if row["mine"] else theirs
            code = {"Q": ("Q2", "1"), "C": ("C1", "3-ghg")}[row["family"]]
            entry = make_entry(
                org,
                sites[(org.pk, row["site"])],
                question_code=code[0],
                scope=code[1],
                approval_status=row["status"],
                deleted_at=timezone.now() if row["deleted"] else None,
            )
            if (
                row["mine"]
                and not row["deleted"]
                and row["site"] == "live"
                and (not enabled or row["status"] == "approved")
            ):
                expected.add(entry.pk)
        with scoped(org_scope(mine)):
            assert set(counted_entries(mine).values_list("pk", flat=True)) == expected
        transaction.set_rollback(True)
