"""GHG Protocol C1 to C15 entry writes (entries.md E2 to E8 for C codes, ADR 0019): C rows in
`ghg_entry` with scope "3-ghg", today's stored payload per writer, the JavaScript text in
`info.emissions` and the 10-place `emission` column, audit rows under `ghg_protocol_entries`,
and each write keeping to its code family. Factor sets are made up."""

from collections.abc import Callable
from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest
from django.test import Client

from accounts.models import User
from factors.models import FactorYearSet
from ghg.models import Entry
from orgs.models import Organization
from sites.models import Site, SiteStatus
from tenancy.scope import Scope, scoped
from tests.conftest import post_json
from tests.factories import assign_sites, make_entry, make_org, make_site, make_user, org_scope
from tests.protocol_factories import (
    C1_FACTORS,
    C6_FACTORS,
    YEAR,
    c1_average,
    c1_supplier,
    c6_air,
    c14_average,
    make_protocol_entry,
    publish_protocol,
)
from tests.test_entries_operations import audits, disable, entries, op, problem
from tests.test_sites_operations import DELETE, UNLOCK, super_admin_client

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
PROTOCOL = "ghg_protocol_entries"


def body(
    site: Site, payload: dict[str, Any] | None, code: str = "C1", **over: Any
) -> dict[str, Any]:
    return {
        "siteId": str(site.pk),
        "month": 1,
        "year": YEAR,
        "questionCode": code,
        "formPayload": payload,
        **over,
    }


def update_body(entry: Entry, payload: dict[str, Any], **over: Any) -> dict[str, Any]:
    return {
        "entryId": str(entry.pk),
        "questionCode": entry.question_code,
        "year": entry.year,
        "formPayload": payload,
        **over,
    }


def wire(info: dict[str, Any]) -> dict[str, Any]:
    """A stored payload as the edit form sends it back."""
    return {k: float(v) if isinstance(v, Decimal) else v for k, v in info.items()}


def refresh(org: Organization, entry: Entry) -> Entry:
    with scoped(org_scope(org)):
        return Entry.objects.get(pk=entry.pk)


@pytest.fixture
def c1() -> FactorYearSet:
    return publish_protocol("C1", C1_FACTORS)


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


def test_create_stores_the_payload_the_whole_result_and_the_named_keys(
    client: Client, org: Organization, site: Site, c1: FactorYearSet
) -> None:
    response = op(client, "create_entry", body(site, c1_average(remark="Q1 buys")))
    assert response.status_code == 200, response.content
    [out] = response.json()["result"]["entries"]
    assert out["questionCode"] == "C1"
    # Today's column is decimal with 10 places, so its text carries them.
    assert out["emission"] == "0.0025000000"
    assert out["info"] == {
        **c1_average(remark="Q1 buys"),
        "emissions": 0.0025,
        "emissions_average_data_method": 0.0025,
        "emissionFactor": 0.5,
        "source": "epa",
        "sourceLabel": "EPA",
        "unitLabel": "kg",
        "emissionSource": "epa",
        "emissionSourceLabel": "EPA",
    }
    [row] = entries(org)
    assert (row.question_code, row.scope, row.month, row.year) == ("C1", "3-ghg", 1, YEAR)
    assert row.parent_id is None
    assert row.emission == Decimal("0.0025")
    assert (row.factor_value, row.factor_source_key, row.factor_source_name) == (
        Decimal("0.5"),
        "epa",
        "EPA",
    )
    assert (row.factor_context_key, row.factor_unit) == ("t.l", "kg")
    assert row.factor_year_set_id == c1.pk
    assert row.factor_dataset_id is not None
    [audit] = audits(org)
    assert (audit.action, audit.object_type, audit.object_id) == ("insert", PROTOCOL, row.pk)
    assert audit.summary == (
        f"Added Category 1: Purchased Goods & Services · {site.name} · Jan {YEAR}"
    )
    assert (audit.ques_code, audit.source) == ("C1", "web")
    assert audit.new_data is not None
    assert audit.new_data["_meta"]["questionCode"] == "C1"


def test_a_typed_factor_has_no_factor_key_and_no_reference(
    client: Client, org: Organization, site: Site, c1: FactorYearSet
) -> None:
    # A client-sent factor is dropped too: today's named key is the result's, undefined here.
    payload = c1_supplier(emissionFactor=9, emissionSource="mine")
    response = op(client, "create_entry", body(site, payload))
    assert response.status_code == 200, response.content
    [row] = entries(org)
    assert row.emission == Decimal("0.25")
    assert "emissionFactor" not in row.info
    assert row.info["emissionSource"] == "mine"
    assert "emissionSourceLabel" not in row.info
    assert row.info["unitLabel"] == "kg"
    assert row.info["emissions_supplier_specific_method"] == Decimal("0.25")
    assert row.factor_value is None
    assert row.factor_year_set_id is None
    assert row.factor_dataset_id is None
    assert row.factor_context_key is None


def test_the_column_is_the_javascript_text_rounded_to_ten_places(
    client: Client, org: Organization, site: Site, c1: FactorYearSet
) -> None:
    payload = c1_supplier(ss_quantity_purchased=1, ss_supplier_pcf=0.0000001234567)
    response = op(client, "create_entry", body(site, payload))
    assert response.status_code == 200, response.content
    [row] = entries(org)
    assert row.info["emissions"] == Decimal("1.234567e-10")
    assert row.emission == Decimal("1E-10")
    assert response.json()["result"]["entries"][0]["emission"] == "1E-10"


def test_insert_keeps_the_results_extra_keys(client: Client, org: Organization, site: Site) -> None:
    publish_protocol("C14")
    response = op(client, "create_entry", body(site, c14_average(), code="C14"))
    assert response.status_code == 200, response.content
    [row] = entries(org)
    assert row.emission == Decimal("200")
    # The calculator's estimate overwrites the typed total, as today's spread does.
    assert row.info["ad_total_emissions"] == Decimal("20000")
    assert row.info["ad_allocated_emissions"] == Decimal("200")
    assert row.info["unitLabel"] == "tCO2e"


def test_a_lowercase_category_is_saved_under_its_code(
    client: Client, org: Organization, site: Site, c1: FactorYearSet
) -> None:
    response = op(client, "create_entry", body(site, c1_average(), code="c1"))
    assert response.status_code == 200, response.content
    [row] = entries(org)
    assert (row.question_code, row.emission) == ("C1", Decimal("0.0025"))


def test_an_unknown_methodology_saves_zero_as_today(
    client: Client, org: Organization, site: Site, c1: FactorYearSet
) -> None:
    response = op(client, "create_entry", body(site, {"methodology": "made_up_method"}))
    assert response.status_code == 200, response.content
    [row] = entries(org)
    assert row.emission == Decimal("0")
    assert row.info["emissionFactor"] == Decimal("0")
    assert row.info["source"] is None
    assert "emissionSource" not in row.info


def test_a_return_flight_adds_the_way_back_and_no_q17(
    client: Client, org: Organization, site: Site
) -> None:
    publish_protocol("C6", C6_FACTORS)
    payload = c6_air(return_flight="yes", remark="Board meeting")
    response = op(client, "create_entry", body(site, payload, code="C6"))
    assert response.status_code == 200, response.content
    out, back_out = response.json()["result"]["entries"]
    assert out["emission"] == back_out["emission"] == "0.4000000000"
    there, back = entries(org)
    assert [r.question_code for r in (there, back)] == ["C6", "C6"]
    assert there.info["consumption"] == Decimal("2000")
    assert (back.info["origin_airport"], back.info["destination_airport"]) == ("DEL", "BOM")
    assert back.info["return_flight"] == "no"
    assert back.info["remark"] == back.remark == "Board meeting (Return Flight)"
    assert back.parent_id is None
    assert there.parent_id is None
    assert back.factor_context_key == "domestic.economy.without_rf"
    assert [(a.object_type, a.object_id) for a in audits(org)] == [
        (PROTOCOL, there.pk),
        (PROTOCOL, back.pk),
    ]


def test_a_return_flight_without_both_airports_is_one_row(
    client: Client, org: Organization, site: Site
) -> None:
    publish_protocol("C6", C6_FACTORS)
    payload = c6_air(return_flight="yes", destination_airport="")
    # The destination is required for air travel, so the field check answers first.
    problem(
        op(client, "create_entry", body(site, payload, code="C6")),
        422,
        "Validation failed: Please select destination airport",
    )
    assert entries(org) == []


def test_create_dry_run_saves_nothing(
    client: Client, org: Organization, site: Site, c1: FactorYearSet
) -> None:
    response = op(client, "create_entry", body(site, c1_average()), dry=True)
    assert response.status_code == 200, response.content
    [out] = response.json()["result"]["entries"]
    assert (out["id"], out["emission"]) == (None, "0.0025000000")
    assert entries(org) == []
    assert audits(org) == []


def test_create_refuses_in_todays_order(
    client: Client, org: Organization, site: Site, c1: FactorYearSet
) -> None:
    problem(op(client, "create_entry", body(site, None)), 400, "Missing required fields")
    problem(
        op(client, "create_entry", body(site, c1_average(), code="C16")), 403, "Feature unavailable"
    )
    problem(
        op(client, "create_entry", body(site, c1_average(), year=2014)),
        400,
        "Invalid month or year provided",
    )
    problem(
        op(client, "create_entry", body(make_site(make_org()), c1_average())),
        404,
        "Site not found",
    )
    problem(
        op(client, "create_entry", body(site, c1_average(), year=2025)),
        404,
        "Form config not found",
    )
    disable(org, "ghg.scope3.protocol")
    problem(op(client, "create_entry", body(site, c1_average())), 403, "Feature unavailable")


def test_create_answers_the_field_and_calculation_messages(
    client: Client, site: Site, c1: FactorYearSet
) -> None:
    response = op(client, "create_entry", body(site, c1_average(consumption=None)))
    assert response.status_code == 422
    assert response.json()["detail"].startswith("Validation failed: ")
    assert [e["field"] for e in response.json()["errors"]] == ["formPayload.consumption"]
    problem(
        op(client, "create_entry", body(site, c1_average(type="x", loop="y"))),
        422,
        "Error: Emission factor not found for key: x.y",
    )


# Update (E3)


def test_update_reprices_and_stores_the_named_keys_only(
    client: Client, org: Organization, site: Site, c1: FactorYearSet
) -> None:
    entry = make_protocol_entry(org, site)
    response = op(client, "update_entry", update_body(entry, c1_average(consumption=10)))
    assert response.status_code == 200, response.content
    assert response.json()["result"]["changed"] is True
    row = refresh(org, entry)
    assert row.emission == Decimal("0.005")
    assert row.info == {
        **c1_average(consumption=10),
        "emissionFactor": Decimal("0.5"),
        "emissionSource": "epa",
        "emissionSourceLabel": "EPA",
        "emissions": Decimal("0.005"),
        "unitLabel": "kg",
    }
    assert (row.factor_year_set_id, row.factor_context_key) == (c1.pk, "t.l")
    [audit] = audits(org)
    assert (audit.action, audit.object_type, audit.object_id) == ("update", PROTOCOL, entry.pk)
    assert audit.summary.startswith("Updated Category 1: Purchased Goods & Services")


def test_update_looks_the_factor_up_again_with_the_stored_selects(
    client: Client, org: Organization, site: Site, c1: FactorYearSet
) -> None:
    entry = make_protocol_entry(org, site)
    with scoped(org_scope(org)):
        Entry.objects.filter(pk=entry.pk).update(
            info={**entry.info, "emissionFactor": Decimal("9")}
        )
    # A changed select is saved but not priced: the stored `type` is.
    response = op(client, "update_entry", update_body(entry, c1_average(type="x")))
    assert response.status_code == 200, response.content
    row = refresh(org, entry)
    assert row.info["type"] == "x"
    assert row.info["emissionFactor"] == Decimal("0.5")
    assert row.emission == Decimal("0.0025")


def test_an_unchanged_approved_entry_is_left_as_it_was(
    client: Client, org: Organization, site: Site, c1: FactorYearSet
) -> None:
    entry = make_protocol_entry(org, site)
    response = op(client, "update_entry", update_body(entry, wire(entry.info)))
    assert response.status_code == 200, response.content
    assert response.json()["result"]["changed"] is False
    assert refresh(org, entry).updated_at == entry.updated_at
    assert audits(org) == []


def test_the_unchanged_check_compares_the_javascript_text(
    client: Client, org: Organization, site: Site, c1: FactorYearSet
) -> None:
    # The column alone would say 0.0025; info.emissions says otherwise, so this is a change.
    entry = make_protocol_entry(org, site)
    with scoped(org_scope(org)):
        Entry.objects.filter(pk=entry.pk).update(
            info={**entry.info, "emissions": Decimal("0.0025000000001")}
        )
    response = op(client, "update_entry", update_body(entry, wire(entry.info)))
    assert response.json()["result"]["changed"] is True
    assert refresh(org, entry).info["emissions"] == Decimal("0.0025")


def test_update_keeps_to_the_code_family(
    client: Client, org: Organization, site: Site, c1: FactorYearSet
) -> None:
    c_row = make_protocol_entry(org, site)
    q_row = make_entry(org, site)
    problem(
        op(client, "update_entry", update_body(c_row, c1_average(), questionCode="C2")),
        404,
        "Entry not found",
    )
    problem(
        op(client, "update_entry", update_body(q_row, c1_average(), questionCode="C1")),
        404,
        "Entry not found",
    )
    problem(
        op(client, "update_entry", update_body(c_row, c1_average(), questionCode="c1")),
        404,
        "Entry not found",
    )


def test_update_dry_run_saves_nothing(
    client: Client, org: Organization, site: Site, c1: FactorYearSet
) -> None:
    entry = make_protocol_entry(org, site)
    response = op(client, "update_entry", update_body(entry, c1_average(consumption=10)), dry=True)
    assert response.status_code == 200, response.content
    assert response.json()["result"]["entries"][0]["emission"] == "0.0050000000"
    assert refresh(org, entry).emission == Decimal("0.0025")
    assert audits(org) == []


def test_a_c_row_in_review_is_locked(signed_in: SignIn, c1: FactorYearSet) -> None:
    org = make_org(maker_checker_enabled=True)
    site = make_site(org)
    entry = make_protocol_entry(org, site, approval_status="review")
    client = signed_in(make_user(org, role="org_admin"))
    lock = (
        "Entries waiting for approval cannot be edited or deleted until an org admin approves "
        "or rejects them."
    )
    problem(op(client, "update_entry", update_body(entry, c1_average())), 409, lock)
    problem(op(client, "delete_entry", {"entryId": str(entry.pk), "questionCode": "C1"}), 409, lock)


def test_a_rejected_c_row_saved_again_goes_back_to_review(
    signed_in: SignIn, c1: FactorYearSet
) -> None:
    org = make_org(maker_checker_enabled=True)
    site = make_site(org)
    entry = make_protocol_entry(org, site, approval_status="rejected")
    manager = make_user(org, role="manager")
    assign_sites(manager, site)
    client = signed_in(manager)
    response = op(client, "update_entry", update_body(entry, c1_average(consumption=10)))
    assert response.status_code == 200, response.content
    assert refresh(org, entry).approval_status == "review"


def test_another_orgs_c_row_is_not_found(client: Client, c1: FactorYearSet) -> None:
    other = make_org()
    entry = make_protocol_entry(other, make_site(other))
    problem(op(client, "update_entry", update_body(entry, c1_average())), 404, "Entry not found")
    for code in ("C1", None):
        problem(
            op(client, "delete_entry", {"entryId": str(entry.pk), "questionCode": code}),
            404,
            "Entry not found",
        )
    problem(
        op(client, "bulk_delete_entries", {"entryIds": [str(entry.pk)], "questionCode": "C1"}),
        404,
        "Entries not found",
    )


# Delete (E4, E5)


def test_delete_soft_deletes_a_c_row_under_its_object_type(
    client: Client, org: Organization, site: Site
) -> None:
    entry = make_protocol_entry(org, site)
    response = op(client, "delete_entry", {"entryId": str(entry.pk), "questionCode": "C1"})
    assert response.status_code == 200, response.content
    assert response.json()["result"]["deleted"] == 1
    assert refresh(org, entry).deleted_at is not None
    [audit] = audits(org)
    assert (audit.action, audit.object_type, audit.object_id) == ("delete", PROTOCOL, entry.pk)
    assert audit.summary.startswith("Deleted Category 1: Purchased Goods & Services")


def test_delete_picks_the_family_by_the_code_and_tries_both_without_one(
    client: Client, org: Organization, site: Site
) -> None:
    c_row = make_protocol_entry(org, site)
    q_row = make_entry(org, site)
    for entry, code in ((c_row, "Q2"), (q_row, "C1")):
        problem(
            op(client, "delete_entry", {"entryId": str(entry.pk), "questionCode": code}),
            404,
            "Entry not found",
        )
    response = op(client, "delete_entry", {"entryId": str(c_row.pk)})
    assert response.json()["result"]["deleted"] == 1


def test_delete_checks_the_protocol_feature(client: Client, org: Organization, site: Site) -> None:
    entry = make_protocol_entry(org, site)
    disable(org, "ghg.scope3.protocol")
    problem(
        op(client, "delete_entry", {"entryId": str(entry.pk), "questionCode": "C1"}),
        403,
        "Feature unavailable",
    )


def test_bulk_delete_reaches_c_rows_only_with_a_c_code(
    client: Client, org: Organization, site: Site
) -> None:
    rows = [make_protocol_entry(org, site), make_protocol_entry(org, site, question_code="C2")]
    ids = [str(r.pk) for r in rows]
    problem(op(client, "bulk_delete_entries", {"entryIds": ids}), 404, "Entries not found")
    mixed = [*ids, str(make_entry(org, site).pk)]
    problem(
        op(client, "bulk_delete_entries", {"entryIds": mixed, "questionCode": "C1"}),
        404,
        "Some selected entries could not be deleted",
    )
    dry = op(client, "bulk_delete_entries", {"entryIds": ids, "questionCode": "C1"}, dry=True)
    assert dry.json()["result"]["deleted"] == 2
    assert all(r.deleted_at is None for r in entries(org))
    response = op(client, "bulk_delete_entries", {"entryIds": ids, "questionCode": "c2"})
    assert response.status_code == 200, response.content
    assert response.json()["result"]["deleted"] == 2
    assert [a.object_type for a in audits(org)] == [PROTOCOL, PROTOCOL]


def test_bulk_delete_checks_the_protocol_feature(
    client: Client, org: Organization, site: Site
) -> None:
    entry = make_protocol_entry(org, site)
    disable(org, "ghg.scope3.protocol")
    problem(
        op(client, "bulk_delete_entries", {"entryIds": [str(entry.pk)], "questionCode": "C1"}),
        403,
        "Feature unavailable",
    )


# Skip (E7)


def test_skip_writes_a_c_skip_row(
    client: Client, org: Organization, site: Site, c1: FactorYearSet
) -> None:
    skip = {"siteId": str(site.pk), "month": 1, "year": YEAR, "questionCode": "C1", "remark": None}
    response = op(client, "skip_entry", skip)
    assert response.status_code == 200, response.content
    assert response.json()["result"]["changed"] is True
    [row] = entries(org)
    assert (row.question_code, row.scope, row.emission) == ("C1", "3-ghg", None)
    assert row.info == {
        "status": "skipped",
        "skipRemark": None,
        "questionCode": "C1",
        "formVersion": "1.0.0",
    }
    [audit] = audits(org)
    assert (audit.action, audit.object_type) == ("skip", PROTOCOL)


def test_skip_ignores_the_methodology(client: Client, org: Organization, site: Site) -> None:
    make_protocol_entry(org, site, info={**c1_supplier(), "emissions": Decimal("0.25")})
    skip = {"siteId": str(site.pk), "month": 1, "year": YEAR, "questionCode": "C1"}
    response = op(client, "skip_entry", skip)
    assert response.json()["result"]["changed"] is False
    assert len(entries(org)) == 1


def test_skip_of_a_c_code_does_not_see_q_rows(
    client: Client, org: Organization, site: Site
) -> None:
    make_entry(org, site, month=1, year=YEAR)
    skip = {"siteId": str(site.pk), "month": 1, "year": YEAR, "questionCode": "C1"}
    assert op(client, "skip_entry", skip).json()["result"]["changed"] is True
    # Without a published set there is no form version, as today's null config gives.
    [skipped] = [r for r in entries(org) if r.question_code == "C1"]
    assert skipped.info["formVersion"] is None


# Bulk create (E8)


def bulk(site: Site, rows: list[dict[str, Any]], **over: Any) -> dict[str, Any]:
    return {
        "siteId": str(site.pk),
        "month": 1,
        "year": YEAR,
        "questionCode": "C1",
        "entries": rows,
        **over,
    }


def test_bulk_stores_named_keys_only(
    client: Client, org: Organization, site: Site, c1: FactorYearSet
) -> None:
    import_id = "0193c1a2-0000-7000-8000-000000000001"
    response = op(
        client,
        "bulk_create_entries",
        bulk(site, [c1_average(), c1_supplier()], importId=import_id),
    )
    assert response.status_code == 200, response.content
    assert response.json()["result"]["total"] == 2
    first, second = entries(org)
    assert first.info == {
        **c1_average(),
        "emissionFactor": Decimal("0.5"),
        "emissionSource": "epa",
        "emissionSourceLabel": "EPA",
        "emissions": Decimal("0.0025"),
        "unitLabel": "kg",
    }
    assert "emissions_supplier_specific_method" not in second.info
    assert (first.import_id, first.scope) == (UUID(import_id), "3-ghg")
    assert second.emission == Decimal("0.25")
    assert [(a.object_type, a.source) for a in audits(org)] == [
        (PROTOCOL, "bulk_import"),
        (PROTOCOL, "bulk_import"),
    ]


def test_bulk_stops_at_the_first_calculation_error(
    client: Client, org: Organization, site: Site, c1: FactorYearSet
) -> None:
    rows = [c1_average(), c1_average(type="x", loop="y")]
    result = problem(
        op(client, "bulk_create_entries", bulk(site, rows, rowIndices=[4, 7])),
        422,
        "Emission calculation failed",
    )
    assert result["errors"] == [
        {"field": "entries.7", "message": "Emission factor not found for key: x.y"}
    ]
    assert entries(org) == []


def test_bulk_dry_run_saves_nothing(
    client: Client, org: Organization, site: Site, c1: FactorYearSet
) -> None:
    response = op(client, "bulk_create_entries", bulk(site, [c1_average()]), dry=True)
    assert response.status_code == 200, response.content
    assert response.json()["result"]["results"][0]["entry"]["emission"] == "0.0025000000"
    assert entries(org) == []
    assert audits(org) == []


def test_bulk_needs_the_protocol_feature(client: Client, org: Organization, site: Site) -> None:
    disable(org, "ghg.scope3.protocol")
    problem(
        op(client, "bulk_create_entries", bulk(site, [c1_average()])), 403, "Feature unavailable"
    )


# Sites (sites.md "Delete site", "Lock", "Unlock")


def test_a_locked_sites_c_rows_are_not_found(
    client: Client, org: Organization, site: Site, c1: FactorYearSet
) -> None:
    entry = make_protocol_entry(org, site)
    with scoped(org_scope(org)):
        Site.objects.filter(pk=site.pk).update(status=SiteStatus.LOCKED)
    problem(op(client, "update_entry", update_body(entry, c1_average())), 404, "Entry not found")
    problem(
        op(client, "delete_entry", {"entryId": str(entry.pk), "questionCode": "C1"}),
        404,
        "Entry not found",
    )


def test_deleting_a_site_deletes_its_c_rows(signed_in: SignIn, org: Organization) -> None:
    site = make_site(org)
    c_row = make_protocol_entry(org, site)
    q_row = make_entry(org, site)
    client = signed_in(make_user(org, role="org_admin"))
    response = post_json(client, DELETE, {"siteId": str(site.pk)})
    assert response.status_code == 200, response.content
    with scoped(Scope(kind="platform")):
        gone = Entry.objects.filter(pk__in=[c_row.pk, q_row.pk], deleted_at__isnull=False)
        assert gone.count() == 2


def test_unlocking_with_maker_checker_off_catches_c_rows_up(signed_in: SignIn) -> None:
    org = make_org(site_limit=2)
    site = make_site(org, status="locked", name="Chakan")
    review = make_protocol_entry(org, site, approval_status="review")
    rejected = make_protocol_entry(org, site, approval_status="rejected")
    response = post_json(
        super_admin_client(signed_in), UNLOCK, {"siteId": str(site.id), "orgId": str(org.id)}
    )
    assert response.status_code == 200, response.content
    with scoped(Scope(kind="platform")):
        rows = {r.pk: r for r in Entry.objects.filter(org_id=org.pk)}
    assert rows[review.pk].approval_status == "approved"
    assert rows[rejected.pk].deleted_at is not None
    by_action = {a.action: a for a in audits(org)}
    assert by_action["maker_checker_disabled_delete"].object_type == PROTOCOL
    assert by_action["maker_checker_unlock_approve"].object_type == PROTOCOL
    assert by_action["maker_checker_disabled_delete"].summary.startswith(
        "Deleted Category 1: Purchased Goods & Services · Chakan"
    )
