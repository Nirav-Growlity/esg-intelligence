"""India CEA financial-year rows: create, update and remove (factors.md, Operations 9 to 11,
edge cases 12 to 15). They take effect at once, so the lookup sees them without a publish."""

import uuid
from collections.abc import Callable
from decimal import Decimal
from typing import Any

import pytest
from django.test import Client

from accounts.models import User
from audit.models import AuditLog
from factors.lookup import resolve
from factors.models import DatedFactor, Method
from tenancy.scope import Scope, scoped
from tests.conftest import post_json
from tests.factories import cea, fy, make_set, make_user

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]

BASE = "/api/v1/factors"
NEW = {
    "periodKey": "FY2030-31",
    "factor": "0.6",
    "fromMonth": 4,
    "fromYear": 2030,
    "toMonth": 3,
    "toYear": 2031,
}
INDIA = {"country_india": {"kwh": ("kWh", {"defra": ("Defra", "0.5")})}}


def super_admin() -> User:
    return make_user(None, role="", platform_role="super_admin")


def send(client: Client, action: str, body: dict[str, Any], *, dry: bool = False) -> Any:
    return post_json(client, f"{BASE}/{action}{'?dryRun=true' if dry else ''}", body)


def rows() -> list[DatedFactor]:
    return list(DatedFactor.objects.order_by("from_year", "from_month"))


def audit_rows() -> list[AuditLog]:
    with scoped(Scope(kind="platform")):
        return list(
            AuditLog.objects.filter(
                module="emission_factors", object_type="exceptional_emission_factors"
            ).order_by("action_at", "id")
        )


def only_audit() -> AuditLog:
    found = audit_rows()
    assert len(found) == 1
    return found[0]


# Create


def test_create_stores_the_row_the_screen_sends(signed_in: SignIn) -> None:
    client = signed_in(super_admin())

    response = send(client, "cea_create", {**NEW, "notes": "  CEA v20  "})

    assert response.status_code == 200, response.content
    (stored,) = rows()
    assert response.json()["result"] == {"id": str(stored.pk)}
    assert (stored.question_code, stored.context_key, stored.unit_key) == (
        "Q4",
        "country_india",
        "kwh",
    )
    assert (stored.source_name, stored.source_code) == (
        "CEA - Central Electricity Authority",
        "cea",
    )
    assert (stored.period_key, stored.factor, stored.active) == ("FY2030-31", Decimal("0.6"), True)
    assert (stored.from_year, stored.from_month, stored.to_year, stored.to_month) == (
        2030,
        4,
        2031,
        3,
    )
    assert stored.notes == "CEA v20"
    listed = client.get(f"{BASE}/cea").json()
    assert [(r["periodKey"], r["factor"]) for r in listed] == [("FY2030-31", "0.6")]


def test_create_writes_one_audit_row_without_an_org(signed_in: SignIn) -> None:
    client = signed_in(super_admin())

    send(client, "cea_create", NEW)

    (stored,) = rows()
    entry = only_audit()
    assert entry.org_id is None
    assert entry.action == "create"
    assert entry.object_id == stored.pk
    assert entry.ques_code == "Q4"
    assert entry.summary == "Added country_india Q4 factor 0.6 kwh for FY2030-31"
    assert entry.new_data is not None
    assert entry.new_data["periodKey"] == "FY2030-31"


def test_create_accepts_an_open_window_and_a_zero_factor(signed_in: SignIn) -> None:
    client = signed_in(super_admin())
    body = {**NEW, "factor": "0", "toMonth": None, "toYear": None}

    response = send(client, "cea_create", body)

    assert response.status_code == 200, response.content
    (stored,) = rows()
    assert (stored.factor, stored.to_month, stored.to_year) == (Decimal("0"), None, None)


@pytest.mark.parametrize(
    ("changes", "detail"),
    [
        ({"periodKey": ""}, "Period key and factor value are required"),
        ({"periodKey": "   "}, "Period key and factor value are required"),
        ({"factor": "-0.1"}, "Factor value must be zero or more"),
        ({"fromMonth": 0}, "Month must be between 1 and 12"),
        ({"fromMonth": 13}, "Month must be between 1 and 12"),
        ({"toMonth": 0}, "Month must be between 1 and 12"),
        ({"toMonth": 13}, "Month must be between 1 and 12"),
        ({"fromYear": 1899}, "Year must be between 1900 and 9999"),
        ({"toMonth": None}, "Give both the end month and the end year, or neither"),
        ({"toYear": None}, "Give both the end month and the end year, or neither"),
        (
            {"toYear": 2030, "toMonth": 3},
            "Validity end date must be after or equal to start date",
        ),
    ],
    ids=[
        "empty period",
        "blank period",
        "negative factor",
        "start month 0",
        "start month 13",
        "end month 0",
        "end month 13",
        "year before 1900",
        "end month without end year",
        "end year without end month",
        "end before start",
    ],
)
def test_create_refuses_invalid_values_and_saves_nothing(
    signed_in: SignIn, changes: dict[str, Any], detail: str
) -> None:
    client = signed_in(super_admin())

    response = send(client, "cea_create", {**NEW, **changes})

    assert response.status_code == 422, response.content
    assert response.json()["detail"] == detail
    assert rows() == []
    assert audit_rows() == []


@pytest.mark.parametrize("factor", ["NaN", "Infinity", "-Infinity"])
def test_create_refuses_a_factor_that_is_not_a_number(signed_in: SignIn, factor: str) -> None:
    client = signed_in(super_admin())

    response = send(client, "cea_create", {**NEW, "factor": factor})

    assert response.status_code == 422, response.content
    assert rows() == []
    assert audit_rows() == []


def test_create_accepts_an_end_in_the_start_month(signed_in: SignIn) -> None:
    client = signed_in(super_admin())

    response = send(client, "cea_create", {**NEW, "toMonth": 4, "toYear": 2030})

    assert response.status_code == 200, response.content


def test_create_refuses_a_second_active_row_for_the_same_period(signed_in: SignIn) -> None:
    client = signed_in(super_admin())
    fy(2030, "0.6")

    # A window far from the first, so only the period name clashes.
    response = send(client, "cea_create", {**NEW, "fromYear": 2040, "toYear": 2041})

    assert response.status_code == 409, response.content
    assert response.json()["type"] == "duplicate_period"
    assert len(rows()) == 1


def test_create_refuses_an_overlapping_window_and_names_the_other_period(
    signed_in: SignIn,
) -> None:
    client = signed_in(super_admin())
    fy(2030, "0.6")

    response = send(
        client,
        "cea_create",
        {**NEW, "periodKey": "Mid year", "fromMonth": 10, "fromYear": 2030, "toYear": 2031},
    )

    assert response.status_code == 409, response.content
    assert response.json()["type"] == "overlapping_period"
    assert "FY2030-31" in response.json()["detail"]
    assert len(rows()) == 1
    assert audit_rows() == []


def test_create_refuses_a_window_inside_an_open_ended_one(signed_in: SignIn) -> None:
    client = signed_in(super_admin())
    cea("Open", "0.5", (2030, 4), (None, None))

    response = send(
        client, "cea_create", {**NEW, "periodKey": "Later", "fromYear": 2040, "toYear": 2041}
    )

    assert response.status_code == 409, response.content
    assert "Open" in response.json()["detail"]


def test_create_accepts_the_month_after_another_window_ends(signed_in: SignIn) -> None:
    client = signed_in(super_admin())
    fy(2030, "0.6")

    response = send(
        client,
        "cea_create",
        {**NEW, "periodKey": "FY2031-32", "fromYear": 2031, "toYear": 2032},
    )

    assert response.status_code == 200, response.content
    assert len(rows()) == 2


def test_a_removed_period_can_be_created_again(signed_in: SignIn) -> None:
    client = signed_in(super_admin())
    created = send(client, "cea_create", NEW).json()["result"]["id"]
    send(client, "cea_deactivate", {"id": created})

    again = send(client, "cea_create", {**NEW, "factor": "0.65"})

    assert again.status_code == 200, again.content
    active = [r for r in rows() if r.active]
    assert [(r.period_key, r.factor) for r in active] == [("FY2030-31", Decimal("0.65"))]
    assert len(rows()) == 2


# Update


def test_update_changes_the_factor_and_says_so_in_the_summary(signed_in: SignIn) -> None:
    client = signed_in(super_admin())
    row = fy(2030, "0.6")

    response = send(client, "cea_update", {"id": str(row.pk), "factor": "0.58"})

    assert response.status_code == 200, response.content
    row.refresh_from_db()
    assert row.factor == Decimal("0.58")
    entry = only_audit()
    assert entry.action == "update"
    assert entry.org_id is None
    assert entry.object_id == row.pk
    assert entry.summary == "Updated country_india Q4 factor for FY2030-31 · 0.6 → 0.58"
    assert entry.old_data is not None
    assert entry.new_data is not None
    assert set(entry.old_data) == set(entry.new_data) == {"factor"}


def test_update_without_a_factor_change_has_no_arrow(signed_in: SignIn) -> None:
    client = signed_in(super_admin())
    row = fy(2030, "0.6")

    send(client, "cea_update", {"id": str(row.pk), "notes": "Checked"})

    row.refresh_from_db()
    assert (row.notes, row.factor) == ("Checked", Decimal("0.6"))
    assert only_audit().summary == "Updated country_india Q4 factor for FY2030-31"


def test_update_leaves_the_window_when_the_keys_are_missing(signed_in: SignIn) -> None:
    client = signed_in(super_admin())
    row = fy(2030, "0.6")

    send(client, "cea_update", {"id": str(row.pk), "factor": "0.7"})

    row.refresh_from_db()
    assert (row.from_year, row.from_month, row.to_year, row.to_month) == (2030, 4, 2031, 3)


def test_update_with_an_explicit_null_end_opens_the_window(signed_in: SignIn) -> None:
    client = signed_in(super_admin())
    row = fy(2030, "0.6")

    response = send(client, "cea_update", {"id": str(row.pk), "toMonth": None, "toYear": None})

    assert response.status_code == 200, response.content
    row.refresh_from_db()
    assert (row.to_year, row.to_month) == (None, None)
    # An open window now covers any later month, so the lookup finds it.
    make_set("Q4", 2040, INDIA)
    found = resolve(Method.DEFRA, "Q4", 2040, 12)
    assert found is not None
    assert found.factors["country_india"]["kwh"]["source"]["cea"]["factor"] == Decimal("0.6")


def test_update_trims_the_period_key(signed_in: SignIn) -> None:
    client = signed_in(super_admin())
    row = fy(2030, "0.6")

    send(client, "cea_update", {"id": str(row.pk), "periodKey": "  FY2030-31 revised  "})

    row.refresh_from_db()
    assert row.period_key == "FY2030-31 revised"


@pytest.mark.parametrize(
    ("changes", "detail"),
    [
        ({"fromMonth": 0}, "Month must be between 1 and 12"),
        ({"toMonth": 13}, "Month must be between 1 and 12"),
        ({"factor": "-1"}, "Factor value must be zero or more"),
        ({"periodKey": "  "}, "Period key and factor value are required"),
        ({"periodKey": None}, "Period key and factor value are required"),
        ({"factor": None}, "Period key and factor value are required"),
        ({"toYear": None}, "Give both the end month and the end year, or neither"),
        ({"toMonth": None}, "Give both the end month and the end year, or neither"),
        (
            {"toYear": 2030, "toMonth": 3},
            "Validity end date must be after or equal to start date",
        ),
        (
            {"fromYear": 2031, "fromMonth": 4},
            "Validity end date must be after or equal to start date",
        ),
    ],
    ids=[
        "start month 0",
        "end month 13",
        "negative factor",
        "blank period",
        "null period",
        "null factor",
        "end month without end year",
        "end year without end month",
        "end before start",
        "start moved past the end",
    ],
)
def test_update_runs_every_check_and_leaves_the_row(
    signed_in: SignIn, changes: dict[str, Any], detail: str
) -> None:
    client = signed_in(super_admin())
    row = fy(2030, "0.6")

    response = send(client, "cea_update", {"id": str(row.pk), **changes})

    assert response.status_code == 422, response.content
    assert response.json()["detail"] == detail
    row.refresh_from_db()
    assert (row.period_key, row.factor, row.from_month, row.to_year) == (
        "FY2030-31",
        Decimal("0.6"),
        4,
        2031,
    )
    assert audit_rows() == []


def test_update_refuses_a_window_that_overlaps_another_row(signed_in: SignIn) -> None:
    client = signed_in(super_admin())
    fy(2030, "0.6")
    second = fy(2031, "0.58")

    response = send(client, "cea_update", {"id": str(second.pk), "fromMonth": 12, "fromYear": 2030})

    assert response.status_code == 409, response.content
    assert response.json()["type"] == "overlapping_period"
    assert "FY2030-31" in response.json()["detail"]
    second.refresh_from_db()
    assert (second.from_year, second.from_month) == (2031, 4)


def test_update_may_keep_its_own_window_and_period(signed_in: SignIn) -> None:
    client = signed_in(super_admin())
    row = fy(2030, "0.6")

    response = send(
        client,
        "cea_update",
        {"id": str(row.pk), "periodKey": "FY2030-31", "fromMonth": 4, "fromYear": 2030},
    )

    assert response.status_code == 200, response.content


def test_update_refuses_the_period_name_of_another_active_row(signed_in: SignIn) -> None:
    client = signed_in(super_admin())
    fy(2030, "0.6")
    second = fy(2031, "0.58")

    response = send(client, "cea_update", {"id": str(second.pk), "periodKey": "FY2030-31"})

    assert response.status_code == 409, response.content
    assert response.json()["type"] == "duplicate_period"


def test_update_may_take_the_period_name_of_a_removed_row(signed_in: SignIn) -> None:
    client = signed_in(super_admin())
    fy(2030, "0.6", active=False)
    second = fy(2031, "0.58")

    response = send(client, "cea_update", {"id": str(second.pk), "periodKey": "FY2030-31"})

    assert response.status_code == 200, response.content


# Remove


def test_deactivate_removes_the_row_from_the_list_and_audits_it(signed_in: SignIn) -> None:
    client = signed_in(super_admin())
    row = fy(2030, "0.6")

    response = send(client, "cea_deactivate", {"id": str(row.pk)})

    assert response.status_code == 200, response.content
    row.refresh_from_db()
    assert row.active is False
    assert client.get(f"{BASE}/cea").json() == []
    entry = only_audit()
    assert entry.action == "delete"
    assert entry.org_id is None
    assert entry.object_id == row.pk
    assert entry.summary == "Removed country_india Q4 factor 0.6 for FY2030-31"
    assert entry.old_data is not None
    assert entry.old_data["periodKey"] == "FY2030-31"


@pytest.mark.parametrize("action", ["cea_update", "cea_deactivate"])
def test_a_missing_row_is_404(signed_in: SignIn, action: str) -> None:
    client = signed_in(super_admin())

    response = send(client, action, {"id": str(uuid.uuid4()), "factor": "1"})

    assert response.status_code == 404, response.content
    assert response.json()["detail"] == "CEA factor not found"
    assert audit_rows() == []


@pytest.mark.parametrize("action", ["cea_update", "cea_deactivate"])
def test_a_removed_row_is_404(signed_in: SignIn, action: str) -> None:
    client = signed_in(super_admin())
    row = fy(2030, "0.6", active=False)

    response = send(client, action, {"id": str(row.pk), "factor": "1"})

    assert response.status_code == 404, response.content
    assert audit_rows() == []


@pytest.mark.parametrize("action", ["cea_update", "cea_deactivate"])
def test_a_dated_factor_of_another_question_is_404(signed_in: SignIn, action: str) -> None:
    client = signed_in(super_admin())
    other = fy(2030, "0.6", question="Q19")

    response = send(client, action, {"id": str(other.pk), "factor": "1"})

    assert response.status_code == 404, response.content
    other.refresh_from_db()
    assert (other.active, other.factor) == (True, Decimal("0.6"))


# A preview changes nothing


def test_a_create_preview_saves_no_row_and_no_audit_row(signed_in: SignIn) -> None:
    client = signed_in(super_admin())

    response = send(client, "cea_create", NEW, dry=True)

    assert response.status_code == 200, response.content
    assert response.json() == {"dryRun": True, "result": {"id": None}}
    assert rows() == []
    assert audit_rows() == []


def test_an_update_preview_leaves_the_row_and_the_audit_log(signed_in: SignIn) -> None:
    client = signed_in(super_admin())
    row = fy(2030, "0.6")

    response = send(client, "cea_update", {"id": str(row.pk), "factor": "0.1"}, dry=True)

    assert response.status_code == 200, response.content
    row.refresh_from_db()
    assert row.factor == Decimal("0.6")
    assert audit_rows() == []


def test_a_deactivate_preview_leaves_the_row_active(signed_in: SignIn) -> None:
    client = signed_in(super_admin())
    row = fy(2030, "0.6")

    response = send(client, "cea_deactivate", {"id": str(row.pk)}, dry=True)

    assert response.status_code == 200, response.content
    row.refresh_from_db()
    assert row.active is True
    assert audit_rows() == []


def test_a_preview_still_reports_a_clash(signed_in: SignIn) -> None:
    client = signed_in(super_admin())
    fy(2030, "0.6")

    response = send(client, "cea_create", NEW, dry=True)

    assert response.status_code == 409, response.content


# The lookup reads the rows at once


def test_the_lookup_picks_up_a_created_row(signed_in: SignIn) -> None:
    client = signed_in(super_admin())
    make_set("Q4", 2031, INDIA)
    before = resolve(Method.DEFRA, "Q4", 2031, month=4)
    assert before is not None
    assert "cea" not in before.factors["country_india"]["kwh"]["source"]

    created = send(
        client,
        "cea_create",
        {
            "periodKey": "FY2031-32",
            "factor": "0.58",
            "fromMonth": 4,
            "fromYear": 2031,
            "toMonth": 3,
            "toYear": 2032,
        },
    )

    assert created.status_code == 200, created.content
    after = resolve(Method.DEFRA, "Q4", 2031, month=4)
    assert after is not None
    assert after.factors["country_india"]["kwh"]["source"]["cea"] == {
        "name": "CEA FY2031-32",
        "factor": Decimal("0.58"),
    }


def test_the_lookup_follows_an_update_and_forgets_a_removed_row(signed_in: SignIn) -> None:
    client = signed_in(super_admin())
    make_set("Q4", 2030, INDIA)
    row = fy(2030, "0.6")

    send(client, "cea_update", {"id": str(row.pk), "factor": "0.58"})
    updated = resolve(Method.DEFRA, "Q4", 2030, month=4)
    send(client, "cea_deactivate", {"id": str(row.pk)})
    removed = resolve(Method.DEFRA, "Q4", 2030, month=4)

    assert updated is not None
    assert updated.factors["country_india"]["kwh"]["source"]["cea"]["factor"] == Decimal("0.58")
    assert removed is not None
    assert "cea" not in removed.factors["country_india"]["kwh"]["source"]


# Legacy rows (an end year with no end month)


def test_a_legacy_row_without_an_end_month_can_still_be_corrected(signed_in: SignIn) -> None:
    legacy = cea("FY2022-23", "0.7", (2022, 4), (2024, None))
    client = signed_in(super_admin())
    response = send(client, "cea_update", {"id": str(legacy.pk), "factor": "0.71"})
    assert response.status_code == 200, response.json()
    legacy.refresh_from_db()
    assert (legacy.factor, legacy.to_year, legacy.to_month) == (Decimal("0.71"), 2024, None)


def test_a_legacy_row_with_an_empty_window_overlaps_nothing(signed_in: SignIn) -> None:
    # Ends before it starts, so the database's window is empty (migration 0002).
    cea("FY2024-25", "0.7", (2024, 4), (2024, None))
    client = signed_in(super_admin())
    body = {
        **NEW,
        "periodKey": "FY2023-26",
        "fromMonth": 1,
        "fromYear": 2023,
        "toYear": 2025,
        "toMonth": 12,
    }
    assert send(client, "cea_create", body).status_code == 200


def test_update_moves_the_dataset_window_with_the_row(signed_in: SignIn) -> None:
    client = signed_in(super_admin())
    created = send(client, "cea_create", NEW).json()["result"]["id"]
    moved = {"id": created, "periodKey": "FY2031-32", "fromYear": 2031, "toYear": 2032}
    assert send(client, "cea_update", moved).status_code == 200
    row = DatedFactor.objects.select_related("dataset").get(pk=created)
    assert (row.dataset.edition, str(row.dataset.valid_from), str(row.dataset.valid_to)) == (
        "FY2031-32",
        "2031-04-01",
        "2032-03-31",
    )
