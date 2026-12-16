"""Made-up GHG Protocol sets and rows for the C1 to C15 entry tests (M5)."""

from decimal import Decimal
from typing import Any

from factors.models import ChoiceItem, ChoiceList, FactorYearSet, Method
from ghg.models import Entry
from orgs.models import Organization
from sites.models import Site
from tenancy.scope import scoped
from tests.factories import org_scope
from tests.test_forms_api import publish

YEAR = 2026
C1_FACTORS = {"t.l": {"kg": ("kg", {"epa": ("EPA", "0.5")})}}
C6_FACTORS = {"domestic.economy.without_rf": {"km": ("passenger.km", {"defra": ("DEFRA", "0.2")})}}


def publish_protocol(code: str, factors: Any = None, year: int = YEAR) -> FactorYearSet:
    return publish(code, year, factors or {}, method=Method.GHGP)


def methodology_options(year_set: FactorYearSet, values: list[str]) -> None:
    """Fills the empty `field:methodology` list `publish` made, as the menu reads it (E12)."""
    choice_list = ChoiceList.objects.get(year_set=year_set, name="field:methodology")
    for position, value in enumerate(values):
        ChoiceItem.objects.create(
            choice_list=choice_list,
            position=position,
            value=value,
            option={"value": value, "label": value.replace("_", " ").title()},
        )


def c1_average(**over: Any) -> dict[str, Any]:
    """5 kg at 0.5 kg CO2e/kg: (5 * 0.5) / 1000 = 0.0025 t."""
    return {
        "methodology": "average_data_method",
        "type": "t",
        "loop": "l",
        "unit": "kg",
        "consumption": 5,
        **over,
    }


def c1_supplier(**over: Any) -> dict[str, Any]:
    """100 kg at a supplier PCF of 2.5: (100 * 2.5) / 1000 = 0.25 t, no factor from the tables."""
    return {
        "methodology": "supplier_specific_method",
        "ss_supplier_name": "Acme",
        "ss_product_name": "Steel",
        "ss_quantity_purchased": 100,
        "ss_unit": "kg",
        "ss_supplier_pcf": 2.5,
        "ss_pcf_unit": "kgCO2e/kg",
        **over,
    }


def c6_air(**over: Any) -> dict[str, Any]:
    """1,000 km for 2 passengers at 0.2: (0.2 * 2000) / 1000 = 0.4 t."""
    return {
        "methodology": "distance_based_method",
        "travel_category": "air",
        "type": "domestic",
        "class": "economy",
        "air_type": "without_rf",
        "unit": "km",
        "no_of_passenger": 2,
        "origin_airport": "BOM",
        "destination_airport": "DEL",
        "travel": 1000,
        **over,
    }


def c14_average(**over: Any) -> dict[str, Any]:
    """100 m2 at 200, 1% allocated: 20,000 estimated, 200 allocated, no /1000."""
    return {
        "methodology": "average_data_method",
        "ad_franchise_name": "North",
        "ad_franchise_type": "Retail",
        "ad_method": "Floor Area Method",
        "ad_floor_area": "100",
        "ad_emission_factor": 200,
        "ad_basis_of_factor": "Survey",
        "ad_total_emissions": 1,
        "ad_allocation_basis": "Revenue",
        "ad_allocation_percent": 1,
        **over,
    }


def make_protocol_entry(org: Organization, site: Site, **fields: Any) -> Entry:
    """A saved C1 average-data row (5 kg at 0.5)."""
    values: dict[str, Any] = {
        "question_code": "C1",
        "scope": "3-ghg",
        "month": 1,
        "year": YEAR,
        "info": {
            **c1_average(),
            "emissions": Decimal("0.0025"),
            "emissions_average_data_method": Decimal("0.0025"),
            "emissionFactor": Decimal("0.5"),
            "source": "epa",
            "sourceLabel": "EPA",
            "unitLabel": "kg",
            "emissionSource": "epa",
            "emissionSourceLabel": "EPA",
        },
        "emission": Decimal("0.0025"),
        "approval_status": "approved",
        **fields,
    }
    # The store keeps JSON numbers as Decimal, never float.
    values["info"] = {
        k: Decimal(str(v)) if isinstance(v, float) else v for k, v in values["info"].items()
    }
    with scoped(org_scope(org)):
        return Entry.objects.create(org=org, site=site, **values)
