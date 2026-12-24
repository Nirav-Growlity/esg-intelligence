"""GHG entry writes (entries.md E2 to E8): checks in today's order, today's messages, the stored
snapshot, the audit rows and the linked Q4/Q17 rows. Factor sets are made up."""

from collections.abc import Callable
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid7

import pytest
from django.test import Client
from django.utils import timezone

from accounts.models import User
from audit.models import AuditLog
from factors.models import FactorYearSet
from ghg.models import ApprovalStatus, Entry
from orgs.models import FeatureAccess, Organization
from sites.models import Site, SiteStatus
from tenancy.scope import scoped
from tests.conftest import post_json
from tests.factories import (
    assign_sites,
    make_entry,
    make_org,
    make_site,
    make_user,
    org_scope,
)
from tests.test_forms_api import publish

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
YEAR = 2025
Q2_FACTORS = {"petrol": {"litres": ("litres", {"defra": ("DEFRA 2025", "2.1")})}}
Q4_FACTORS = {"country_uk": {"kwh": ("kWh", {"defra": ("DEFRA UK", "0.2")})}}
Q17_FACTORS = {"country_uk": {"kwh": ("kWh", {"td": ("T&D UK", "0.02")})}}


def q2(**over: Any) -> dict[str, Any]:
    return {"type": "petrol", "unit": "litres", "consumption": 40, **over}


def q4(**over: Any) -> dict[str, Any]:
    return {"type": "country_uk", "unit": "kwh", "source": "defra", "consumption": 1000, **over}


def op(client: Client, name: str, body: dict[str, Any], *, dry: bool = False) -> Any:
    return post_json(client, f"/api/v1/ghg/{name}{'?dryRun=true' if dry else ''}", body)


def create_body(site: Site, payload: dict[str, Any], **over: Any) -> dict[str, Any]:
    return {
        "siteId": str(site.pk),
        "month": 1,
        "year": YEAR,
        "questionCode": "Q2",
        "formPayload": payload,
        **over,
    }


def problem(response: Any, status: int, detail: str) -> Any:
    assert response.status_code == status, response.content
    body = response.json()
    assert body["detail"] == detail
    return body


def entries(org: Organization, **filters: Any) -> list[Entry]:
    with scoped(org_scope(org)):
        return list(Entry.objects.filter(org_id=org.pk, **filters).order_by("created_at", "pk"))


def audits(org: Organization, **filters: Any) -> list[AuditLog]:
    with scoped(org_scope(org)):
        return list(AuditLog.objects.filter(module="ghg", **filters).order_by("action_at", "id"))


def snap(data: Any) -> Any:
    assert data is not None
    return data


def disable(org: Organization, key: str) -> None:
    with scoped(org_scope(org)):
        FeatureAccess.objects.create(org=org, feature_key=key, state="disabled")


@pytest.fixture
def sets() -> dict[str, FactorYearSet]:
    return {
        "Q2": publish("Q2", YEAR, Q2_FACTORS),
        "Q4": publish("Q4", YEAR, Q4_FACTORS),
        "Q17": publish("Q17", YEAR, Q17_FACTORS),
    }


@pytest.fixture
def org() -> Organization:
    return make_org()


@pytest.fixture
def site(org: Organization) -> Site:
    return make_site(org)


@pytest.fixture
def admin(org: Organization) -> User:
    return make_user(org, role="org_admin")


@pytest.fixture
def client(signed_in: SignIn, admin: User) -> Client:
    return signed_in(admin)


# Create (E2)


def test_create_stores_todays_payload_and_the_factor_snapshot(
    client: Client, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    response = op(client, "create_entry", create_body(site, q2(remark="Fleet")))
    assert response.status_code == 200, response.content
    [out] = response.json()["result"]["entries"]
    assert out["emission"] == "0.084"
    assert out["month"] == 1
    assert out["approvalStatus"] == "approved"
    # The calculator result is spread in before the named keys, as today.
    assert out["info"] == {
        "type": "petrol",
        "unit": "litres",
        "consumption": 40,
        "remark": "Fleet",
        "emissions": 0.084,
        "emissionFactor": 2.1,
        "source": "defra",
        "sourceLabel": "DEFRA 2025",
        "unitLabel": "litres",
        "emissionSource": "defra",
        "emissionSourceLabel": "DEFRA 2025",
    }
    [row] = entries(org)
    assert row.pk == UUID(out["id"])
    assert (row.question_code, row.scope, row.month, row.year) == ("Q2", "1", 1, YEAR)
    assert row.emission == Decimal("0.084")
    assert row.info["emissionFactor"] == Decimal("2.1")
    assert row.factor_value == Decimal("2.1")
    assert (row.factor_context_key, row.factor_unit, row.factor_source_key) == (
        "petrol",
        "litres",
        "defra",
    )
    assert row.factor_year_set_id == sets["Q2"].pk
    assert row.factor_dataset_id is not None
    assert row.created_by == UUID(str(row.updated_by))
    [audit] = audits(org)
    assert audit.action == "insert"
    assert audit.object_id == row.pk
    assert audit.summary == f"Added Mobile Combustion · {site.name} · Jan 2025"
    assert audit.source == "web"
    assert audit.site_id == site.pk
    assert audit.ques_code == "Q2"
    assert snap(audit.new_data)["emissions"] == 0.084
    assert snap(audit.new_data)["_meta"]["questionCode"] == "Q2"


def test_a_float_answer_is_stored_with_its_json_digits(
    client: Client, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    response = op(client, "create_entry", create_body(site, q2(consumption=0.1)))
    assert response.status_code == 200, response.content
    [row] = entries(org)
    assert row.info["consumption"] == Decimal("0.1")
    assert row.emission == Decimal("0.00021")


@pytest.mark.parametrize(
    ("month", "stored"), [("3", 3), (3, 3), ("march", 3), ("MARCH", 3), ("12", 12)]
)
def test_the_month_is_stored_as_a_number(
    client: Client,
    org: Organization,
    site: Site,
    sets: dict[str, FactorYearSet],
    month: Any,
    stored: int,
) -> None:
    response = op(client, "create_entry", create_body(site, q2(), month=month))
    assert response.status_code == 200, response.content
    assert entries(org)[0].month == stored


def test_dry_run_returns_the_result_and_saves_nothing(
    client: Client, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    response = op(client, "create_entry", create_body(site, q2()), dry=True)
    assert response.status_code == 200, response.content
    body = response.json()
    assert body["dryRun"] is True
    [out] = body["result"]["entries"]
    assert out["id"] is None
    assert out["emission"] == "0.084"
    assert entries(org) == []
    assert audits(org) == []


@pytest.mark.parametrize("missing", ["siteId", "month", "year", "questionCode", "formPayload"])
def test_create_refuses_a_missing_field_first(client: Client, missing: str) -> None:
    body = create_body(make_site(make_org()), q2(), questionCode="C1")
    body[missing] = ""
    problem(op(client, "create_entry", body), 400, "Missing required fields")


def test_create_checks_in_todays_order(
    signed_in: SignIn, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    admin = signed_in(make_user(org, role="org_admin"))
    disable(org, "ghg.scope1")
    # The feature comes before the period.
    problem(
        op(admin, "create_entry", create_body(site, q2(), year=2014)), 403, "Feature unavailable"
    )


@pytest.mark.parametrize(
    ("month", "year"), [(1, 2014), ("Mar", YEAR), (13, YEAR), ("0", YEAR), (1, "20x5"), (1.5, YEAR)]
)
def test_an_invalid_period_is_refused(
    client: Client, site: Site, sets: dict[str, FactorYearSet], month: Any, year: Any
) -> None:
    body = create_body(site, q2(), month=month, year=year)
    problem(op(client, "create_entry", body), 400, "Invalid month or year provided")


def test_a_future_month_is_refused(client: Client, site: Site) -> None:
    today = timezone.localdate()
    later = (today.month % 12) + 1, today.year + (1 if today.month == 12 else 0)
    body = create_body(site, q2(), month=later[0], year=later[1])
    problem(op(client, "create_entry", body), 400, "Cannot add future data")


def test_another_orgs_site_is_not_found(client: Client, sets: dict[str, FactorYearSet]) -> None:
    other = make_site(make_org())
    problem(op(client, "create_entry", create_body(other, q2())), 404, "Site not found")


def test_a_locked_site_is_not_found(
    client: Client, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    with scoped(org_scope(org)):
        Site.objects.filter(pk=site.pk).update(status=SiteStatus.LOCKED)
    problem(op(client, "create_entry", create_body(site, q2())), 404, "Site not found")


def test_an_unassigned_site_is_refused(
    signed_in: SignIn, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    manager = signed_in(make_user(org, role="manager"))
    problem(
        op(manager, "create_entry", create_body(site, q2())),
        403,
        "You do not have access to this site.",
    )


def test_a_ghg_protocol_code_without_its_factors_has_no_config(
    client: Client, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    body = create_body(site, q2(), questionCode="C1")
    problem(op(client, "create_entry", body), 404, "Form config not found")


def test_a_question_without_factors_has_no_config(client: Client, site: Site) -> None:
    problem(op(client, "create_entry", create_body(site, q2())), 404, "Form config not found")


def test_validation_errors_come_back_with_their_fields(
    client: Client, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    body = create_body(site, {"type": "petrol"})
    result = problem(
        op(client, "create_entry", body),
        422,
        "Validation failed: Please select a unit, Consumption is required",
    )
    assert {e["field"] for e in result["errors"]} == {"formPayload.unit", "formPayload.consumption"}


def test_a_lowercase_code_fails_in_the_calculation_as_today(
    client: Client, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    problem(
        op(client, "create_entry", create_body(site, q2(), questionCode="q2")),
        422,
        "Error: Emission calculation not implemented for question code: q2",
    )
    assert entries(org) == []


def test_a_negative_consumption_fails_in_the_calculation(
    client: Client, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    problem(
        op(client, "create_entry", create_body(site, q2(consumption=-1))),
        422,
        "Error: Consumption cannot be negative",
    )


def test_a_client_sent_factor_is_used_as_is_on_insert(
    client: Client, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    payload = q2(emissionFactor=10, emissionSource="mine")
    response = op(client, "create_entry", create_body(site, payload))
    assert response.status_code == 200, response.content
    [row] = entries(org)
    assert row.emission == Decimal("0.4")


@pytest.mark.parametrize(
    ("role", "maker_checker", "status"),
    [
        ("manager", True, ApprovalStatus.REVIEW),
        ("org_admin", True, ApprovalStatus.APPROVED),
        ("manager", False, ApprovalStatus.APPROVED),
    ],
)
def test_the_approval_status_follows_role_and_maker_checker(
    signed_in: SignIn, sets: dict[str, FactorYearSet], role: str, maker_checker: bool, status: str
) -> None:
    org = make_org(maker_checker_enabled=maker_checker)
    site = make_site(org)
    user = make_user(org, role=role)
    assign_sites(user, site)
    response = op(signed_in(user), "create_entry", create_body(site, q2()))
    assert response.status_code == 200, response.content
    assert entries(org)[0].approval_status == status


def test_a_q4_creates_its_q17_as_a_system_row(
    client: Client, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    body = create_body(site, q4(remark="Meter A"), questionCode="Q4")
    response = op(client, "create_entry", body)
    assert response.status_code == 200, response.content
    main, child = response.json()["result"]["entries"]
    assert (main["questionCode"], main["emission"]) == ("Q4", "0.2")
    assert (child["questionCode"], child["emission"]) == ("Q17", "0.02")
    assert child["info"] == {
        "type": "country_uk",
        "unit": "kwh",
        "consumption": 1000,
        "remark": "Meter A",
        "emissionFactor": 0.02,
        "emissionSource": "td",
        "emissionSourceLabel": "T&D UK",
        "emissions": 0.02,
        "unitLabel": "kWh",
    }
    parent, q17 = entries(org)
    assert q17.parent_id == parent.pk
    assert q17.scope == "3"
    assert q17.remark == "Meter A"
    assert q17.factor_year_set_id == sets["Q17"].pk
    _insert_main, insert_child = audits(org, action="insert")
    assert insert_child.source == "system"
    assert insert_child.summary.startswith("Auto-added ")
    assert snap(insert_child.new_data)["_meta"]["autoGenerated"] is True


def test_a_q4_without_scope3_defra_has_no_q17(
    client: Client, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    disable(org, "ghg.scope3.defra")
    response = op(client, "create_entry", create_body(site, q4(), questionCode="Q4"))
    assert response.status_code == 200, response.content
    assert [e.question_code for e in entries(org)] == ["Q4"]


def test_a_q17_that_cannot_be_calculated_is_skipped(
    client: Client, org: Organization, site: Site
) -> None:
    publish("Q4", YEAR, Q4_FACTORS)
    publish("Q17", YEAR, {"country_fr": {"kwh": ("kWh", {"td": ("T&D FR", "0.02")})}})
    response = op(client, "create_entry", create_body(site, q4(), questionCode="Q4"))
    assert response.status_code == 200, response.content
    assert [e.question_code for e in entries(org)] == ["Q4"]


def test_a_return_flight_saves_the_way_back(
    client: Client, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    payload = q2(return_flight="yes", origin_airport="BOM", destination_airport="LHR")
    response = op(client, "create_entry", create_body(site, payload))
    assert response.status_code == 200, response.content
    out, back = entries(org)
    assert (out.info["origin_airport"], back.info["origin_airport"]) == ("BOM", "LHR")
    assert back.info["destination_airport"] == "BOM"
    assert back.info["return_flight"] == "no"
    assert back.info["remark"] == back.remark == "Return Flight"
    assert back.emission == out.emission


# Update (E3)


def stored_q2(org: Organization, site: Site, **fields: Any) -> Entry:
    return make_entry(org, site, **fields)


def update_body(entry: Entry, payload: dict[str, Any], **over: Any) -> dict[str, Any]:
    return {
        "entryId": str(entry.pk),
        "questionCode": entry.question_code,
        "year": YEAR,
        "formPayload": payload,
        **over,
    }


def test_update_prices_the_stored_selects_and_factor_but_saves_the_submitted_values(
    client: Client, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    entry = stored_q2(org, site)
    payload = q2(type="diesel", consumption=100, emissionFactor=99)
    response = op(client, "update_entry", update_body(entry, payload))
    assert response.status_code == 200, response.content
    result = response.json()["result"]
    assert result["changed"] is True
    [saved] = result["entries"]
    assert saved["emission"] == "0.21"
    [row] = entries(org)
    # Stored factor 2.1, stored type petrol: 100 x 2.1 / 1000.
    assert row.emission == Decimal("0.21")
    assert row.info["type"] == "diesel"
    assert row.info["emissionFactor"] == Decimal("2.1")
    assert row.info["emissionSource"] == "defra_v_1_0"
    [audit] = audits(org, action="update")
    assert snap(audit.old_data)["consumption"] == "40"
    assert snap(audit.new_data)["consumption"] == 100
    assert audit.summary == f"Updated Mobile Combustion · {site.name} · Jan 2025"


def test_an_unchanged_approved_entry_is_left_alone(
    client: Client, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    entry = stored_q2(org, site)
    payload = {k: v for k, v in entry.info.items()}
    payload["emissionFactor"] = 2.1
    payload["emissions"] = 0.084
    response = op(client, "update_entry", update_body(entry, payload))
    assert response.status_code == 200, response.content
    result = response.json()["result"]
    assert result["changed"] is False
    assert [e["emission"] for e in result["entries"]] == ["0.084"]
    assert audits(org) == []


def test_update_answers_the_real_validation_message(
    client: Client, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    entry = stored_q2(org, site)
    problem(
        op(client, "update_entry", update_body(entry, {"type": "petrol", "unit": "litres"})),
        422,
        "Validation failed: Consumption is required",
    )


def test_update_has_no_period_checks(
    client: Client, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    entry = stored_q2(org, site, year=2014)
    response = op(client, "update_entry", update_body(entry, q2(consumption=50)))
    assert response.status_code == 200, response.content


def test_update_of_another_orgs_entry_is_not_found(
    client: Client, sets: dict[str, FactorYearSet]
) -> None:
    other = make_org()
    entry = stored_q2(other, make_site(other))
    problem(op(client, "update_entry", update_body(entry, q2())), 404, "Entry not found")


def test_update_with_another_code_is_not_found(
    client: Client, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    entry = stored_q2(org, site)
    body = update_body(entry, q2(), questionCode="Q1")
    problem(op(client, "update_entry", body), 404, "Entry not found")


def test_a_locked_sites_entry_is_not_found(
    client: Client, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    entry = stored_q2(org, site)
    with scoped(org_scope(org)):
        Site.objects.filter(pk=site.pk).update(status=SiteStatus.LOCKED)
    problem(op(client, "update_entry", update_body(entry, q2())), 404, "Entry not found")
    problem(op(client, "delete_entry", {"entryId": str(entry.pk)}), 404, "Entry not found")


def test_an_entry_in_review_is_locked(signed_in: SignIn, sets: dict[str, FactorYearSet]) -> None:
    org = make_org(maker_checker_enabled=True)
    site = make_site(org)
    entry = stored_q2(org, site, approval_status="review")
    client = signed_in(make_user(org, role="org_admin"))
    problem(
        op(client, "update_entry", update_body(entry, q2())),
        409,
        "Entries waiting for approval cannot be edited or deleted until an org admin approves "
        "or rejects them.",
    )


def test_an_entry_whose_partner_is_in_review_is_locked(
    signed_in: SignIn, sets: dict[str, FactorYearSet]
) -> None:
    org = make_org(maker_checker_enabled=True)
    site = make_site(org)
    parent = make_entry(org, site, question_code="Q4", scope="2", info=q4())
    make_entry(org, site, question_code="Q17", scope="3", parent=parent, approval_status="review")
    client = signed_in(make_user(org, role="org_admin"))
    problem(
        op(client, "delete_entry", {"entryId": str(parent.pk)}),
        409,
        "The linked Q4/Q17 entry is waiting for approval. This entry can be edited or deleted "
        "after an org admin decides on it.",
    )


def test_editing_a_q4_rewrites_its_first_q17(
    client: Client, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    op(client, "create_entry", create_body(site, q4(), questionCode="Q4"))
    parent, child = entries(org)
    body = update_body(parent, q4(consumption=2000, remark="New meter"))
    response = op(client, "update_entry", body)
    assert response.status_code == 200, response.content
    parent, child = entries(org)
    assert parent.emission == Decimal("0.4")
    assert child.emission == Decimal("0.04")
    assert child.info["consumption"] == 2000
    assert child.info["remark"] == "New meter"
    synced = audits(org, action="update", object_id=child.pk)
    assert [a.source for a in synced] == ["system"]
    assert snap(synced[0].new_data)["_meta"]["autoSynced"] is True


def test_editing_a_q17_rewrites_its_q4(
    client: Client, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    op(client, "create_entry", create_body(site, q4(), questionCode="Q4"))
    _, child = entries(org)
    body = update_body(child, {"type": "country_uk", "unit": "kwh", "consumption": 500})
    response = op(client, "update_entry", body)
    assert response.status_code == 200, response.content
    parent, child = entries(org)
    assert child.emission == Decimal("0.01")
    assert parent.emission == Decimal("0.1")
    assert parent.info["consumption"] == 500


def test_an_edit_resubmits_the_entry_for_review(
    signed_in: SignIn, sets: dict[str, FactorYearSet]
) -> None:
    org = make_org(maker_checker_enabled=True)
    site = make_site(org)
    entry = stored_q2(org, site, approved_by=uuid7(), approved_at=timezone.now())
    user = make_user(org, role="manager")
    assign_sites(user, site)
    response = op(signed_in(user), "update_entry", update_body(entry, q2(consumption=50)))
    assert response.status_code == 200, response.content
    [row] = entries(org)
    assert row.approval_status == ApprovalStatus.REVIEW
    assert row.approved_by is None
    assert row.approved_at is None


# Delete (E4, E5)


def test_delete_soft_deletes_a_q4_with_its_q17(
    client: Client, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    op(client, "create_entry", create_body(site, q4(), questionCode="Q4"))
    parent, child = entries(org)
    response = op(client, "delete_entry", {"entryId": str(parent.pk)})
    assert response.status_code == 200, response.content
    assert response.json()["result"] == {"deleted": 2}
    assert all(e.deleted_at is not None for e in entries(org))
    deleted = audits(org, action="delete")
    assert [(a.object_id, a.source) for a in deleted] == [
        (parent.pk, "web"),
        (child.pk, "system"),
    ]
    assert deleted[1].summary.startswith("Auto-deleted ")


def test_delete_needs_an_id(client: Client) -> None:
    problem(op(client, "delete_entry", {}), 400, "Missing entryId")


def test_delete_checks_the_entrys_own_feature_after_the_lock(
    client: Client, org: Organization, site: Site
) -> None:
    entry = stored_q2(org, site)
    disable(org, "ghg.scope1")
    problem(op(client, "delete_entry", {"entryId": str(entry.pk)}), 403, "Feature unavailable")


def test_delete_of_another_orgs_entry_is_not_found(client: Client) -> None:
    other = make_org()
    entry = stored_q2(other, make_site(other))
    problem(op(client, "delete_entry", {"entryId": str(entry.pk)}), 404, "Entry not found")
    assert entries(other)[0].deleted_at is None


def test_bulk_delete(client: Client, org: Organization, site: Site) -> None:
    a, b = stored_q2(org, site), stored_q2(org, site)
    response = op(client, "bulk_delete_entries", {"entryIds": [str(a.pk), str(b.pk), str(a.pk)]})
    assert response.status_code == 200, response.content
    assert response.json()["result"] == {"deleted": 2}


@pytest.mark.parametrize("ids", [None, [], ["nope"], "x"])
def test_bulk_delete_needs_ids(client: Client, ids: Any) -> None:
    problem(op(client, "bulk_delete_entries", {"entryIds": ids}), 400, "Missing entryIds")


def test_bulk_delete_refuses_a_partial_selection(
    client: Client, org: Organization, site: Site
) -> None:
    a = stored_q2(org, site)
    gone = stored_q2(org, site, deleted_at=timezone.now())
    body = {"entryIds": [str(a.pk), str(gone.pk)]}
    problem(
        op(client, "bulk_delete_entries", body), 404, "Some selected entries could not be deleted"
    )
    problem(
        op(client, "bulk_delete_entries", {"entryIds": [str(gone.pk)]}), 404, "Entries not found"
    )


def test_bulk_delete_of_a_q4_also_needs_scope3_defra(
    client: Client, org: Organization, site: Site
) -> None:
    q4_row = make_entry(org, site, question_code="Q4", scope="2", info=q4())
    disable(org, "ghg.scope3.defra")
    body = {"entryIds": [str(q4_row.pk)]}
    problem(op(client, "bulk_delete_entries", body), 403, "Feature unavailable")
    # Single delete checks only the entry's own feature (kept, quirk 11).
    response = op(client, "delete_entry", {"entryId": str(q4_row.pk)})
    assert response.status_code == 200, response.content


# Skip (E7)


def skip_body(site: Site, **over: Any) -> dict[str, Any]:
    return {
        "siteId": str(site.pk),
        "month": 1,
        "year": YEAR,
        "questionCode": "Q2",
        "remark": "Nothing this month",
        **over,
    }


def test_skip_stores_a_skip_row(
    client: Client, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    response = op(client, "skip_entry", skip_body(site))
    assert response.status_code == 200, response.content
    assert response.json()["result"] == {"changed": True}
    [row] = entries(org)
    assert row.info == {
        "status": "skipped",
        "skipRemark": "Nothing this month",
        "questionCode": "Q2",
        "formVersion": "1.0.0",
    }
    assert row.emission is None
    assert row.remark == "Nothing this month"
    [audit] = audits(org)
    assert audit.action == "skip"


def test_skip_is_a_no_op_when_a_live_row_exists(
    client: Client, org: Organization, site: Site
) -> None:
    stored_q2(org, site)
    response = op(client, "skip_entry", skip_body(site, month="january"))
    assert response.status_code == 200, response.content
    assert response.json()["result"] == {"changed": False}
    assert len(entries(org)) == 1
    assert audits(org) == []


def test_skip_has_no_date_check(client: Client, org: Organization, site: Site) -> None:
    response = op(client, "skip_entry", skip_body(site, year=2014))
    assert response.status_code == 200, response.content
    assert entries(org)[0].info["formVersion"] is None


def test_skip_needs_its_fields(client: Client, site: Site) -> None:
    problem(op(client, "skip_entry", skip_body(site, month=None)), 400, "Missing required fields")


# Bulk create (E8)


def bulk_body(site: Site, rows: list[dict[str, Any]], **over: Any) -> dict[str, Any]:
    return {
        "siteId": str(site.pk),
        "month": 1,
        "year": YEAR,
        "questionCode": "Q2",
        "entries": rows,
        **over,
    }


def test_bulk_saves_every_row_under_the_import_id(
    client: Client, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    import_id = str(uuid7())
    rows = [q2(), q2(consumption=10, month="Feb", year=YEAR)]
    body = bulk_body(site, rows, importId=import_id, rowIndices=[4, 7])
    response = op(client, "bulk_create_entries", body)
    assert response.status_code == 200, response.content
    result = response.json()["result"]
    assert result["total"] == 2
    assert [r["index"] for r in result["results"]] == [4, 7]
    first, second = entries(org)
    assert (first.month, second.month) == (1, 2)
    assert first.import_id == UUID(import_id)
    assert "source" not in first.info
    inserted = audits(org, action="insert")
    assert {a.source for a in inserted} == {"bulk_import"}
    assert {a.request_id for a in inserted} == {import_id}


def test_a_batch_sent_again_is_saved_once(
    client: Client, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    body = bulk_body(site, [q2()], importId=str(uuid7()), once=True)
    assert op(client, "bulk_create_entries", body).status_code == 200

    problem(op(client, "bulk_create_entries", body), 409, "These entries were already saved")

    assert len(entries(org)) == 1
    # Also once the site can take no more: "not found" would read as not saved.
    with scoped(org_scope(org)):
        Site.objects.filter(pk=site.pk).update(status=SiteStatus.LOCKED)
    problem(op(client, "bulk_create_entries", body), 409, "These entries were already saved")
    with scoped(org_scope(org)):
        Site.objects.filter(pk=site.pk).update(status=SiteStatus.LIVE)

    # The batches of one upload share an import id, as today.
    again = {**body, "once": False}
    assert op(client, "bulk_create_entries", again).status_code == 200
    assert len(entries(org)) == 2


def test_bulk_validates_every_row_before_calculating(
    client: Client, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    rows = [q2(), {"type": "petrol"}, q2(consumption=-1), {"unit": "litres", "consumption": 1}]
    result = problem(
        op(client, "bulk_create_entries", bulk_body(site, rows, startIndex=10)),
        422,
        "2 entries failed validation",
    )
    assert result["errors"] == [
        {"field": "entries.11", "message": "Please select a unit"},
        {"field": "entries.13", "message": "Please select a Type"},
    ]
    assert entries(org) == []


def test_bulk_stops_at_the_first_calculation_error_and_saves_nothing(
    client: Client, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    rows = [q2(), q2(consumption=-1), q2(consumption=-2)]
    result = problem(
        op(client, "bulk_create_entries", bulk_body(site, rows)), 422, "Emission calculation failed"
    )
    assert result["errors"] == [{"field": "entries.1", "message": "Consumption cannot be negative"}]
    assert entries(org) == []


def test_bulk_q4_rows_get_their_q17(
    client: Client, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    response = op(client, "bulk_create_entries", bulk_body(site, [q4()], questionCode="Q4"))
    assert response.status_code == 200, response.content
    parent, child = entries(org)
    assert child.parent_id == parent.pk
    assert [a.source for a in audits(org)] == ["bulk_import", "system"]


@pytest.mark.parametrize(
    ("over", "status", "detail"),
    [
        ({"importId": "not-a-uuid"}, 400, "Invalid importId"),
        ({"importId": None}, 400, "Invalid importId"),
        ({"entries": []}, 400, "Missing required fields or invalid entries array"),
        ({"year": 2014}, 400, "Invalid month or year provided"),
        ({"rowIndices": [1, 2]}, 400, "Invalid rowIndices array"),
        ({"questionCode": "C1"}, 404, "Form config not found"),
    ],
)
def test_bulk_refusals(
    client: Client,
    site: Site,
    sets: dict[str, FactorYearSet],
    over: dict[str, Any],
    status: int,
    detail: str,
) -> None:
    problem(op(client, "bulk_create_entries", bulk_body(site, [q2()], **over)), status, detail)


def test_bulk_needs_the_bulk_import_feature(
    client: Client, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    disable(org, "ghg.bulk_import")
    problem(op(client, "bulk_create_entries", bulk_body(site, [q2()])), 403, "Feature unavailable")


def test_an_update_dry_run_saves_nothing(
    client: Client, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    entry = stored_q2(org, site)
    response = op(client, "update_entry", update_body(entry, q2(consumption=50)), dry=True)
    assert response.status_code == 200, response.content
    [row] = entries(org)
    assert row.emission == Decimal("0.084")
    assert audits(org) == []


def test_bulk_delete_of_another_orgs_entries_finds_nothing(client: Client) -> None:
    other = make_org()
    entry = stored_q2(other, make_site(other))
    body = {"entryIds": [str(entry.pk)]}
    problem(op(client, "bulk_delete_entries", body), 404, "Entries not found")
    assert entries(other)[0].deleted_at is None


def test_skip_and_delete_are_refused_to_an_unassigned_user(
    signed_in: SignIn, org: Organization, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    entry = stored_q2(org, site)
    manager = signed_in(make_user(org, role="manager"))
    denied = "You do not have access to this site."
    problem(op(manager, "skip_entry", skip_body(site, month=2)), 403, denied)
    problem(op(manager, "delete_entry", {"entryId": str(entry.pk)}), 403, denied)
    problem(op(manager, "update_entry", update_body(entry, q2())), 403, denied)


def test_a_year_past_the_largest_double_is_an_invalid_period(
    client: Client, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    body = create_body(site, q2(), year=10**400)
    problem(op(client, "create_entry", body), 400, "Invalid month or year provided")


def test_a_row_index_that_is_no_integer_comes_back_as_null(
    client: Client, site: Site, sets: dict[str, FactorYearSet]
) -> None:
    # Today: Number("Infinity") is kept and JSON prints it as null; no refusal, no crash.
    response = op(client, "bulk_create_entries", bulk_body(site, [q2()], rowIndices=["Infinity"]))
    assert response.status_code == 200, response.content
    assert [r["index"] for r in response.json()["result"]["results"]] == [None]
