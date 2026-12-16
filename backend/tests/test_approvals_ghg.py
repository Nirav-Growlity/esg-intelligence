"""The checker side of GHG maker-checker (approvals.md "List GHG queue", "Decide GHG"): the
decision's gates in today's order with today's messages, all-or-nothing batches, audit rows,
the queue and the pending-review summary, and what the site list counts as rows move."""

from decimal import Decimal
from typing import Any

import pytest
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.test import Client
from django.utils import timezone

from accounts.models import User
from accounts.principal import Principal
from approvals.maker_checker import set_maker_checker
from approvals.operations.ghg import DecideGhg, DecideGhgIn
from ghg.models import Entry
from operations.core import Actor, Context, run_operation
from orgs.models import Organization
from sites.models import Site
from tenancy.scope import Scope, scoped
from tests.approvals_ghg_factories import audit_rows, protocol_entry, reload
from tests.conftest import post_json
from tests.factories import assign_sites, make_entry, make_org, make_site, make_user, org_scope
from tests.test_forms_api import publish

pytestmark = pytest.mark.django_db

YEAR = 2025
Q2_FACTORS = {"petrol": {"litres": ("litres", {"defra": ("DEFRA 2025", "2.1")})}}


def sign_in(user: User) -> Client:
    """A client of its own per person, so a maker and a checker can take turns."""
    client = Client(enforce_csrf_checks=True)
    with scoped(Scope(kind="auth")):
        client.force_login(user)
    client.get("/api/v1/csrf")
    return client


@pytest.fixture
def org() -> Organization:
    return make_org(maker_checker_enabled=True)


@pytest.fixture
def site(org: Organization) -> Site:
    return make_site(org, name="Pune Plant")


@pytest.fixture
def admin(org: Organization) -> User:
    return make_user(org, role="org_admin")


@pytest.fixture
def checker(admin: User) -> Client:
    return sign_in(admin)


def decide(client: Client, payload: Any, *, dry: bool = False) -> Any:
    path = f"/api/v1/approvals/decide_ghg{'?dryRun=true' if dry else ''}"
    return post_json(client, path, payload)


def pick(entry: Entry, status: str = "review", **extra: Any) -> dict[str, Any]:
    return {"entryId": str(entry.pk), "status": status, **extra}


def body(*picks: dict[str, Any], decision: str = "approve", reason: Any = "Checked") -> Any:
    return {"decision": decision, "entries": list(picks), "reason": reason}


def problem(response: Any, status: int, detail: str) -> None:
    assert response.status_code == status, response.content
    assert response.json()["detail"] == detail


def queue(client: Client, query: str = "") -> Any:
    return client.get(f"/api/v1/approvals/ghg?year={YEAR}{query}")


# The lifecycle


def site_emission(client: Client, scope: str = "1") -> Decimal:
    listed = client.get(f"/api/v1/sites/list?month=1&year={YEAR}")
    assert listed.status_code == 200, listed.content
    [row] = listed.json()["items"]
    return Decimal(str(row["emission"][scope]))


def test_a_makers_entry_waits_for_the_checker_and_counts_once_approved(
    org: Organization, site: Site, admin: User, checker: Client
) -> None:
    publish("Q2", YEAR, Q2_FACTORS)
    maker = make_user(org, role="manager")
    assign_sites(maker, site)
    created = post_json(
        sign_in(maker),
        "/api/v1/ghg/create_entry",
        {
            "siteId": str(site.pk),
            "month": 1,
            "year": YEAR,
            "questionCode": "Q2",
            "formPayload": {"type": "petrol", "unit": "litres", "consumption": 40},
        },
    )
    assert created.status_code == 200, created.content
    [saved] = created.json()["result"]["entries"]
    assert saved["approvalStatus"] == "review"
    entry_id = saved["id"]
    assert site_emission(checker) == 0

    [item] = queue(checker, "&month=1&status=review").json()["items"]
    assert (item["id"], item["canApprove"], item["canReject"]) == (entry_id, True, True)

    rejected = decide(
        checker,
        {
            "decision": "reject",
            "entries": [{"entryId": entry_id, "status": "review"}],
            "reason": "Wrong litres",
        },
    )
    assert rejected.status_code == 200, rejected.content
    assert rejected.json()["result"] == {"changed": 1, "message": "GHG entries rejected."}
    assert site_emission(checker) == 0

    # A rejected entry can be decided again.
    approved = decide(
        checker,
        {
            "decision": "approve",
            "entries": [{"entryId": entry_id, "status": "rejected", "sourceTable": "entries"}],
            "reason": "  Fixed on call  ",
        },
    )
    assert approved.status_code == 200, approved.content
    assert approved.json()["result"] == {"changed": 1, "message": "GHG entries approved."}
    assert site_emission(checker) == Decimal("0.084")
    with scoped(org_scope(org)):
        row = Entry.objects.get(pk=entry_id)
    assert (row.approval_status, row.approved_by, row.approval_comment) == (
        "approved",
        admin.pk,
        "Fixed on call",
    )
    assert row.approved_at is not None


def test_the_site_list_follows_every_transition(
    org: Organization, site: Site, admin: User, checker: Client
) -> None:
    make_entry(org, site, emission=Decimal("1"))
    waiting = make_entry(org, site, emission=Decimal("2"), approval_status="review")
    turned_down = make_entry(org, site, emission=Decimal("4"), approval_status="review")
    c_row = protocol_entry(org, site, emission=Decimal("8"), approval_status="review")
    assert (site_emission(checker), site_emission(checker, "3-ghg")) == (Decimal("1"), Decimal(0))

    decide(checker, body(pick(turned_down), pick(c_row), decision="reject"))
    assert (site_emission(checker), site_emission(checker, "3-ghg")) == (Decimal("1"), Decimal(0))
    decide(checker, body(pick(waiting)))
    assert site_emission(checker) == Decimal("3")

    # Approvals off: rejected rows go, and from then on every live row counts.
    with transaction.atomic(), scoped(org_scope(org, admin)):
        set_maker_checker(org, False, admin.pk)
    assert reload(org, turned_down).deleted_at is not None
    assert reload(org, c_row).deleted_at is not None
    stray = make_entry(org, site, emission=Decimal("16"), approval_status="review")
    assert (site_emission(checker), site_emission(checker, "3-ghg")) == (Decimal("19"), Decimal(0))

    # Approvals on: the row left in review is approved, so the total stays.
    with transaction.atomic(), scoped(org_scope(org, admin)):
        set_maker_checker(org, True, admin.pk)
    assert reload(org, stray).approval_status == "approved"
    assert site_emission(checker) == Decimal("19")


# Decision gates, in today's order


def test_only_the_org_admin_decides_before_anything_else(org: Organization, site: Site) -> None:
    manager = sign_in(make_user(org, role="manager"))
    problem(decide(manager, {"decision": "maybe"}), 403, "Unauthorized")


def test_a_staff_account_without_an_org_is_unauthorized() -> None:
    staff = make_user(None, platform_role="super_admin")
    problem(decide(sign_in(staff), {"decision": "maybe"}), 403, "Unauthorized")


@pytest.mark.parametrize(
    "payload",
    [
        {"decision": "maybe", "entries": [], "reason": "x"},
        {"decision": "approve", "entries": [], "reason": "x"},
        {"decision": "approve", "entries": "all", "reason": "x"},
        {"decision": "approve", "entries": [{"entryId": "12", "status": "review"}]},
        {"decision": "approve", "entries": [{"entryId": None, "status": "review"}]},
        {"decision": "approve", "reason": "x", "entries": [{"status": "approved"}]},
        {"decision": "approve", "reason": 5},
        {"decision": "approve", "reason": "x" * 1001},
    ],
)
def test_a_malformed_decision_is_invalid(
    checker: Client, site: Site, org: Organization, payload: dict[str, Any]
) -> None:
    entry = make_entry(org, site, approval_status="review")
    payload = {"entries": [pick(entry)], **payload}
    problem(decide(checker, payload), 400, "Invalid approval decision.")


def test_a_wrong_source_table_and_too_many_entries_are_invalid(
    checker: Client, site: Site, org: Organization
) -> None:
    entry = make_entry(org, site, approval_status="review")
    problem(
        decide(checker, body(pick(entry, sourceTable="esg"))), 400, "Invalid approval decision."
    )
    many = [pick(make_entry(org, site, approval_status="review")) for _ in range(51)]
    problem(decide(checker, body(*many)), 400, "Invalid approval decision.")


@pytest.mark.parametrize(
    ("decision", "reason", "detail"),
    [
        ("approve", None, "An approval comment is required."),
        ("approve", "   ", "An approval comment is required."),
        ("reject", "", "A rejection reason is required."),
    ],
)
def test_the_reason_is_required(
    checker: Client, site: Site, org: Organization, decision: str, reason: Any, detail: str
) -> None:
    entry = make_entry(org, site, approval_status="review")
    payload = body(pick(entry), decision=decision, reason=reason)
    if reason is None:
        del payload["reason"]
    problem(decide(checker, payload), 400, detail)


def test_a_reason_of_1000_characters_after_trimming_is_accepted(
    checker: Client, site: Site, org: Organization
) -> None:
    entry = make_entry(org, site, approval_status="review")
    response = decide(checker, body(pick(entry), reason=f"  {'x' * 1000}  "))
    assert response.status_code == 200, response.content


def test_duplicate_entries_are_refused(checker: Client, site: Site, org: Organization) -> None:
    entry = make_entry(org, site, approval_status="review")
    duplicate = body(pick(entry), pick(entry, sourceTable="entries"))
    problem(decide(checker, duplicate), 400, "Duplicate entries were selected.")


def test_the_switch_must_be_on(checker: Client, site: Site, org: Organization) -> None:
    entry = make_entry(org, site, approval_status="review")
    with scoped(org_scope(org)):
        Organization.objects.filter(pk=org.pk).update(maker_checker_enabled=False)
    problem(
        decide(checker, body(pick(entry))),
        403,
        "Maker-Checker is not enabled for this organization.",
    )


def test_entries_that_are_missing_are_not_found(
    checker: Client, site: Site, org: Organization
) -> None:
    other = make_entry(make_org(maker_checker_enabled=True), approval_status="review")
    gone = make_entry(org, site, approval_status="review", deleted_at=timezone.now())
    c_row = protocol_entry(org, site, approval_status="review")
    found = make_entry(org, site, approval_status="review")
    for missing in (pick(other), pick(gone), pick(c_row, sourceTable="entries")):
        problem(
            decide(checker, body(pick(found), missing)),
            404,
            "One or more selected entries were not found.",
        )
    assert reload(org, found).approval_status == "review"


def test_an_entry_of_a_locked_site_is_outside_access(
    checker: Client, org: Organization, site: Site
) -> None:
    locked = make_entry(org, make_site(org, status="locked"), approval_status="review")
    problem(
        decide(checker, body(pick(locked))),
        403,
        "One or more selected entries are outside your site access.",
    )


def test_an_approved_entry_is_no_longer_in_the_queue(
    checker: Client, site: Site, org: Organization
) -> None:
    entry = make_entry(org, site, approval_status="approved")
    problem(
        decide(checker, body(pick(entry, "review"))),
        409,
        "This entry is no longer available in the review queue.",
    )


def test_a_batch_is_all_or_nothing_when_one_entry_was_decided_meanwhile(
    checker: Client, site: Site, org: Organization
) -> None:
    fresh = make_entry(org, site, approval_status="review")
    stale = make_entry(org, site, approval_status="rejected")
    problem(
        decide(checker, body(pick(fresh), pick(stale, "review"))),
        409,
        "This entry was already decided. Reload the queue to see the latest decision.",
    )
    assert reload(org, fresh).approval_status == "review"
    assert audit_rows(org, module="approvals") == []


def test_a_dry_run_saves_nothing(checker: Client, site: Site, org: Organization) -> None:
    entry = make_entry(org, site, approval_status="review")
    response = decide(checker, body(pick(entry)), dry=True)
    assert response.status_code == 200, response.content
    assert response.json() == {
        "dryRun": True,
        "result": {"changed": 1, "message": "GHG entries approved."},
    }
    assert reload(org, entry).approval_status == "review"
    assert audit_rows(org, module="approvals") == []


def test_an_agent_can_preview_but_never_decide(site: Site, org: Organization, admin: User) -> None:
    entry = make_entry(org, site, approval_status="review")
    principal = Principal(user=admin, staff=None)
    data = DecideGhgIn.model_validate(body(pick(entry)))

    def run(dry_run: bool) -> Any:
        ctx = Context(
            actor=Actor(kind="agent", user_id=admin.pk), dry_run=dry_run, principal=principal
        )
        with scoped(org_scope(org, admin)):
            return run_operation(DecideGhg(), ctx, data)

    assert run(True).changed == 1
    with pytest.raises(PermissionDenied):
        run(False)
    assert reload(org, entry).approval_status == "review"


# Audit


def test_each_decided_entry_is_audited_under_its_familys_table(
    checker: Client, site: Site, org: Organization, admin: User
) -> None:
    q_row = make_entry(org, site, approval_status="review", approval_comment="Old note")
    c_row = protocol_entry(org, site, approval_status="rejected")
    response = decide(
        checker,
        body(
            pick(q_row),
            pick(c_row, "rejected", sourceTable="ghg_protocol_entries"),
            decision="reject",
            reason="Missing invoice",
        ),
    )
    assert response.status_code == 200, response.content

    logs = {log.object_id: log for log in audit_rows(org, action="ghg_approval_rejected")}
    assert {(log.object_type, log.module) for log in logs.values()} == {
        ("entries", "approvals"),
        ("ghg_protocol_entries", "approvals"),
    }
    q_log = logs[q_row.pk]
    assert q_log.summary.startswith("Rejected ")
    assert q_log.summary.endswith(" · Pune Plant · Jan 2025 · Missing invoice")
    assert (q_log.site_id, q_log.ques_code) == (site.pk, "Q2")
    assert q_log.old_data == {
        "approval_status": "review",
        "approved_by": None,
        "approved_at": None,
        "approval_comment": "Old note",
    }
    assert q_log.new_data == {
        "approval_status": "rejected",
        "approved_by": None,
        "approved_at": None,
        "approval_comment": "Missing invoice",
        "_meta": {"module": "ghg_emissions", "scope": "1", "source_table": "entries"},
    }
    assert (logs[c_row.pk].new_data or {})["_meta"] == {
        "module": "ghg_emissions",
        "scope": "3-ghg",
        "source_table": "ghg_protocol_entries",
    }
    approve = decide(checker, body(pick(q_row, "rejected")))
    assert approve.status_code == 200, approve.content
    [approved] = audit_rows(org, action="ghg_approval_approved")
    new_data = approved.new_data or {}
    assert new_data["approved_by"] == str(admin.pk)
    assert new_data["approved_at"] is not None


# The queue


def test_the_queue_is_for_the_org_admin_with_the_switch_on(org: Organization, site: Site) -> None:
    problem(queue(sign_in(make_user(org, role="owner"))), 403, "Unauthorized")
    off = make_org()
    problem(
        queue(sign_in(make_user(off, role="org_admin"))),
        403,
        "Maker-Checker is not enabled for this organization.",
    )


@pytest.mark.parametrize(
    ("query", "detail"),
    [
        ("&month=13", "Invalid month selected."),
        ("&month=", "Invalid month selected."),
        ("&month=1.5", "Invalid month selected."),
        ("&status=pending", "Invalid approval status selected."),
        ("&siteId=12", "Invalid site selected."),
    ],
)
def test_queue_filters_are_checked(checker: Client, query: str, detail: str) -> None:
    problem(queue(checker, query), 400, detail)


def test_another_orgs_or_a_locked_site_is_not_found(checker: Client, org: Organization) -> None:
    for other in (make_site(make_org()), make_site(org, status="locked")):
        problem(queue(checker, f"&siteId={other.pk}"), 404, "Site not found.")


def test_a_year_outside_2015_to_this_year_reads_this_year(
    checker: Client, site: Site, org: Organization
) -> None:
    this_year = timezone.localdate().year
    make_entry(org, site, year=this_year, month=1, approval_status="review")
    make_entry(org, site, year=2014, approval_status="review")
    for year in ("2014", str(this_year + 1), "abc"):
        items = checker.get(f"/api/v1/approvals/ghg?year={year}").json()["items"]
        assert [i["year"] for i in items] == [this_year]


def test_the_queue_sorts_and_counts_ignoring_the_status_filter(
    checker: Client, site: Site, org: Organization
) -> None:
    b_site = make_site(org, name="beta Works")
    a_site = make_site(org, name="Alpha Mill")
    make_entry(org, site, month=1, approval_status="approved")
    q10 = make_entry(org, b_site, month=3, question_code="Q10", scope="3", approval_status="review")
    q2 = make_entry(org, b_site, month=3, approval_status="review")
    alpha = make_entry(org, a_site, month=3, approval_status="rejected")
    c_row = protocol_entry(org, a_site, month=2, approval_status="review")
    make_entry(org, site, approval_status="review", deleted_at=timezone.now())
    make_entry(org, make_site(org, status="locked"), approval_status="review")

    response = queue(checker, "&status=review")
    assert response.status_code == 200, response.content
    out = response.json()
    assert out["counts"] == {"review": 3, "approved": 1, "rejected": 1}
    assert [i["id"] for i in out["items"]] == [str(q2.pk), str(q10.pk), str(c_row.pk)]

    every = queue(checker).json()["items"]
    assert [i["id"] for i in every][:3] == [str(alpha.pk), str(q2.pk), str(q10.pk)]
    [c_item] = [i for i in every if i["questionCode"] == "C1"]
    assert (c_item["sourceTable"], c_item["methodology"], c_item["scope"]) == (
        "ghg_protocol_entries",
        "spend_based_method",
        "3-ghg",
    )
    assert c_item["info"]["methodology"] == "spend_based_method"
    approved = next(i for i in every if i["approvalStatus"] == "approved")
    assert (approved["canApprove"], approved["canReject"]) == (False, False)

    by_month = queue(checker, "&month=2").json()
    assert [i["id"] for i in by_month["items"]] == [str(c_row.pk)]
    assert by_month["counts"] == {"review": 1, "approved": 0, "rejected": 0}
    by_site = queue(checker, f"&siteId={a_site.pk}").json()
    assert {i["id"] for i in by_site["items"]} == {str(alpha.pk), str(c_row.pk)}


# The pending-review summary


def test_pending_review_groups_rows_in_review_by_site_and_month(
    checker: Client, site: Site, org: Organization
) -> None:
    alpha = make_site(org, name="Alpha Mill")
    make_entry(org, site, month=2, approval_status="review")
    protocol_entry(org, site, month=2, approval_status="review")
    make_entry(org, alpha, month=2, approval_status="review")
    make_entry(org, site, year=2024, month=12, approval_status="review")
    make_entry(org, site, approval_status="rejected")
    make_entry(org, make_site(org, status="locked"), approval_status="review")

    response = checker.get("/api/v1/approvals/ghg/pending-review")
    assert response.status_code == 200, response.content
    out = response.json()
    assert out["enabled"] is True
    assert out["total"] == 4
    assert [(r["siteName"], r["year"], r["month"], r["total"]) for r in out["rows"]] == [
        ("Alpha Mill", 2025, 2, 1),
        ("Pune Plant", 2025, 2, 2),
        ("Pune Plant", 2024, 12, 1),
    ]


def test_pending_review_is_empty_with_the_switch_off_and_refused_to_others(
    org: Organization,
) -> None:
    off = make_org()
    out = sign_in(make_user(off, role="org_admin")).get("/api/v1/approvals/ghg/pending-review")
    assert out.json() == {"enabled": False, "rows": [], "total": 0}
    problem(
        sign_in(make_user(org, role="manager")).get("/api/v1/approvals/ghg/pending-review"),
        403,
        "Unauthorized",
    )
