"""`GET /api/v1/intensity/energy-analytics` (ADR 0036): the energy a site used in a month, from
its fuel and electricity entries (getEnergyAnalyticsDataForDateRange.ts)."""

from collections.abc import Callable
from decimal import Decimal
from typing import Any

import pytest
from django.test import Client

from orgs.models import FeatureAccess, Organization
from sites.models import Site
from tenancy.scope import scoped
from tests.factories import (
    assign_sites,
    make_cv_override,
    make_org,
    make_site,
    make_user,
    org_scope,
)
from tests.totals_factories import q_row

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
URL = "/api/v1/intensity/energy-analytics"
GAS = "gaseous_fuels_natural_gas"


@pytest.fixture
def org() -> Organization:
    return make_org()


@pytest.fixture
def site(org: Organization) -> Site:
    return make_site(org, name="Pune Plant")


@pytest.fixture
def client(signed_in: SignIn, org: Organization) -> Client:
    return signed_in(make_user(org, role="org_admin"))


def get(client: Client, site: Site, month: int = 6, year: int = 2025) -> Any:
    return client.get(f"{URL}?siteId={site.pk}&month={month}&year={year}")


def fuel(org: Organization, site: Site, key: str, unit: str, amount: Any, emission: str) -> None:
    q_row(
        org, site, "Q1", emission, month=6, info={"type": key, "unit": unit, "consumption": amount}
    )


def power(org: Organization, site: Site, code: str, kwh: Any, **fields: Any) -> None:
    q_row(org, site, code, "1", **{"month": 6, **fields}, info={"unit": "kwh", "consumption": kwh})


def gj(body: Any, *keys: str) -> list[Decimal]:
    return [Decimal(str(body[key])) for key in keys]


def test_energy_splits_into_renewable_and_non_renewable(
    client: Client, org: Organization, site: Site
) -> None:
    # 1000 m³ at 0.036682 net and 0.040644 gross GJ/m³.
    fuel(org, site, GAS, "cubic_metres", "1000", "2")
    # kWh are net energy only, so they add nothing to the gross total.
    fuel(org, site, GAS, "kwh", "1000", "0.2")
    # 2 t at 20 and 21.978 GJ/t.
    fuel(org, site, "biogas_biogas", "tonnes", "2", "0.5")
    # A blend named after biofuel is still a liquid fuel.
    fuel(org, site, "liquid_fuels_diesel_average_biofuel_blend", "tonnes", "1", "3")
    power(org, site, "Q4", "1000")
    power(org, site, "Q5", "500")
    power(org, site, "Q19", "250")

    body = get(client, site).json()

    assert body["siteName"] == "Pune Plant"
    assert gj(body, "fuelCombustion", "purchasedEnergy", "nonRenewable") == [
        Decimal("83.121"),
        Decimal("5.4"),
        Decimal("88.521"),
    ]
    assert gj(body, "renewableElectricity", "renewableFuels", "renewable") == [
        Decimal("0.9"),
        Decimal("40"),
        Decimal("40.9"),
    ]
    assert gj(body, "totalNet", "totalGross") == [Decimal("129.421"), Decimal("136.445")]
    assert [
        (f["fuelName"], f["category"], f["renewable"], *gj(f, "net", "gross", "emission"))
        for f in body["fuels"]
    ] == [
        (
            "Diesel (average biofuel blend)",
            "Liquid fuels",
            False,
            Decimal("42.839"),
            Decimal("45.545"),
            Decimal(3),
        ),
        (
            "Natural gas",
            "Gaseous fuels",
            False,
            Decimal("40.282"),
            Decimal("40.644"),
            Decimal("2.2"),
        ),
        ("Biogas", "Biogas", True, Decimal(40), Decimal("43.956"), Decimal("0.5")),
    ]


def test_a_gross_only_entry_has_emissions_and_no_energy(
    client: Client, org: Organization, site: Site
) -> None:
    fuel(org, site, GAS, "kwh", "1000", "0.2")
    fuel(org, site, GAS, "kwh_gross_cv", "1000", "0.18")

    body = get(client, site).json()

    assert gj(body, "totalNet", "totalGross") == [Decimal("3.6"), Decimal(0)]
    assert gj(body["fuels"][0], "net", "emission") == [Decimal("3.6"), Decimal("0.38")]


def test_electricity_is_rounded_once_not_per_entry(
    client: Client, org: Organization, site: Site
) -> None:
    # 0.1 kWh is 0.00036 GJ: each rounds to nothing, three of them to 0.001.
    for _ in range(3):
        power(org, site, "Q4", "0.1")

    assert gj(get(client, site).json(), "purchasedEnergy", "totalNet") == [Decimal("0.001")] * 2


def test_the_sites_own_calorific_values_apply(
    client: Client, org: Organization, site: Site
) -> None:
    fuel(org, site, GAS, "cubic_metres", "1000", "2")
    fuel(org, site, "local_biodiesel", "tonnes", "10", "1")
    make_cv_override(
        site,
        fuel_type_key=GAS,
        unit="cubic_metres",
        net_cv_value=Decimal("0.04"),
        gross_cv_value=Decimal("0.05"),
    )
    # A fuel the table lacks has energy only through the site's own value, and its name says
    # whether it is renewable.
    make_cv_override(
        site,
        fuel_type_key="local_biodiesel",
        unit="tonnes",
        net_cv_value=Decimal(30),
        gross_cv_value=None,
    )

    body = get(client, site).json()

    assert gj(body, "fuelCombustion", "renewableFuels", "totalGross") == [
        Decimal(40),
        Decimal(300),
        Decimal(50),
    ]
    assert (body["fuels"][0]["fuelName"], body["fuels"][0]["category"]) == (
        "local_biodiesel",
        "Unknown",
    )
    assert body["customValues"] is True


def test_the_sites_values_are_custom_only_for_a_fuel_in_use(
    client: Client, org: Organization, site: Site
) -> None:
    make_cv_override(site, fuel_type_key=GAS, unit="tonnes", net_cv_value=Decimal(40))
    fuel(org, site, GAS, "cubic_metres", "1000", "2")
    assert get(client, site).json()["customValues"] is False
    fuel(org, site, GAS, "tonnes", "1", "2")
    assert get(client, site).json()["customValues"] is True


def test_fuels_are_named_in_the_readers_language(
    client: Client, org: Organization, site: Site
) -> None:
    fuel(org, site, GAS, "cubic_metres", "1000", "2")
    client.cookies["NEXT_LOCALE"] = "de"
    (row,) = get(client, site).json()["fuels"]
    assert (row["fuelKey"], row["fuelName"]) == (GAS, "Erdgas")


def test_only_the_months_counted_rows_of_the_site(signed_in: SignIn) -> None:
    org = make_org(maker_checker_enabled=True)
    site = make_site(org)
    power(org, site, "Q4", "1000")
    power(org, site, "Q4", "9000", approval_status="review")
    power(org, site, "Q4", "9000", month=7)
    power(org, site, "Q4", "9000", year=2024)
    power(org, make_site(org), "Q4", "9000")

    body = get(signed_in(make_user(org, role="org_admin")), site).json()

    assert gj(body, "totalNet") == [Decimal("3.6")]


def test_a_month_with_nothing_is_all_zero(client: Client, site: Site) -> None:
    body = get(client, site).json()

    assert gj(body, "totalNet", "totalGross", "renewable", "nonRenewable") == [Decimal(0)] * 4
    assert body["fuels"] == []


@pytest.mark.parametrize("key", ["ghg", "dashboards.environment.energy"])
def test_the_page_needs_ghg_and_the_energy_dashboard(
    client: Client, org: Organization, site: Site, key: str
) -> None:
    with scoped(org_scope(org)):
        FeatureAccess.objects.create(org=org, feature_key=key, state="disabled")

    response = get(client, site)

    assert response.status_code == 403
    assert response.json()["detail"] == "Feature unavailable"


def test_another_site_is_out_of_reach(signed_in: SignIn, org: Organization, site: Site) -> None:
    user = make_user(org, role="user")
    assign_sites(user, site)
    client = signed_in(user)

    assert get(client, site).status_code == 200
    assert get(client, make_site(org)).status_code == 403
    assert get(client, make_site(org, status="locked")).status_code == 404
    assert get(client, make_site(make_org())).status_code == 404
    assert get(client, site, month=13).status_code == 422


def test_signed_out_is_401(api: Client, site: Site) -> None:
    assert get(api, site).status_code == 401
