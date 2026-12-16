"""Site fuel calorific values: storage, the lookup the entry calculation uses, and the set and
clear operations with today's access rule (cv-settings-actions.ts)."""

from collections.abc import Callable
from decimal import Decimal
from typing import Any

import pytest
from django.db import IntegrityError
from django.test import Client
from django.utils import timezone

from audit.models import AuditLog
from ghg.calc import energy
from ghg.models import Entry
from orgs.models import FeatureAccess, Organization
from sites.cv_overrides import cv_override_for, merged_overrides
from sites.models import Site, SiteFuelCvOverride
from tenancy.scope import Scope, scoped
from tests.conftest import post_json
from tests.factories import (
    make_cv_override,
    make_entry,
    make_org,
    make_site,
    make_user,
    org_scope,
)
from tests.test_forms_api import publish

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
SET = "/api/v1/intensity/set_fuel_cv_override"
CLEAR = "/api/v1/intensity/clear_fuel_cv_override"
LIST = "/api/v1/intensity/fuel-cv-overrides"
GAS = "gaseous_fuels_natural_gas"
REFUSED = "Unauthorized access to site"


@pytest.fixture
def org() -> Organization:
    return make_org()


@pytest.fixture
def site(org: Organization) -> Site:
    return make_site(org)


@pytest.fixture
def client(signed_in: SignIn, org: Organization) -> Client:
    # No role or site assignment is needed today.
    return signed_in(make_user(org, role="user"))


def rows() -> list[SiteFuelCvOverride]:
    with scoped(Scope(kind="platform")):
        return list(SiteFuelCvOverride.objects.order_by("created_at"))


def body(site: Site, **over: Any) -> dict[str, Any]:
    return {
        "siteId": str(site.pk),
        "fuelTypeKey": GAS,
        "unit": "cubic_metres",
        "netCvValue": 0.04,
        **over,
    }


# The lookup


def test_cv_override_for_gives_the_calculation_shape(site: Site) -> None:
    make_cv_override(site, net_cv_value=Decimal("0.04"), gross_cv_value=Decimal("0"))

    with scoped(org_scope(site.org)):
        found = cv_override_for(site.pk, GAS, "cubic_metres")
        other_unit = cv_override_for(site.pk, GAS, "tonnes")
        not_text = cv_override_for(site.pk, 7, "cubic_metres")

    assert found == {"netCV": Decimal("0.040000"), "grossCV": Decimal("0.000000")}
    assert other_unit is None
    assert not_text is None


def test_the_entry_energy_uses_the_override(site: Site) -> None:
    make_cv_override(site, net_cv_value=Decimal("0.04"), gross_cv_value=Decimal("0.045"))
    payload = {"type": GAS, "unit": "cubic_metres", "consumption": "1000"}

    with scoped(org_scope(site.org)):
        present, result = energy.stationary(payload, cv_override_for(site.pk, GAS, "cubic_metres"))

    assert present
    assert result is not None
    assert result["energy_gj"] == Decimal(40)
    assert result["energy_gross_cv"]["gj"] == Decimal(45)


def test_merged_overrides_let_the_later_site_win(org: Organization) -> None:
    a, b = make_site(org), make_site(org)
    make_cv_override(a, net_cv_value=Decimal(1))
    make_cv_override(b, net_cv_value=Decimal(2))
    make_cv_override(a, unit="tonnes", net_cv_value=Decimal(3))

    with scoped(org_scope(org)):
        merged = merged_overrides([a.pk, b.pk, a.pk])

    assert merged[f"{GAS}:cubic_metres"]["netCV"] == Decimal(2)
    assert merged[f"{GAS}:tonnes"]["netCV"] == Decimal(3)


def test_an_override_cannot_point_at_another_orgs_site(org: Organization) -> None:
    foreign = make_site(make_org())

    with (
        scoped(org_scope(org)),
        pytest.raises(IntegrityError, match="fuel_cv_override_site_same_org"),
    ):
        SiteFuelCvOverride.objects.create(
            org=org, site=foreign, fuel_type_key=GAS, unit="kg", net_cv_value=Decimal(1)
        )


# Set and clear


def test_set_creates_then_replaces(client: Client, site: Site) -> None:
    created = post_json(client, SET, body(site, grossCvValue=0.05))
    replaced = post_json(client, SET, body(site, netCvValue=0.041))

    assert created.json() == {"dryRun": False, "result": {"ok": True}}
    assert replaced.status_code == 200
    [row] = rows()
    assert (row.net_cv_value, row.gross_cv_value) == (Decimal("0.041"), None)
    with scoped(Scope(kind="platform")):
        actions = list(
            AuditLog.objects.filter(object_type="site_fuel_cv_overrides")
            .order_by("action_at")
            .values_list("action", flat=True)
        )
    assert actions == ["create", "update"]


def test_set_dry_run_saves_nothing(client: Client, site: Site) -> None:
    response = post_json(client, f"{SET}?dryRun=true", body(site))

    assert response.json()["dryRun"] is True
    assert rows() == []


def test_clear_removes_the_override(client: Client, site: Site) -> None:
    make_cv_override(site)

    response = post_json(
        client, CLEAR, {"siteId": str(site.pk), "fuelTypeKey": GAS, "unit": "cubic_metres"}
    )
    missing = post_json(
        client, CLEAR, {"siteId": str(site.pk), "fuelTypeKey": GAS, "unit": "cubic_metres"}
    )

    assert response.status_code == 200
    assert rows() == []
    # Today a missing value is a silent success; nothing changed, so no audit row.
    assert missing.status_code == 200
    with scoped(Scope(kind="platform")):
        actions = list(
            AuditLog.objects.filter(object_type="site_fuel_cv_overrides").values_list(
                "action", flat=True
            )
        )
    assert actions == ["delete"]


@pytest.mark.parametrize("feature", ["ghg", "dashboards.environment.energy"])
def test_both_features_must_be_on(
    client: Client, org: Organization, site: Site, feature: str
) -> None:
    with scoped(org_scope(org)):
        FeatureAccess.objects.create(org=org, feature_key=feature, state="locked")

    response = post_json(client, SET, body(site))

    assert response.status_code == 403
    assert response.json()["detail"] == REFUSED
    assert client.get(LIST, {"siteId": str(site.pk)}).status_code == 403


def test_another_orgs_or_a_locked_site_is_refused(client: Client, org: Organization) -> None:
    for target in (make_site(make_org()), make_site(org, status="locked")):
        response = post_json(client, SET, body(target))
        assert response.status_code == 403
        assert response.json()["detail"] == REFUSED
    assert rows() == []


def test_staff_are_refused(signed_in: SignIn, site: Site) -> None:
    staff = signed_in(make_user(None, platform_role="super_admin"))

    assert post_json(staff, SET, body(site)).status_code == 403


def test_out_of_range_values_are_refused(client: Client, site: Site) -> None:
    response = post_json(client, SET, body(site, netCvValue=1_000_000))

    assert response.status_code == 422


def test_list_the_sites_overrides(client: Client, site: Site) -> None:
    make_cv_override(site, unit="tonnes", net_cv_value=Decimal("45.7"))
    make_cv_override(site)
    make_cv_override(make_site(site.org))

    items = client.get(LIST, {"siteId": str(site.pk)}).json()["items"]

    assert [(i["unit"], Decimal(i["netCvValue"])) for i in items] == [
        ("cubic_metres", Decimal("0.038")),
        ("tonnes", Decimal("45.7")),
    ]


# Entry pricing reads the override (calculate-emission.ts:79)

YEAR = 2025
GAS_FACTORS = {GAS: {"cubic_metres": ("cubic metres", {"defra": ("DEFRA 2025", "2")})}}


def create_q1(client: Client, site: Site, consumption: int = 1000) -> Any:
    return post_json(
        client,
        "/api/v1/ghg/create_entry",
        {
            "siteId": str(site.pk),
            "month": 1,
            "year": YEAR,
            "questionCode": "Q1",
            "formPayload": {"type": GAS, "unit": "cubic_metres", "consumption": consumption},
        },
    )


def stored_q1(site: Site) -> list[Entry]:
    with scoped(org_scope(site.org)):
        return list(
            Entry.objects.filter(site_id=site.pk, question_code="Q1").order_by("created_at")
        )


def test_a_q1_entry_takes_the_sites_calorific_value_for_energy_only(
    signed_in: SignIn, org: Organization, site: Site
) -> None:
    publish("Q1", YEAR, GAS_FACTORS)
    admin = signed_in(make_user(org, role="org_admin"))
    plain = create_q1(admin, site)
    make_cv_override(site, net_cv_value=Decimal("0.04"), gross_cv_value=Decimal("0.045"))
    custom = create_q1(admin, site)

    assert plain.status_code == 200, plain.content
    assert custom.status_code == 200, custom.content
    before, after = stored_q1(site)
    assert before.info["energy"]["energy_net_cv"]["cv_factor"] == Decimal("0.036682")
    assert after.info["energy"]["energy_gj"] == Decimal(40)
    assert after.info["energy"]["energy_gross_cv"]["gj"] == Decimal(45)
    assert after.emission == before.emission


def test_an_update_and_a_bulk_row_take_it_too(
    signed_in: SignIn, org: Organization, site: Site
) -> None:
    publish("Q1", YEAR, GAS_FACTORS)
    admin = signed_in(make_user(org, role="org_admin"))
    assert create_q1(admin, site).status_code == 200
    make_cv_override(site, net_cv_value=Decimal("0.05"))
    [entry] = stored_q1(site)

    updated = post_json(
        admin,
        "/api/v1/ghg/update_entry",
        {
            "entryId": str(entry.pk),
            "questionCode": "Q1",
            "year": YEAR,
            "formPayload": {"type": GAS, "unit": "cubic_metres", "consumption": 100},
        },
    )
    bulk = post_json(
        admin,
        "/api/v1/ghg/bulk_create_entries",
        {
            "siteId": str(site.pk),
            "month": 2,
            "year": YEAR,
            "questionCode": "Q1",
            "entries": [{"type": GAS, "unit": "cubic_metres", "consumption": 10}],
        },
    )

    assert updated.status_code == 200, updated.content
    assert bulk.status_code == 200, bulk.content
    first, second = stored_q1(site)
    assert first.info["energy"]["energy_gj"] == Decimal(5)
    assert second.info["energy"]["energy_gj"] == Decimal("0.5")


# The settings screen: its list (getFuelCVSettingsForSite) and its batch save


SETTINGS = "/api/v1/intensity/fuel-cv-settings"
SAVE_ALL = "/api/v1/intensity/save_fuel_cv_settings"


def q1(site: Site, fuel: str, unit: str, **fields: Any) -> Entry:
    return make_entry(
        site.org,
        site,
        question_code="Q1",
        info={"type": fuel, "unit": unit, "consumption": "1"},
        **fields,
    )


def test_settings_list_the_fuels_the_sites_q1_entries_use(client: Client, site: Site) -> None:
    for _ in range(2):
        q1(site, GAS, "cubic_metres")
    q1(site, "liquid_fuels_diesel_average_biofuel_blend", "litres", approval_status="pending")
    q1(site, GAS, "kwh")  # an energy unit needs no calorific value
    q1(site, "not_a_fuel", "litres")
    q1(site, "liquid_fuels_diesel_average_biofuel_blend", "cubic_metres")  # no table value
    q1(site, GAS, "tonnes", deleted_at=timezone.now())
    make_entry(site.org, site, info={"type": GAS, "unit": "tonnes"})  # a Q2
    make_cv_override(site, net_cv_value=Decimal("0.04"))

    body = client.get(SETTINGS, {"siteId": str(site.pk)}).json()

    assert body["siteName"] == site.name
    assert [
        (i["fuelTypeKey"], i["unit"], i["entryCount"], i["isCustom"]) for i in body["items"]
    ] == [
        (GAS, "cubic_metres", 2, True),
        ("liquid_fuels_diesel_average_biofuel_blend", "litres", 1, False),
    ]
    gas, diesel = body["items"]
    assert gas["fuelName"] == "Natural gas"
    assert gas["unitLabel"] == "GJ/m³"
    assert Decimal(gas["systemNetCv"]) == Decimal("0.036682")
    assert Decimal(gas["customNetCv"]) == Decimal("0.04")
    assert gas["customGrossCv"] is None
    assert diesel["unitLabel"] == "kWh/litre"
    assert diesel["customNetCv"] is None


def test_settings_follow_todays_access_rule(client: Client, org: Organization) -> None:
    for target in (make_site(make_org()), make_site(org, status="locked")):
        response = client.get(SETTINGS, {"siteId": str(target.pk)})
        assert response.status_code == 403
        assert response.json()["detail"] == REFUSED


def test_save_all_applies_each_change_in_order(client: Client, site: Site) -> None:
    make_cv_override(site, unit="tonnes", net_cv_value=Decimal("40"))

    response = post_json(
        client,
        SAVE_ALL,
        {
            "siteId": str(site.pk),
            "updates": [
                {"fuelTypeKey": GAS, "unit": "cubic_metres", "netCvValue": 0.04, "action": "save"},
                {"fuelTypeKey": GAS, "unit": "tonnes", "netCvValue": 45, "action": "delete"},
                {"fuelTypeKey": GAS, "unit": "kg", "action": "delete"},
            ],
        },
    )

    assert response.status_code == 200, response.content
    assert [(r.unit, r.net_cv_value) for r in rows()] == [("cubic_metres", Decimal("0.04"))]
    with scoped(Scope(kind="platform")):
        actions = sorted(
            AuditLog.objects.filter(object_type="site_fuel_cv_overrides").values_list(
                "action", flat=True
            )
        )
    assert actions == ["create", "delete"]


def test_save_all_leaves_saved_entries_as_they_are(client: Client, site: Site) -> None:
    entry = q1(site, GAS, "cubic_metres")

    post_json(
        client,
        SAVE_ALL,
        {
            "siteId": str(site.pk),
            "updates": [
                {"fuelTypeKey": GAS, "unit": "cubic_metres", "netCvValue": 0.04, "action": "save"}
            ],
        },
    )

    [after] = stored_q1(site)
    assert after.info == entry.info
    assert after.updated_at == entry.updated_at


def test_save_all_keeps_the_changes_before_a_failed_one(client: Client, site: Site) -> None:
    # Today each change commits on its own (cv-settings-actions.ts:162-175).
    response = post_json(
        client,
        SAVE_ALL,
        {
            "siteId": str(site.pk),
            "updates": [
                {"fuelTypeKey": GAS, "unit": "cubic_metres", "netCvValue": 0.04, "action": "save"},
                {"fuelTypeKey": GAS, "unit": "tonnes", "action": "save"},
                {"fuelTypeKey": GAS, "unit": "kg", "netCvValue": 0.05, "action": "save"},
            ],
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Failed to save settings"
    assert [(r.unit, r.net_cv_value) for r in rows()] == [("cubic_metres", Decimal("0.04"))]


def test_save_all_failing_on_the_first_change_saves_nothing(client: Client, site: Site) -> None:
    response = post_json(
        client,
        SAVE_ALL,
        {
            "siteId": str(site.pk),
            "updates": [
                {"fuelTypeKey": GAS, "unit": "tonnes", "action": "save"},
                {"fuelTypeKey": GAS, "unit": "kg", "netCvValue": 0.05, "action": "save"},
            ],
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Failed to save settings"
    assert rows() == []


def test_save_all_with_nothing_to_do_succeeds(client: Client, site: Site) -> None:
    response = post_json(client, SAVE_ALL, {"siteId": str(site.pk), "updates": []})

    assert response.status_code == 200


def test_save_all_dry_run_saves_nothing(client: Client, site: Site) -> None:
    response = post_json(
        client,
        f"{SAVE_ALL}?dryRun=true",
        {
            "siteId": str(site.pk),
            "updates": [
                {"fuelTypeKey": GAS, "unit": "cubic_metres", "netCvValue": 0.04, "action": "save"}
            ],
        },
    )

    assert response.json()["dryRun"] is True
    assert rows() == []
