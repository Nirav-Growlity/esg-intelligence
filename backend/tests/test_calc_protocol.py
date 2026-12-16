"""GHG Protocol C1 to C15 (`calculate-ghg-emission.ts`): every category and methodology branch,
the shared factor lookup and its errors, the swallowed lookups, the dispatch edges and the stored
column. Expected results are what today's calculator returns for the same payload and config
(`JSON.stringify` of its result), including the spec's worked examples."""

import json
import re
from decimal import Decimal
from decimal import Decimal as D
from fractions import Fraction
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from ghg import calc
from ghg.calc import NOT_FINITE, CalculationError, jsnum
from ghg.calc.protocol import calculate_protocol, column_value, pick_protocol, resolve_factor
from ghg.forms import load_form
from ghg.validation import FactorLookupError, PickedFactor, pick_factor_ghg

YEAR = 2024


def _sources(factor: Any) -> dict[str, Any]:
    return {"s1": {"name": "DEFRA 2024", "factor": factor}, "s2": {"name": "Other", "factor": "9"}}


FACTORS: dict[str, dict[str, Any]] = {
    "steel.hot": {"kg": {"label": "kilogram", "source": _sources(Decimal("1.85"))}},
    "IN.paper": {"usd": {"label": "US dollar", "source": _sources(Decimal("0.35"))}},
    "IN.machinery": {"usd": {"label": "US dollar", "source": _sources(Decimal("0.42"))}},
    "IN.freight": {"usd": {"source": _sources(Decimal("0.27"))}},
    "IN.travel": {"usd": {"label": "US dollar", "source": _sources(Decimal("0.13"))}},
    "diesel": {
        "litres": {
            "label": "litres",
            "source": {
                "BEIS": {"name": "BEIS", "factor": Decimal("2.68")},
                "s1": {"name": "S1", "factor": Decimal("2.5")},
            },
        }
    },
    "vans.diesel.class_1": {"tonne.km": {"label": "tonne km", "source": _sources(Decimal("0.6"))}},
    "petrol": {"litres": {"label": "litres", "source": _sources(Decimal("2.31"))}},
    "paper.landfill": {"tonnes": {"label": "tonnes", "source": _sources(Decimal("58.4"))}},
    "flights.economy.long_haul": {
        "passenger.km": {"label": "passenger km", "source": _sources(Decimal("0.15"))}
    },
    "UK": {"room_night": {"label": "room night", "source": _sources(Decimal("10.4"))}},
    "ferry.foot": {"passenger.km": {"label": "passenger km", "source": _sources(Decimal("0.019"))}},
    "taxi": {
        "passenger_km": {"label": "passenger km", "source": _sources(Decimal("0.149"))},
        "km": {"label": "km", "source": _sources(Decimal("0.2"))},
    },
    "car.small": {"km": {"label": "km", "source": _sources(Decimal("0.14"))}},
    "bus.local": {"passenger_km": {"label": "passenger km", "source": _sources(Decimal("0.1"))}},
    "hgv.rigid": {
        "tonne.km": {"label": "tonne km", "source": _sources(Decimal("0.1"))},
        "km": {"source": _sources(Decimal("0.9"))},
    },
}


def config(code: str, year: int = YEAR, factors: dict[str, Any] | None = None) -> dict[str, Any]:
    """The real form's fields for the year, made-up factors under it."""
    form = load_form("ghgp", code, year)
    assert form is not None
    chosen = FACTORS if factors is None else factors
    return {
        "fields": form["fields"],
        "emissionFactors": {key: {str(year): units} for key, units in chosen.items()},
    }


def payload(values: dict[str, Any]) -> dict[str, Any]:
    """As the API hands it over: JSON numbers parsed as Decimal."""
    parsed: dict[str, Any] = json.loads(json.dumps(values), parse_float=Decimal)
    return parsed


def run(code: str, values: dict[str, Any], **kwargs: Any) -> calc.ProtocolCalculation:
    category = code.upper() if code[:1] in "cC" else f"C{code}"
    return calc.calculate_protocol(code, YEAR, payload(values), config(category, **kwargs))


# Every branch, as today's calculator answers (key order included).
BRANCHES = [
    (
        "C1",
        {
            "methodology": "average_data_method",
            "type": "steel",
            "loop": "hot",
            "unit": "kg",
            "consumption": 120,
        },
        {
            "emissions": D("0.222"),
            "emissions_average_data_method": D("0.222"),
            "emissionFactor": D("1.85"),
            "source": "s1",
            "sourceLabel": "DEFRA 2024",
            "unitLabel": "kilogram",
        },
    ),
    (
        "C1",
        {
            "methodology": "average_data_method",
            "type": "steel",
            "loop": "hot",
            "unit": "kg",
            "consumption": "",
            "quantity": "0.3",
            "source": "s2",
        },
        {
            "emissions": D("0.0026999999999999997"),
            "emissions_average_data_method": D("0.0026999999999999997"),
            "emissionFactor": D("9"),
            "source": "s2",
            "sourceLabel": "Other",
            "unitLabel": "kilogram",
        },
    ),
    (
        "C1",
        {
            "methodology": "hybrid_method",
            "hb_quantity": 7,
            "hb_partial_supplier_emissions": 0.1,
            "hb_average_ef_missing_stages": 0.2,
        },
        {
            "emissions": D("0.0021000000000000003"),
            "emissions_hybrid_method": D("0.0021000000000000003"),
            "unitLabel": "unit",
        },
    ),
    (
        "C1",
        {
            "methodology": "spend_based_method",
            "sb_purchase_value": 50000,
            "sb_emission_factor": 0.35,
        },
        {"emissions": D("17.5"), "emissions_spend_based_method": D("17.5"), "unitLabel": "tCO2e"},
    ),
    (
        "C1",
        {
            "methodology": "spend_based_method",
            "purchase_value": 1000,
            "sb_fx_rate": 83.2,
            "sb_unit": "usd",
            "sb_country": "IN",
            "sb_product_name": "paper",
        },
        {
            "emissions": D("29.119999999999997"),
            "emissions_spend_based_method": D("29.119999999999997"),
            "emissionFactor": D("0.35"),
            "source": "s1",
            "sourceLabel": "DEFRA 2024",
            "unitLabel": "US dollar",
        },
    ),
    (
        "C1",
        {
            "methodology": "supplier_specific_method",
            "ss_quantity_purchased": 3,
            "ss_supplier_pcf": 0.1,
            "ss_unit": "pieces",
        },
        {
            "emissions": D("0.00030000000000000003"),
            "emissions_supplier_specific_method": D("0.00030000000000000003"),
            "unitLabel": "pieces",
        },
    ),
    (
        "C2",
        {
            "methodology": "average_product_based_method",
            "ap_quantity": 12,
            "ap_emission_factor": 0.7,
        },
        {
            "emissions": D("0.008399999999999998"),
            "emissions_average_product_based_method": D("0.008399999999999998"),
            "unitLabel": "unit",
        },
    ),
    (
        "C2",
        {
            "methodology": "average_spend_based_method",
            "sb_purchase_value": 2000,
            "sb_emission_factor": "0.5",
            "sb_currency": "INR",
        },
        {"emissions": D("1"), "emissions_average_spend_based_method": D("1"), "unitLabel": "INR"},
    ),
    (
        "C2",
        {
            "methodology": "average_spend_based_method",
            "sb_purchase_value": 2000,
            "fx_rate": 1.1,
            "sb_unit": "usd",
            "sb_country": "IN",
            "type": "machinery",
        },
        {
            "emissions": D("0.924"),
            "emissions_average_spend_based_method": D("0.924"),
            "emissionFactor": D("0.42"),
            "source": "s1",
            "sourceLabel": "DEFRA 2024",
            "unitLabel": "US dollar",
        },
    ),
    (
        "C2",
        {
            "methodology": "hybrid_method",
            "hb_supplier_emissions": 100,
            "hb_supplier_portion": 0.3,
            "hb_secondary_emissions": 50,
            "hb_secondary_portion": 0.7,
        },
        {"emissions": D("0.065"), "emissions_hybrid_method": D("0.065"), "unitLabel": "unit"},
    ),
    (
        "C2",
        {
            "methodology": "supplier_specific_method",
            "ss_quantity": 4,
            "ss_cradle_to_gate_emission_factor": 2.5,
        },
        {"emissions": D("10"), "emissions_supplier_specific_method": D("10"), "unitLabel": "unit"},
    ),
    (
        "C3",
        {
            "methodology": "average_data_method",
            "ad_quantity": 100,
            "ad_unit": "litres",
            "ad_fuel_energy_type": "diesel",
            "ad_emission_factor_source": "BEIS",
        },
        {
            "emissions": D("0.268"),
            "emissions_average_data_method": D("0.268"),
            "emissionFactor": D("2.68"),
            "source": "BEIS",
            "sourceLabel": "BEIS",
            "unitLabel": "litres",
        },
    ),
    (
        "C3",
        {
            "methodology": "average_data_method",
            "ad_quantity": 100,
            "ad_unit": "litres",
            "ad_fuel_energy_type": "coal",
            "ad_emission_factor": 0.3,
            "ad_emission_factor_source": "My data",
        },
        {
            "emissions": D("0.03"),
            "emissions_average_data_method": D("0.03"),
            "emissionFactor": D("0.3"),
            "source": "Manual Entry",
            "sourceLabel": "My data",
            "unitLabel": "litres",
        },
    ),
    (
        "C3",
        {"methodology": "supplier_specific_method", "ss_quantity_purchased": 10, "ss_ef": 0.3},
        {
            "emissions": D("0.003"),
            "emissions_supplier_specific_method": D("0.003"),
            "unitLabel": "unit",
        },
    ),
    (
        "C4",
        {
            "methodology": "distance_based_method",
            "db_type": "vans",
            "db_fuel_type": "diesel",
            "db_class": "class_1",
            "db_unit": "tonne.km",
            "db_travel": 120,
            "db_no_of_tonne": 3,
        },
        {
            "emissions": D("0.216"),
            "emissions_distance_based_method": D("0.216"),
            "emissionFactor": D("0.6"),
            "source": "s1",
            "sourceLabel": "DEFRA 2024",
            "unitLabel": "tonne km",
        },
    ),
    (
        "C4",
        {
            "methodology": "fuel_based_method",
            "fb_fuel_type": "petrol",
            "fb_unit": "litres",
            "fb_fuel_consumed": 40,
        },
        {
            "emissions": D("0.09240000000000001"),
            "emissions_fuel_based_method": D("0.09240000000000001"),
            "sourceLabel": "DEFRA 2024",
            "unitLabel": "litres",
        },
    ),
    (
        "C4",
        {
            "methodology": "fuel_based_method",
            "fb_fuel_type": "lpg",
            "fb_unit": "litres",
            "fb_fuel_consumed": 40,
            "fb_emission_factor": 1.5,
        },
        {
            "emissions": D("0.06"),
            "emissions_fuel_based_method": D("0.06"),
            "sourceLabel": "Fuel Based",
            "unitLabel": "litres",
        },
    ),
    (
        "C4",
        {
            "methodology": "spend_based_method",
            "unit": "usd",
            "country": "IN",
            "product_name": "freight",
            "purchase_value": 500,
        },
        {
            "emissions": D("0.135"),
            "emissions_spend_based_method": D("0.135"),
            "emissionFactor": D("0.27"),
            "source": "s1",
            "sourceLabel": "DEFRA 2024",
            "unitLabel": "usd",
        },
    ),
    (
        "C4",
        {
            "methodology": "site_specific_method",
            "ss_total_scope_1": 30,
            "ss_total_scope_2": 20,
            "ss_company_volume": 1,
            "ss_total_volume": 3,
        },
        {
            "emissions": D("0.016666666666666663"),
            "emissions_site_specific_method": D("0.016666666666666663"),
            "unitLabel": "tCO2e",
        },
    ),
    (
        "C4",
        {
            "methodology": "average_data_method",
            "ad_volume_stored": 10,
            "ad_storage_duration": 3,
            "ad_storage_ef": 0.1,
        },
        {
            "emissions": D("0.003"),
            "emissions_average_data_method": D("0.003"),
            "emissionFactor": D("0.1"),
            "unitLabel": "unit",
        },
    ),
    (
        "C5",
        {
            "methodology": "average_data_method",
            "ad_quantity_of_waste": 10,
            "ad_treatment_percentage": 0.4,
            "ad_emission_factor": 580,
        },
        {"emissions": D("2.32"), "emissions_average_data_method": D("2.32"), "unitLabel": "tCO2e"},
    ),
    (
        "C5",
        {
            "methodology": "average_data_method",
            "ad_quantity_of_waste": 10,
            "ad_treatment_percentage": 40,
            "ad_emission_factor": 580,
        },
        {"emissions": D("232"), "emissions_average_data_method": D("232"), "unitLabel": "tCO2e"},
    ),
    (
        "C5",
        {
            "methodology": "average_data_method",
            "ad_quantity_of_waste": 10,
            "ad_emission_factor": 580,
        },
        {"emissions": D("5.8"), "emissions_average_data_method": D("5.8"), "unitLabel": "tCO2e"},
    ),
    (
        "C5",
        {
            "methodology": "average_data_method",
            "ad_quantity_of_waste": 10,
            "ad_treatment_percentage": "",
            "ad_emission_factor": 580,
        },
        {"emissions": D("0"), "emissions_average_data_method": D("0"), "unitLabel": "tCO2e"},
    ),
    (
        "C5",
        {
            "methodology": "supplier_specific_method",
            "ss_supplier_scope_1_waste_emissions": 0.1,
            "ss_supplier_scope_2_waste_emissions": 0.2,
        },
        {
            "emissions": D("0.00030000000000000003"),
            "emissions_supplier_specific_method": D("0.00030000000000000003"),
            "unitLabel": "tCO2e",
        },
    ),
    (
        "C5",
        {
            "methodology": "waste_type_specific_method",
            "ws_type": "paper",
            "ws_loop": "landfill",
            "ws_unit": "tonnes",
            "ws_consumption": 2,
        },
        {
            "emissions": D("0.1168"),
            "emissions_waste_type_specific_method": D("0.1168"),
            "emissionFactor": D("58.4"),
            "source": "s1",
            "sourceLabel": "DEFRA 2024",
            "unitLabel": "tonnes",
        },
    ),
    (
        "C6",
        {
            "methodology": "distance_based_method",
            "travel_category": "air",
            "type": "flights",
            "class": "economy",
            "air_type": "long_haul",
            "unit": "passenger.km",
            "travel": 1200,
            "no_of_passenger": 2,
        },
        {
            "emissions": D("0.36"),
            "emissions_distance_based_method": D("0.36"),
            "consumption": D("2400"),
            "emissionFactor": D("0.15"),
            "source": "s1",
            "sourceLabel": "DEFRA 2024",
            "unitLabel": "passenger km",
        },
    ),
    (
        "C6",
        {
            "methodology": "distance_based_method",
            "travel_category": "sea",
            "sea_type": "ferry.foot",
            "sea_unit": "passenger.km",
            "sea_travel": 30,
        },
        {
            "emissions": D("0.00057"),
            "emissions_distance_based_method": D("0.00057"),
            "consumption": D("30"),
            "emissionFactor": D("0.019"),
            "source": "s1",
            "sourceLabel": "DEFRA 2024",
            "unitLabel": "passenger km",
        },
    ),
    (
        "C6",
        {
            "methodology": "distance_based_method",
            "travel_category": "land",
            "land_type": "taxi",
            "land_unit": "passenger_km",
            "land_consumption": 15,
            "land_passengers": 3,
        },
        {
            "emissions": D("0.006705"),
            "emissions_distance_based_method": D("0.006705"),
            "consumption": D("45"),
            "emissionFactor": D("0.149"),
            "source": "s1",
            "sourceLabel": "DEFRA 2024",
            "unitLabel": "passenger km",
        },
    ),
    (
        "C6",
        {
            "methodology": "distance_based_method",
            "travel_category": "land",
            "land_type": "taxi",
            "land_unit": "km",
            "land_consumption": 15,
            "land_passengers": 3,
        },
        {
            "emissions": D("0.003"),
            "emissions_distance_based_method": D("0.003"),
            "consumption": D("15"),
            "emissionFactor": D("0.2"),
            "source": "s1",
            "sourceLabel": "DEFRA 2024",
            "unitLabel": "km",
        },
    ),
    (
        "C6",
        {
            "methodology": "distance_based_method",
            "travel_category": "hotel",
            "hotel_country": "UK",
            "hotel_unit": "room_night",
            "hotel_rooms": 2,
            "hotel_nights": 3,
        },
        {
            "emissions": D("0.062400000000000004"),
            "emissions_distance_based_method": D("0.062400000000000004"),
            "consumption": D("6"),
            "emissionFactor": D("10.4"),
            "source": "s1",
            "sourceLabel": "DEFRA 2024",
            "unitLabel": "room night",
        },
    ),
    (
        "C6",
        {
            "methodology": "distance_based_method",
            "travel_category": "rail",
            "type": "flights",
            "class": "economy",
            "air_type": "long_haul",
            "unit": "passenger.km",
            "travel": 1200,
        },
        {
            "emissions": D("0"),
            "emissions_distance_based_method": D("0"),
            "consumption": D("0"),
            "emissionFactor": D("0.15"),
            "source": "s1",
            "sourceLabel": "DEFRA 2024",
            "unitLabel": "passenger km",
        },
    ),
    (
        "C6",
        {
            "methodology": "fuel_based_method",
            "fb_fuel_type": "petrol",
            "fb_unit": "litres",
            "fb_fuel_consumed": 40,
        },
        {
            "emissions": D("0.09240000000000001"),
            "emissions_fuel_based_method": D("0.09240000000000001"),
            "emissionFactor": D("2.31"),
            "sourceLabel": "DEFRA 2024",
            "unitLabel": "litres",
        },
    ),
    (
        "C6",
        {
            "methodology": "spend_based_method",
            "unit": "usd",
            "country": "IN",
            "product_name": "travel",
            "purchase_value": 700,
        },
        {
            "emissions": D("0.091"),
            "emissions_spend_based_method": D("0.091"),
            "emissionFactor": D("0.13"),
            "source": "s1",
            "sourceLabel": "DEFRA 2024",
            "unitLabel": "US dollar",
        },
    ),
    (
        "C7",
        {
            "methodology": "average_data_method",
            "ad_type": "car",
            "ad_class": "small",
            "ad_unit": "km",
            "ad_monthly_passenger_distance": 900,
        },
        {
            "emissions": D("0.126"),
            "emissions_average_data_method": D("0.126"),
            "emissionFactor": D("0.14"),
            "ad_emission_factor": D("0.14"),
            "source": "s1",
            "sourceLabel": "DEFRA 2024",
            "unitLabel": "tCO2e",
        },
    ),
    (
        "C7",
        {
            "methodology": "distance_based_method",
            "db_type": "bus",
            "db_class": "local",
            "db_unit": "passenger_km",
            "db_travel": 300,
            "db_no_of_passenger": 4,
        },
        {
            "emissions": D("0.12"),
            "emissions_distance_based_method": D("0.12"),
            "emissionFactor": D("0.1"),
            "source": "s1",
            "sourceLabel": "DEFRA 2024",
            "unitLabel": "passenger km",
        },
    ),
    (
        "C7",
        {
            "methodology": "fuel_based_method",
            "fb_fuel_type": "petrol",
            "fb_unit": "litres",
            "fb_fuel_consumed": 40,
        },
        {
            "emissions": D("0.09240000000000001"),
            "emissions_fuel_based_method": D("0.09240000000000001"),
            "emissionFactor": D("2.31"),
            "sourceLabel": "DEFRA 2024",
            "unitLabel": "litres",
        },
    ),
    (
        "C8",
        {
            "methodology": "asset_specific_method",
            "as_scope1_emissions": 1.2,
            "as_scope2_emissions": 3.4,
        },
        {
            "emissions": D("0.0046"),
            "emissions_asset_specific_method": D("0.0046"),
            "unitLabel": "tCO2e",
        },
    ),
    (
        "C8",
        {"methodology": "average_data_method", "ad_floor_area": 250, "ad_emission_factor": 0.07},
        {
            "emissions": D("0.0175"),
            "emissions_average_data_method": D("0.0175"),
            "unitLabel": "tCO2e",
        },
    ),
    (
        "C8",
        {
            "methodology": "lesor_specific_method",
            "ls_total_scope1": 500,
            "ls_total_scope2": 300,
            "ls_company_share": 15,
        },
        {
            "emissions": D("0.12"),
            "emissions_lesor_specific_method": D("0.12"),
            "unitLabel": "tCO2e",
        },
    ),
    (
        "C9",
        {
            "methodology": "distance_based_method",
            "db_type": "hgv",
            "db_class": "rigid",
            "db_unit": "tonne.km",
            "db_travel": 120,
            "db_no_of_tonne": 3,
        },
        {
            "emissions": D("0.036"),
            "emissions_distance_based_method": D("0.036"),
            "emissionFactor": D("0.1"),
            "source": "s1",
            "sourceLabel": "DEFRA 2024",
            "unitLabel": "tonne km",
        },
    ),
    (
        "C9",
        {
            "methodology": "distance_based_method",
            "db_type": "hgv",
            "db_class": "rigid",
            "db_unit": "km",
            "db_travel": 120,
            "db_no_of_tonne": 3,
        },
        {
            "emissions": D("0.108"),
            "emissions_distance_based_method": D("0.108"),
            "emissionFactor": D("0.9"),
            "source": "s1",
            "sourceLabel": "DEFRA 2024",
            "unitLabel": "km",
        },
    ),
    (
        "C9",
        {
            "methodology": "spend_based_method",
            "unit": "usd",
            "country": "IN",
            "product_name": "freight",
            "purchase_value": 500,
        },
        {
            "emissions": D("0.135"),
            "emissions_spend_based_method": D("0.135"),
            "emissionFactor": D("0.27"),
            "source": "s1",
            "sourceLabel": "DEFRA 2024",
            "unitLabel": "usd",
        },
    ),
    (
        "C9",
        {
            "methodology": "fuel_based_method",
            "fb_fuel_type": "petrol",
            "fb_unit": "litres",
            "fb_fuel_consumed": 40,
        },
        {
            "emissions": D("0.09240000000000001"),
            "emissions_fuel_based_method": D("0.09240000000000001"),
            "sourceLabel": "DEFRA 2024",
            "unitLabel": "litres",
        },
    ),
    (
        "C9",
        {
            "methodology": "site_specific_method",
            "ss_total_scope_1": 30,
            "ss_total_scope_2": 20,
            "ss_company_volume": 1,
            "ss_total_volume": 3,
        },
        {
            "emissions": D("0.016666666666666663"),
            "emissions_site_specific_method": D("0.016666666666666663"),
            "unitLabel": "tCO2e",
        },
    ),
    (
        "C9",
        {
            "methodology": "average_data_method",
            "ad_volume_stored": 10,
            "ad_storage_duration": 3,
            "ad_storage_ef": 0.1,
            "ad_volume_unit": "m3",
        },
        {
            "emissions": D("0.003"),
            "emissions_average_data_method": D("0.003"),
            "emissionFactor": D("0.1"),
            "unitLabel": "m3",
        },
    ),
    (
        "C10",
        {
            "methodology": "average_data_method",
            "ad_quantity_processed": 80,
            "ad_emission_factor": 0.3,
        },
        {
            "emissions": D("0.024"),
            "emissions_average_data_method": D("0.024"),
            "unitLabel": "tCO2e",
        },
    ),
    (
        "C10",
        {
            "methodology": "site_specific_method",
            "electricity_quantity": 100,
            "ef_electricity": 0.7,
            "fuel_quantity": 20,
            "ef_fuel": 2.3,
            "waste_quantity": 5,
            "ef_waste": 0.1,
        },
        {
            "emissions": D("0.1165"),
            "emissions_site_specific_method": D("0.1165"),
            "unitLabel": "tCO2e",
        },
    ),
    (
        "C11",
        {
            "methodology": "average_data_method",
            "ad_units_sold": 1000,
            "ad_avg_annual_energy_use": 50,
            "ad_avg_lifetime": 10,
            "ad_emission_factor": 0.233,
        },
        {
            "emissions": D("116.5"),
            "emissions_average_data_method": D("116.5"),
            "unitLabel": "tCO2e",
        },
    ),
    (
        "C11",
        {
            "methodology": "direct_use_phase_emissions",
            "units_sold": 1000,
            "annual_energy_use": 50,
            "emission_factor": 0.233,
        },
        {
            "emissions": D("11.65"),
            "emissions_direct_use_phase_emissions": D("11.65"),
            "unitLabel": "tCO2e",
        },
    ),
    (
        "C11",
        {
            "methodology": "indirect_use_phase_method",
            "iu_units_sold": 1000,
            "iu_emission_factor": 0.11,
        },
        {
            "emissions": D("0.11"),
            "emissions_indirect_use_phase_method": D("0.11"),
            "unitLabel": "tCO2e",
        },
    ),
    (
        "C12",
        {
            "methodology": "average_data_method",
            "ad_quantity_sold": 1000,
            "ad_weight_per_unit": 0.5,
            "ad_avg_recycled": 30,
            "ad_avg_landfilled": 50,
            "ad_avg_incinerated": 20,
            "ad_recycled_ef": 21,
            "ad_landfilled_ef": 58,
            "ad_incinerated_ef": 21,
        },
        {
            "emissions": D("19.75"),
            "emissions_average_data_method": D("19.75"),
            "unitLabel": "tCO2e",
        },
    ),
    (
        "C12",
        {
            "methodology": "material_composition_method",
            "mc_quantity_sold": 1000,
            "mc_weight_per_unit": 0.5,
            "mc_plastic_perc": 60,
            "mc_plastic_ef": 21,
            "mc_paper_perc": 40,
            "mc_paper_ef": 58,
        },
        {
            "emissions": D("17.9"),
            "emissions_material_composition_method": D("17.9"),
            "unitLabel": "tCO2e",
        },
    ),
    (
        "C12",
        {
            "methodology": "material_composition_method",
            "mc_quantity_sold": 1000,
            "mc_weight_per_unit": 0.5,
            "mc_composition_string": "60 / 30/x",
            "mc_ef_string": "21/58/9/4",
        },
        {
            "emissions": D("15"),
            "emissions_material_composition_method": D("15"),
            "unitLabel": "tCO2e",
        },
    ),
    (
        "C12",
        {"methodology": "supplier_specific_method", "ss_cradle_to_gate_emissions": 321},
        {
            "emissions": D("0.321"),
            "emissions_supplier_specific_method": D("0.321"),
            "unitLabel": "tCO2e",
        },
    ),
    (
        "C12",
        {
            "methodology": "waste_specific_method",
            "ws_type": "paper",
            "ws_loop": "landfill",
            "ws_unit": "tonnes",
            "ws_consumption": 2,
        },
        {
            "emissions": D("0.1168"),
            "emissions_waste_specific_method": D("0.1168"),
            "emissionFactor": D("58.4"),
            "source": "s1",
            "sourceLabel": "DEFRA 2024",
            "unitLabel": "tonnes",
        },
    ),
    (
        "C13",
        {"methodology": "asset_specific_method", "as_scope_1": 1.2, "as_scope_2": 3.4},
        {
            "emissions": D("0.0046"),
            "emissions_asset_specific_method": D("0.0046"),
            "unitLabel": "tCO2e",
        },
    ),
    (
        "C13",
        {"methodology": "average_data_method", "ad_floor_area": 250, "ad_emission_factor": 0.07},
        {
            "emissions": D("0.0175"),
            "emissions_average_data_method": D("0.0175"),
            "unitLabel": "tCO2e",
        },
    ),
    (
        "C13",
        {
            "methodology": "lesor_specific_method",
            "ls_total_scope_1": 500,
            "ls_total_scope_2": 300,
            "ls_company_share": 15,
        },
        {
            "emissions": D("0.12"),
            "emissions_lesor_specific_method": D("0.12"),
            "unitLabel": "tCO2e",
        },
    ),
    (
        "C14",
        {
            "methodology": "average_data_method",
            "ad_floor_area": 100,
            "ad_emission_factor": 2,
            "ad_allocation_percent": 0,
        },
        {
            "emissions": D("200"),
            "emissions_average_data_method": D("200"),
            "ad_total_emissions": D("200"),
            "ad_allocated_emissions": D("200"),
            "unitLabel": "tCO2e",
        },
    ),
    (
        "C14",
        {
            "methodology": "average_data_method",
            "ad_method": "Franchise Number Method",
            "ad_floor_area": 100,
            "ad_emission_factor": 2,
            "ad_allocation_percent": 30,
        },
        {
            "emissions": D("0.6"),
            "emissions_average_data_method": D("0.6"),
            "ad_total_emissions": D("2"),
            "ad_allocated_emissions": D("0.6"),
            "unitLabel": "tCO2e",
        },
    ),
    (
        "C14",
        {
            "methodology": "frenchises_specific_method",
            "fsm_total_emissions": 800,
            "fsm_allocation_percent": 25,
        },
        {
            "emissions": D("20000"),
            "emissions_frenchises_specific_method": D("20000"),
            "total_emissions": D("800"),
            "fsm_total_emissions": D("800"),
            "fsm_allocated_emissions": D("20000"),
            "unitLabel": "tCO2e",
        },
    ),
    (
        "C14",
        {
            "methodology": "frenchises_specific_method",
            "fsm_total_emissions": 800,
            "fsm_allocation_percent": 0.25,
        },
        {
            "emissions": D("200"),
            "emissions_frenchises_specific_method": D("200"),
            "total_emissions": D("800"),
            "fsm_total_emissions": D("800"),
            "fsm_allocated_emissions": D("200"),
            "unitLabel": "tCO2e",
        },
    ),
    (
        "C15",
        {
            "methodology": "average_data_method",
            "ad_revenue": 250000000,
            "ad_emission_factor": 40,
            "ad_share_investment": 10,
        },
        {
            "emissions": D("100"),
            "emissions_average_data_method": D("100"),
            "ad_allocated_emissions": D("10"),
            "ad_estimated_total_emissions": D("100"),
            "total_emissions": D("10"),
            "unitLabel": "tCO2e",
        },
    ),
    (
        "C15",
        {"methodology": "average_data_method", "ad_revenue": 250000000, "ad_emission_factor": 40},
        {
            "emissions": D("100"),
            "emissions_average_data_method": D("100"),
            "ad_allocated_emissions": None,
            "ad_estimated_total_emissions": D("100"),
            "total_emissions": None,
            "unitLabel": "tCO2e",
        },
    ),
    (
        "C15",
        {
            "methodology": "average_data_method",
            "ad_revenue": 250000000,
            "ad_emission_factor": 40,
            "ad_investment_amount": 5,
            "ad_company_value": 20,
        },
        {
            "emissions": D("100"),
            "emissions_average_data_method": D("100"),
            "ad_allocated_emissions": D("25"),
            "ad_estimated_total_emissions": D("100"),
            "total_emissions": D("25"),
            "unitLabel": "tCO2e",
        },
    ),
    (
        "C15",
        {
            "methodology": "investmentspecific_method",
            "is_investee_scope_1": 60,
            "is_investee_scope_2": 40,
            "is_share_investment": 0.1,
        },
        {
            "emissions": D("1000"),
            "emissions_investmentspecific_method": D("1000"),
            "total_emissions": D("100"),
            "is_allocated_emissions": D("1000"),
            "unitLabel": "tCO2e",
        },
    ),
    (
        "C15",
        {
            "methodology": "investmentspecific_method",
            "is_investee_scope_1": 60,
            "is_investee_scope_2": 40,
            "is_investment_amount": 30,
            "is_total_value": 120,
        },
        {
            "emissions": D("400"),
            "emissions_investmentspecific_method": D("400"),
            "total_emissions": D("100"),
            "is_allocated_emissions": D("400"),
            "unitLabel": "tCO2e",
        },
    ),
    (
        "C15",
        {
            "methodology": "investmentspecific_method",
            "is_investee_scope_1": 60,
            "is_investee_scope_2": 40,
            "is_share_investment": "abc",
        },
        {
            "emissions": D("0"),
            "emissions_investmentspecific_method": D("0"),
            "total_emissions": D("100"),
            "is_allocated_emissions": D("0"),
            "unitLabel": "tCO2e",
        },
    ),
    (
        "c3",
        {"methodology": "supplier_specific_method", "ss_quantity_purchased": 10, "ss_ef": 0.3},
        {
            "emissions": D("0.003"),
            "emissions_supplier_specific_method": D("0.003"),
            "unitLabel": "unit",
        },
    ),
    (
        "3",
        {"methodology": "supplier_specific_method", "ss_quantity_purchased": 10, "ss_ef": 0.3},
        {
            "emissions": D("0.003"),
            "emissions_supplier_specific_method": D("0.003"),
            "unitLabel": "unit",
        },
    ),
]


@pytest.mark.parametrize(("code", "values", "expected"), BRANCHES)
def test_every_branch_matches_todays_result(
    code: str, values: dict[str, Any], expected: dict[str, Any]
) -> None:
    result = run(code, values)
    assert result.result == expected
    assert list(result.result) == list(expected)
    assert str(result.emission_js) == str(expected["emissions"])
    assert result.factor == expected.get("emissionFactor")
    assert result.unit_label == expected.get("unitLabel")


# The spec's worked examples (calculation.md, "C-category worked examples").


def test_c1_spend_manual_factor_is_17_5() -> None:
    result = run(
        "C1",
        {
            "methodology": "spend_based_method",
            "sb_purchase_value": 50000,
            "sb_fx_rate": 1,
            "sb_emission_factor": 0.35,
        },
    )
    assert result.emission_js == Decimal("17.5")
    assert not result.picked
    assert result.factor is None


@pytest.mark.parametrize(("share", "expected"), [(0.4, "2.32"), (40, "232")])
def test_c5_average_share_is_not_divided_by_100(share: float, expected: str) -> None:
    result = run(
        "C5",
        {
            "methodology": "average_data_method",
            "ad_quantity_of_waste": 10,
            "ad_treatment_percentage": share,
            "ad_emission_factor": 580,
        },
    )
    assert result.emission_js == Decimal(expected)


@pytest.mark.parametrize(("share", "expected"), [(25, "20000"), (0.25, "200")])
def test_c14_franchise_share_is_raw_and_not_divided_by_1000(share: float, expected: str) -> None:
    result = run(
        "C14",
        {
            "methodology": "frenchises_specific_method",
            "fsm_total_emissions": 800,
            "fsm_allocation_percent": share,
        },
    )
    assert result.emission_js == Decimal(expected)


def test_c14_average_allocation_of_zero_means_100() -> None:
    result = run(
        "C14",
        {
            "methodology": "average_data_method",
            "ad_floor_area": 100,
            "ad_emission_factor": 2,
            "ad_allocation_percent": 0,
        },
    )
    assert result.emission_js == Decimal("200")


def test_c15_average_stores_the_unallocated_estimate() -> None:
    result = run(
        "C15",
        {
            "methodology": "average_data_method",
            "ad_revenue": 250000000,
            "ad_emission_factor": 40,
            "ad_share_investment": 10,
        },
    )
    assert result.emission_js == Decimal("100")
    assert result.column == Decimal("100.0000000000")
    assert result.result["total_emissions"] == Decimal("10")


def test_c15_investment_specific_divides_by_the_share() -> None:
    result = run(
        "C15",
        {
            "methodology": "investmentspecific_method",
            "is_investee_scope_1": 60,
            "is_investee_scope_2": 40,
            "is_share_investment": 0.1,
        },
    )
    assert result.emission_js == Decimal("1000")


# Quirks


def test_c5_blank_treatment_share_gives_zero_and_only_a_missing_one_gives_one() -> None:
    base = {
        "methodology": "average_data_method",
        "ad_quantity_of_waste": 10,
        "ad_emission_factor": 580,
    }
    assert run("C5", {**base, "ad_treatment_percentage": ""}).emission_js == 0
    assert run("C5", {**base, "ad_treatment_percentage": None}).emission_js == 0
    assert run("C5", base).emission_js == Decimal("5.8")


def test_c15_average_nan_extras_are_stored_as_null() -> None:
    result = run(
        "C15",
        {"methodology": "average_data_method", "ad_revenue": 250000000, "ad_emission_factor": 40},
    )
    assert result.emission_js == Decimal("100")
    assert result.result["ad_allocated_emissions"] is None
    assert result.result["total_emissions"] is None


def test_c15_investment_specific_non_numeric_share_gives_zero() -> None:
    result = run(
        "C15",
        {
            "methodology": "investmentspecific_method",
            "is_investee_scope_1": 60,
            "is_investee_scope_2": 40,
            "is_share_investment": "abc",
        },
    )
    assert result.emission_js == 0
    assert result.result["total_emissions"] == Decimal("100")


def test_c2_supplier_specific_has_no_division_by_1000() -> None:
    result = run(
        "C2",
        {
            "methodology": "supplier_specific_method",
            "ss_quantity": 4,
            "ss_cradle_to_gate_emission_factor": 2.5,
        },
    )
    assert result.emission_js == Decimal("10")


def test_c1_hybrid_keeps_todays_operand_order() -> None:
    # (q*p + q*a)/1000, not q*(p+a)/1000: the two differ in the last binary digit here.
    result = run(
        "C1",
        {
            "methodology": "hybrid_method",
            "hb_quantity": 7,
            "hb_partial_supplier_emissions": 0.1,
            "hb_average_ef_missing_stages": 0.2,
        },
    )
    assert str(result.emission_js) == "0.0021000000000000003"


def test_c9_distance_multiplies_tonnes_only_for_tonne_dot_km() -> None:
    base = {
        "methodology": "distance_based_method",
        "db_type": "hgv",
        "db_class": "rigid",
        "db_travel": 120,
        "db_no_of_tonne": 3,
    }
    assert run("C9", {**base, "db_unit": "tonne.km"}).emission_js == Decimal("0.036")
    assert run("C9", {**base, "db_unit": "km"}).emission_js == Decimal("0.108")


def test_c4_distance_uses_the_conditional_dependencies_of_db_type() -> None:
    result = run(
        "C4",
        {
            "methodology": "distance_based_method",
            "db_type": "vans",
            "db_fuel_type": "diesel",
            "db_class": "class_1",
            "db_unit": "tonne.km",
            "db_travel": 120,
            "db_no_of_tonne": 3,
        },
    )
    assert result.context_key == "vans.diesel.class_1"
    assert result.unit_key == "tonne.km"
    assert result.picked


def test_c6_distance_returns_consumption_and_still_needs_a_factor_for_other_categories() -> None:
    rail = run(
        "C6",
        {
            "methodology": "distance_based_method",
            "travel_category": "rail",
            "type": "flights",
            "class": "economy",
            "air_type": "long_haul",
            "unit": "passenger.km",
            "travel": 1200,
        },
    )
    assert rail.emission_js == 0
    assert rail.result["consumption"] == 0
    with pytest.raises(CalculationError, match=r"^Unit must be selected for emission calculation$"):
        run("C6", {"methodology": "distance_based_method", "travel_category": "rail"})


def test_c6_air_uses_the_first_unit_field() -> None:
    # C6 has two `unit` fields (air, then spend); the air one's dependencies build the key.
    result = run(
        "C6",
        {
            "methodology": "distance_based_method",
            "travel_category": "air",
            "type": "flights",
            "class": "economy",
            "air_type": "long_haul",
            "unit": "passenger.km",
            "travel": 1200,
            "no_of_passenger": 2,
            "country": "IN",
            "product_name": "travel",
        },
    )
    assert result.context_key == "flights.economy.long_haul"


def test_c12_material_composition_reads_the_strings_without_percent_fields() -> None:
    result = run(
        "C12",
        {
            "methodology": "material_composition_method",
            "mc_quantity_sold": 1000,
            "mc_weight_per_unit": 0.5,
            "mc_composition_string": "60 / 30/x",
            "mc_ef_string": "21/58/9/4",
        },
    )
    assert result.emission_js == Decimal("15")


def test_c12_material_composition_number_string_field_is_refused() -> None:
    # Today `.split` on a number throws and the save fails with that error.
    with pytest.raises(CalculationError, match=f"^{NOT_FINITE}$"):
        run("C12", {"methodology": "material_composition_method", "mc_composition_string": 5})


@pytest.mark.parametrize(
    ("code", "values"),
    [
        (
            "C2",
            {
                "methodology": "hybrid_method",
                "hb_supplier_emissions": "abc",
                "hb_supplier_portion": 1,
            },
        ),
        (
            "C4",
            {
                "methodology": "site_specific_method",
                "ss_total_scope_1": 30,
                "ss_company_volume": 1,
                "ss_total_volume": "0",
            },
        ),
        (
            "C11",
            {
                "methodology": "average_data_method",
                "ad_units_sold": 1e308,
                "ad_avg_annual_energy_use": 10,
                "ad_avg_lifetime": 1,
                "ad_emission_factor": 1,
            },
        ),
    ],
)
def test_nan_or_infinite_emission_is_refused(code: str, values: dict[str, Any]) -> None:
    with pytest.raises(CalculationError, match=f"^{NOT_FINITE}$"):
        run(code, values)


# Factor lookup (resolveFactorInternal): the four errors in order


@pytest.mark.parametrize(
    ("values", "message"),
    [
        ({"type": "steel", "loop": "hot"}, "Unit must be selected for emission calculation"),
        (
            {"type": "", "loop": None, "unit": "kg"},
            "Required fields for emission factor key are missing",
        ),
        (
            {"type": "steel", "loop": "cold", "unit": "kg"},
            "Emission factor not found for key: steel.cold",
        ),
    ],
)
def test_lookup_errors(values: dict[str, Any], message: str) -> None:
    with pytest.raises(CalculationError, match=f"^{re.escape(message)}$"):
        run("C1", {"methodology": "average_data_method", **values})


def test_lookup_without_dependencies_in_the_config() -> None:
    cfg = {"fields": [{"id": "unit", "type": "select"}], "emissionFactors": {}}
    with pytest.raises(
        CalculationError, match=r"^Unit field dependencies not found in configuration$"
    ):
        resolve_factor(cfg, {"unit": "kg"}, YEAR)


def test_lookup_unit_error_comes_before_the_dependency_error() -> None:
    with pytest.raises(CalculationError, match=r"^Unit must be selected"):
        resolve_factor({"fields": []}, {}, YEAR)


def test_lookup_without_sources_gives_zero_and_drops_the_source_key() -> None:
    factors = {"steel.hot": {"kg": {"label": "kilogram", "source": {}}}}
    result = run(
        "C1",
        {
            "methodology": "average_data_method",
            "type": "steel",
            "loop": "hot",
            "unit": "kg",
            "consumption": 5,
        },
        factors=factors,
    )
    assert result.emission_js == 0
    assert result.result == {
        "emissions": 0,
        "emissions_average_data_method": 0,
        "emissionFactor": 0,
        "sourceLabel": "-",
        "unitLabel": "kilogram",
    }
    assert "source" not in result.result


def test_lookup_unknown_source_gives_zero_factor() -> None:
    result = run(
        "C1",
        {
            "methodology": "average_data_method",
            "type": "steel",
            "loop": "hot",
            "unit": "kg",
            "consumption": 5,
            "source": "nope",
        },
    )
    assert result.factor == 0
    assert result.source_key == "nope"
    assert result.source_label == "-"


def test_c2_spend_lookup_needs_country_and_product() -> None:
    with pytest.raises(CalculationError, match=r"^Required fields for emission factor key"):
        run(
            "C2",
            {
                "methodology": "average_spend_based_method",
                "sb_purchase_value": 2000,
                "sb_unit": "usd",
            },
        )


# Swallowed lookups fall back to the typed values


def test_c3_average_found_factor_replaces_the_typed_one() -> None:
    result = run(
        "C3",
        {
            "methodology": "average_data_method",
            "ad_quantity": 100,
            "ad_unit": "litres",
            "ad_fuel_energy_type": "diesel",
            "ad_emission_factor": 0.3,
            "ad_emission_factor_source": "BEIS",
        },
    )
    assert result.emission_js == Decimal("0.268")
    assert result.source_key == "BEIS"
    assert result.picked


def test_c3_average_lookup_failure_uses_typed_factor_and_manual_entry() -> None:
    result = run(
        "C3",
        {
            "methodology": "average_data_method",
            "ad_quantity": 100,
            "ad_unit": "litres",
            "ad_fuel_energy_type": "coal",
            "ad_emission_factor": 0.3,
        },
    )
    assert result.result == {
        "emissions": Decimal("0.03"),
        "emissions_average_data_method": Decimal("0.03"),
        "emissionFactor": Decimal("0.3"),
        "source": "Manual Entry",
        "sourceLabel": "Average Data",
        "unitLabel": "litres",
    }
    assert not result.picked


@pytest.mark.parametrize(
    ("code", "has_factor"), [("C4", False), ("C6", True), ("C7", True), ("C9", False)]
)
def test_fuel_based_lookup_failure_falls_back(code: str, has_factor: bool) -> None:
    result = run(
        code,
        {
            "methodology": "fuel_based_method",
            "fb_fuel_type": "lpg",
            "fb_unit": "litres",
            "fb_fuel_consumed": 40,
            "fb_emission_factor": 1.5,
        },
    )
    assert result.emission_js == Decimal("0.06")
    assert result.source_label == "Fuel Based"
    assert ("emissionFactor" in result.result) is has_factor
    assert "source" not in result.result


def test_c6_fuel_2020_has_no_fb_unit_field_so_the_typed_factor_is_used() -> None:
    values = payload(
        {
            "methodology": "fuel_based_method",
            "fb_fuel_type": "petrol",
            "fb_unit": "litres",
            "fb_fuel_consumed": 40,
            "fb_emission_factor": 1.5,
        }
    )
    result = calculate_protocol("C6", 2020, values, config("C6", year=2020))
    assert result.emission_js == Decimal("0.06")
    assert not result.picked


# Dispatch


@pytest.mark.parametrize("code", ["C3", "c3", "3"])
def test_dispatch_upper_cases_and_takes_bare_numbers(code: str) -> None:
    result = run(
        code, {"methodology": "supplier_specific_method", "ss_quantity_purchased": 10, "ss_ef": 0.3}
    )
    assert result.emission_js == Decimal("0.003")


@pytest.mark.parametrize(
    ("code", "methodology"),
    [
        ("C16", "average_data_method"),
        ("Q1", "average_data_method"),
        ("03", "supplier_specific_method"),
        ("C1", "nope"),
        ("C1", None),
        ("C1", "AVERAGE_DATA_METHOD"),
        ("C12", "waste_type_specific_method"),
    ],
)
def test_unknown_code_or_methodology_gives_zero(code: str, methodology: str | None) -> None:
    values = payload({"methodology": methodology, "ss_quantity_purchased": 10, "ss_ef": 0.3})
    result = calculate_protocol(code, YEAR, values, {"fields": []})
    assert result.result == {"emissions": 0, "emissionFactor": 0, "source": None}
    assert result.emission_js == 0
    assert result.factor == 0
    assert result.source_key is None
    assert not result.picked


# The stored column


@pytest.mark.parametrize(
    ("text", "column"),
    [
        ("0", "0E-10"),
        ("17.5", "17.5000000000"),
        ("0.00030000000000000003", "0.0003000000"),
        ("0.00000000005", "0.0000000001"),
        ("0.00000000004999", "0E-10"),
        ("-0.00000000005", "-0.0000000001"),
        ("-0.00000000004", "0E-10"),
        ("1e-7", "0.0000001000"),
        ("1.5e-11", "0E-10"),
        ("1.2345678901234567e+21", "1234567890123456700000.0000000000"),
        ("256612.18874841605", "256612.1887484161"),
    ],
)
def test_column_value(text: str, column: str) -> None:
    value = column_value(Decimal(text))
    assert value == Decimal(column)
    assert value.as_tuple().exponent == -10
    assert not value.is_signed() or value != 0


@given(st.floats(allow_nan=False, allow_infinity=False))
def test_column_value_rounds_half_away_from_zero(x: float) -> None:
    text = Decimal(jsnum.to_string(x))
    scaled = Fraction(text) * 10**10
    whole = int(abs(scaled) + Fraction(1, 2))  # floor(|v| + 1/2): half away from zero
    expected = Fraction(whole if scaled >= 0 else -whole, 10**10)
    assert Fraction(column_value(text)) == expected


# The factor pick for the validate endpoint


def test_pick_matches_the_calculation_lookup() -> None:
    values = payload(
        {"methodology": "average_data_method", "type": "steel", "loop": "hot", "unit": "kg"}
    )
    picked = calc.pick_protocol("C1", YEAR, values, config("C1"))
    assert picked is not None
    assert picked.factor == Decimal("1.85")
    assert (picked.source_key, picked.source_label, picked.unit_label) == (
        "s1",
        "DEFRA 2024",
        "kilogram",
    )
    assert picked.context_key == "steel.hot"
    assert not picked.reused_stored_factor


def test_pick_keeps_the_config_digits() -> None:
    factors = {"steel.hot": {"kg": {"source": {"s1": {"name": "n", "factor": Decimal("1.850")}}}}}
    values = payload(
        {"methodology": "average_data_method", "type": "steel", "loop": "hot", "unit": "kg"}
    )
    picked = pick_protocol("C1", YEAR, values, config("C1", factors=factors))
    assert picked is not None
    assert str(picked.factor) == "1.850"


@pytest.mark.parametrize(
    ("code", "values"),
    [
        ("C1", {"methodology": "hybrid_method"}),
        (
            "C1",
            {
                "methodology": "spend_based_method",
                "sb_emission_factor": 0.35,
                "sb_unit": "usd",
                "sb_country": "IN",
                "sb_product_name": "paper",
            },
        ),
        (
            "C3",
            {
                "methodology": "average_data_method",
                "ad_unit": "litres",
                "ad_fuel_energy_type": "coal",
            },
        ),
        ("C4", {"methodology": "fuel_based_method"}),
        ("C16", {"methodology": "average_data_method"}),
        ("C1", {"methodology": "nope"}),
    ],
)
def test_pick_is_none_for_typed_factors(code: str, values: dict[str, Any]) -> None:
    category = code if code != "C16" else "C1"
    assert pick_protocol(code, YEAR, payload(values), config(category)) is None


def test_pick_raises_the_lookup_error() -> None:
    with pytest.raises(CalculationError, match=r"^Emission factor not found for key: steel.cold$"):
        pick_protocol(
            "C1",
            YEAR,
            payload(
                {
                    "methodology": "average_data_method",
                    "type": "steel",
                    "loop": "cold",
                    "unit": "kg",
                }
            ),
            config("C1"),
        )


def test_pick_refuses_an_infinite_factor() -> None:
    factors = {"steel.hot": {"kg": {"source": {"s1": {"factor": "Infinity"}}}}}
    values = payload(
        {"methodology": "average_data_method", "type": "steel", "loop": "hot", "unit": "kg"}
    )
    with pytest.raises(CalculationError, match=f"^{NOT_FINITE}$"):
        pick_protocol("C1", YEAR, values, config("C1", factors=factors))


@pytest.mark.parametrize(("code", "values", "expected"), BRANCHES)
def test_pick_agrees_with_the_calculation(
    code: str, values: dict[str, Any], expected: dict[str, Any]
) -> None:
    category = code.upper() if code[:1] in "cC" else f"C{code}"
    result = run(code, values)
    picked = pick_protocol(code, YEAR, payload(values), config(category))
    assert (picked is not None) == result.picked
    if picked is not None:
        # C4 and C9 fuel-based pick a factor but leave emissionFactor out of the result.
        assert picked.factor == expected.get("emissionFactor", picked.factor)
        assert picked.context_key == result.context_key


def test_pick_factor_ghg_uses_the_same_lookup() -> None:
    cfg = config("C3")
    values = {"ad_unit": "litres", "ad_fuel_energy_type": "diesel", "source": "BEIS"}
    assert pick_factor_ghg(
        cfg,
        values,
        year=YEAR,
        unit_field_id="ad_unit",
        depends_on_override=["ad_fuel_energy_type"],
    ) == PickedFactor(
        factor=Decimal("2.68"), source_key="BEIS", source_label="BEIS", unit_label="litres"
    )
    with pytest.raises(FactorLookupError, match=r"^Emission factor not found for key: coal$"):
        pick_factor_ghg(
            cfg,
            {**values, "ad_fuel_energy_type": "coal"},
            year=YEAR,
            unit_field_id="ad_unit",
            depends_on_override=["ad_fuel_energy_type"],
        )
