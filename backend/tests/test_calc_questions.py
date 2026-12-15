"""Today's calculateEmission for Q1 to Q19 (`calculate-emission.ts`): the worked examples of
calculation.md and entries.md, each error message and the quirks. Expected emissions are the text
JavaScript stores (`String((q * f) / 1000)`), float noise included; the spec examples write the
exact decimal instead (corrected in docs/spec/reviews/calculation.md)."""

import re
from decimal import Decimal
from typing import Any

import pytest

from ghg.calc import NOT_FINITE, CalculationError, calculate, pick
from ghg.forms import load_form

YEAR = 2026


def factors(context: str, unit: str, factor: str | None = None, **sources: str) -> dict[str, Any]:
    """One context and unit: named sources `key="Name=factor"`, or an inline factor."""
    entry: dict[str, Any] = {"label": unit.title()}
    if sources:
        entry["source"] = {
            key: {"name": spec.split("=")[0], "factor": Decimal(spec.split("=")[1])}
            for key, spec in sources.items()
        }
    else:
        entry["factor"] = None if factor is None else Decimal(factor)
    return {context: {str(YEAR): {unit: entry}}}


def config(code: str, emission_factors: dict[str, Any]) -> dict[str, Any]:
    form = load_form("defra", code, YEAR)
    assert form is not None
    return {"fields": form["fields"], "emissionFactors": emission_factors}


def run(code: str, payload: dict[str, Any], context: str, unit: str, factor: str) -> Any:
    return calculate(code, YEAR, payload, config(code, factors(context, unit, d="Defra=" + factor)))


def emission(code: str, payload: dict[str, Any], context: str, unit: str, factor: str) -> str:
    return str(run(code, payload, context, unit, factor).emission)


def refused(code: str, payload: dict[str, Any], emission_factors: dict[str, Any]) -> str:
    with pytest.raises(CalculationError) as err:
        calculate(code, YEAR, payload, config(code, emission_factors))
    return str(err.value)


def d(text: str) -> Decimal:
    return Decimal(text)


# Worked examples: (code, payload, context key, unit, factor, stored text)
EXAMPLES = [
    # calculation.md, "Per-question calculations"
    (
        "Q1",
        {"type": "natural_gas", "unit": "kwh_net_cv", "consumption": 12000},
        "natural_gas",
        "kwh_net_cv",
        "0.18293",
        "2.1951600000000004",
    ),
    (
        "Q1",
        {"type": "natural_gas", "unit": "kwh", "consumption": 0},
        "natural_gas",
        "kwh",
        "0.18293",
        "0",
    ),
    (
        "Q2",
        {"type": "petrol", "unit": "litres", "consumption": 40},
        "petrol",
        "litres",
        "2.1",
        "0.084",
    ),
    (
        "Q2",
        {"type": "petrol", "unit": "litres", "consumption": d("0.5")},
        "petrol",
        "litres",
        "2.1",
        "0.0010500000000000002",
    ),
    ("Q3", {"type": "gas_x", "unit": "kg", "consumption": 2}, "gas_x", "kg", "2088", "4.176"),
    (
        "Q3",
        {"type": "gas_x", "unit": "kg", "consumption": d("0.25")},
        "gas_x",
        "kg",
        "2088",
        "0.522",
    ),
    (
        "Q4",
        {"type": "country_india", "unit": "kwh", "consumption": 10000},
        "country_india",
        "kwh",
        "0.7",
        "7",
    ),
    (
        "Q4",
        {"type": "country_india", "unit": "kwh", "consumption": 0},
        "country_india",
        "kwh",
        "0.7",
        "0",
    ),
    ("Q5", {"type": "steam", "unit": "kwh", "consumption": 800}, "steam", "kwh", "0.2", "0.16"),
    ("Q5", {"type": "steam", "unit": "kwh", "consumption": 1}, "steam", "kwh", "0.2", "0.0002"),
    (
        "Q6",
        {"type": "water", "unit": "cubic_meters", "consumption": 120},
        "water",
        "cubic_meters",
        "0.149",
        "0.01788",
    ),
    (
        "Q6",
        {"type": "water", "unit": "cubic_meters", "consumption": d("0.5")},
        "water",
        "cubic_meters",
        "0.2",
        "0.0001",
    ),
    (
        "Q6",
        {"type": "water", "unit": "million_litres", "consumption": 2},
        "water",
        "million_litres",
        "191",
        "0.382",
    ),
    (
        "Q6",
        {"type": "water", "unit": "cubic_meters", "consumption": ""},
        "water",
        "cubic_meters",
        "0.2",
        "0",
    ),
    (
        "Q7",
        {"type": "water", "unit": "cubic_metres", "consumption": 80},
        "water",
        "cubic_metres",
        "0.272",
        "0.02176",
    ),
    (
        "Q7",
        {"type": "water", "unit": "cubic_metres", "consumption": 5},
        "water",
        "cubic_metres",
        "0.4",
        "0.002",
    ),
    (
        "Q7",
        {"type": "water", "unit": "million_litres", "consumption": 2},
        "water",
        "million_litres",
        "170",
        "0.34",
    ),
    (
        "Q8",
        {"type": "m", "loop": "closed", "unit": "tonnes", "consumption": 2},
        "m.closed",
        "tonnes",
        "1850",
        "3.7",
    ),
    (
        "Q8",
        {"type": "m", "loop": "closed", "unit": "tonnes", "consumption": d("0.004")},
        "m.closed",
        "tonnes",
        "1850",
        "0.0074",
    ),
    (
        "Q9",
        {"type": "w", "loop": "landfill", "unit": "tonnes", "consumption": 3},
        "w.landfill",
        "tonnes",
        "21.3",
        "0.06390000000000001",
    ),
    (
        "Q9",
        {"type": "w", "loop": "landfill", "unit": "tonnes", "consumption": d("0.5")},
        "w.landfill",
        "tonnes",
        "21.3",
        "0.01065",
    ),
    (
        "Q10",
        {
            "type": "sh",
            "class": "eco",
            "air_type": "rf",
            "unit": "passenger_km",
            "no_of_passenger": 3,
            "travel": 1200,
        },
        "sh.eco.rf",
        "passenger_km",
        "0.15",
        "0.54",
    ),
    (
        "Q11",
        {"type": "ferry", "unit": "passenger_km", "no_of_passenger": 10, "travel": 200},
        "ferry",
        "passenger_km",
        "0.019",
        "0.038",
    ),
    (
        "Q11",
        {"type": "ferry", "unit": "passenger_km", "no_of_passenger": "", "travel": 200},
        "ferry",
        "passenger_km",
        "0.019",
        "0",
    ),
    (
        "Q11",
        {"type": "ferry", "unit": "passenger_km", "no_of_passenger": 1, "travel": d("0.5")},
        "ferry",
        "passenger_km",
        "0.019",
        "0.0000095",
    ),
    (
        "Q12",
        {"type": "bus", "unit": "passenger_km", "no_of_passenger": 2, "travel": 50},
        "bus",
        "passenger_km",
        "0.17",
        "0.017",
    ),
    ("Q12", {"type": "car", "unit": "km", "consumption": 50}, "car", "km", "0.17", "0.0085"),
    (
        "Q13",
        {
            "type": "rail",
            "class": "freight_train",
            "unit": "tonne.km",
            "no_of_tonne": 20,
            "travel": 150,
        },
        "rail.freight_train",
        "tonne.km",
        "0.1",
        "0.3",
    ),
    (
        "Q13",
        {"type": "rail", "class": "freight_train", "unit": "km", "no_of_tonne": 20, "travel": 150},
        "rail.freight_train",
        "km",
        "0.1",
        "0.015",
    ),
    (
        "Q13",
        {
            "type": "rail",
            "class": "freight_train",
            "unit": "tonne_km",
            "no_of_tonne": 20,
            "travel": 0,
        },
        "rail.freight_train",
        "tonne_km",
        "0.1",
        "0",
    ),
    (
        "Q14",
        {"type": "hotel_stay_uk", "no_of_rooms": 4, "no_of_nights": 3},
        "hotel_stay_uk",
        "hotel_stay",
        "31.1",
        "0.37320000000000003",
    ),
    (
        "Q14",
        {"type": "hotel_stay_uk", "no_of_rooms": 1, "no_of_nights": 1},
        "hotel_stay_uk",
        "hotel_stay",
        "31.1",
        "0.031100000000000003",
    ),
    ("Q15", {"type": "meal", "unit": "meal", "consumption": 250}, "meal", "meal", "1.9", "0.475"),
    ("Q15", {"type": "meal", "unit": "meal", "consumption": 0}, "meal", "meal", "1.9", "0"),
    (
        "Q16",
        {
            "type": "bus",
            "air_type": "coach",
            "unit": "passenger_km",
            "no_of_passenger": 4,
            "travel": 30,
        },
        "bus.coach",
        "passenger_km",
        "0.17",
        "0.0204",
    ),
    (
        "Q16",
        {"type": "bus", "air_type": "coach", "unit": "km", "consumption": 30},
        "bus.coach",
        "km",
        "0.17",
        "0.0051",
    ),
    (
        "Q16",
        {"type": "bus", "air_type": "coach", "unit": "km", "consumption": -10},
        "bus.coach",
        "km",
        "0.17",
        "-0.0017000000000000001",
    ),
    (
        "Q17",
        {"type": "country_india", "unit": "kwh", "consumption": 10000},
        "country_india",
        "kwh",
        "0.08",
        "0.8",
    ),
    (
        "Q17",
        {"type": "country_india", "unit": "kwh", "consumption": 12500},
        "country_india",
        "kwh",
        "0.08",
        "1",
    ),
    (
        "Q18",
        {"type": "hgv", "class": "all", "unit": "tonne_km", "no_of_tonne": 4, "travel": 50},
        "hgv.all",
        "tonne_km",
        "0.2",
        "0.04",
    ),
    (
        "Q18",
        {"type": "hgv", "class": "all", "unit": "tonne_km", "no_of_tonne": d("2.5"), "travel": 120},
        "hgv.all",
        "tonne_km",
        "0.3",
        "0.09",
    ),
    (
        "Q18",
        {"type": "hgv", "class": "all", "unit": "tonne_km", "no_of_tonne": 0, "travel": 30},
        "hgv.all",
        "tonne_km",
        "0.4",
        "0",
    ),
    (
        "Q19",
        {"type": "country_india", "unit": "kwh", "consumption": 5000},
        "country_india",
        "kwh",
        "0.7",
        "3.5",
    ),
    (
        "Q19",
        {"type": "country_india", "unit": "kwh", "consumption": 0},
        "country_india",
        "kwh",
        "0.7",
        "0",
    ),
    # entries.md, "Calculations"
    (
        "Q1",
        {"type": "natural_gas", "unit": "cubic_metres", "consumption": 1200},
        "natural_gas",
        "cubic_metres",
        "2.02633",
        "2.431596",
    ),
    (
        "Q1",
        {"type": "biogas", "unit": "kwh", "consumption": 5000},
        "biogas",
        "kwh",
        "0.00022",
        "0.0011",
    ),
    (
        "Q2",
        {"type": "diesel_medium_car", "unit": "km", "consumption": 800},
        "diesel_medium_car",
        "km",
        "0.17209",
        "0.137672",
    ),
    (
        "Q2",
        {"type": "diesel_medium_car", "unit": "miles", "consumption": 500},
        "diesel_medium_car",
        "miles",
        "0.27696",
        "0.13848",
    ),
    ("Q3", {"type": "hfc", "unit": "kg", "consumption": d("2.5")}, "hfc", "kg", "1300", "3.25"),
    ("Q3", {"type": "methane", "unit": "kg", "consumption": 40}, "methane", "kg", "28", "1.12"),
    (
        "Q3",
        {"type": "hfc", "unit": "kg", "consumption": d("0.0001")},
        "hfc",
        "kg",
        "1300",
        "0.00013000000000000002",
    ),
    (
        "Q4",
        {"type": "country_india", "unit": "kwh", "source": "d", "consumption": 50000},
        "country_india",
        "kwh",
        "0.70903",
        "35.4515",
    ),
    (
        "Q4",
        {"type": "country_usa", "unit": "kwh", "source": "d", "consumption": 12000},
        "country_usa",
        "kwh",
        "0.484",
        "5.808",
    ),
    (
        "Q5",
        {"type": "district", "unit": "kwh", "consumption": 20000},
        "district",
        "kwh",
        "0.17529",
        "3.5058000000000002",
    ),
    (
        "Q5",
        {"type": "cooling", "unit": "ton_of_refrigeration", "consumption": 1500},
        "cooling",
        "ton_of_refrigeration",
        "0.6543",
        "0.98145",
    ),
    (
        "Q6",
        {"type": "w", "unit": "cubic_meters", "consumption": 450},
        "w",
        "cubic_meters",
        "0.1913",
        "0.086085",
    ),
    (
        "Q6",
        {"type": "w", "unit": "million_litres", "consumption": d("0.8")},
        "w",
        "million_litres",
        "191.30156",
        "0.153041248",
    ),
    (
        "Q6",
        {"type": "w", "unit": "cubic_meters", "consumption": 1000},
        "w",
        "cubic_meters",
        "0.1913",
        "0.1913",
    ),
    (
        "Q6",
        {"type": "w", "unit": "million_litres", "consumption": 1},
        "w",
        "million_litres",
        "191.30156",
        "0.19130155999999998",
    ),
    (
        "Q7",
        {"type": "w", "unit": "cubic_metres", "consumption": 2000},
        "w",
        "cubic_metres",
        "0.17088",
        "0.34176",
    ),
    (
        "Q7",
        {"type": "w", "unit": "million_litres", "consumption": d("0.05")},
        "w",
        "million_litres",
        "170.87549",
        "0.008543774500000002",
    ),
    (
        "Q7",
        {"type": "w", "unit": "cubic_metres", "consumption": 0},
        "w",
        "cubic_metres",
        "0.17088",
        "0",
    ),
    (
        "Q8",
        {"type": "concrete", "loop": "primary", "unit": "tonnes", "consumption": 12},
        "concrete.primary",
        "tonnes",
        "118.80307",
        "1.4256368400000001",
    ),
    (
        "Q8",
        {"type": "concrete", "loop": "closed", "unit": "tonnes", "consumption": 12},
        "concrete.closed",
        "tonnes",
        "3.22398",
        "0.038687759999999995",
    ),
    (
        "Q9",
        {"type": "metals", "loop": "landfill", "unit": "tonnes", "consumption": 5},
        "metals.landfill",
        "tonnes",
        "1.26435",
        "0.006321750000000001",
    ),
    (
        "Q9",
        {"type": "metals", "loop": "closed", "unit": "tonnes", "consumption": 40},
        "metals.closed",
        "tonnes",
        "1.00835",
        "0.040334",
    ),
    (
        "Q10",
        {
            "type": "sh",
            "class": "eco",
            "air_type": "rf",
            "unit": "passenger_km",
            "no_of_passenger": 3,
            "travel": 700,
        },
        "sh.eco.rf",
        "passenger_km",
        "0.12576",
        "0.264096",
    ),
    (
        "Q10",
        {
            "type": "sh",
            "class": "eco",
            "air_type": "no_rf",
            "unit": "passenger_km",
            "no_of_passenger": 1,
            "travel": 1200,
        },
        "sh.eco.no_rf",
        "passenger_km",
        "0.07435",
        "0.08922",
    ),
    (
        "Q11",
        {"type": "ferry", "unit": "passenger_km", "no_of_passenger": 4, "travel": 60},
        "ferry",
        "passenger_km",
        "0.01871",
        "0.0044904",
    ),
    (
        "Q11",
        {"type": "ferry", "unit": "passenger_km", "no_of_passenger": 1, "travel": 120},
        "ferry",
        "passenger_km",
        "0.01871",
        "0.0022452",
    ),
    (
        "Q11",
        {"type": "ferry", "unit": "passenger_km", "no_of_passenger": 0, "travel": 60},
        "ferry",
        "passenger_km",
        "0.01871",
        "0",
    ),
    (
        "Q12",
        {"type": "diesel_medium_car", "unit": "km", "consumption": 150},
        "diesel_medium_car",
        "km",
        "0.17209",
        "0.025813499999999996",
    ),
    (
        "Q12",
        {"type": "bus_coach", "unit": "passenger_km", "no_of_passenger": 20, "travel": 15},
        "bus_coach",
        "passenger_km",
        "0.03948",
        "0.011844",
    ),
    (
        "Q12",
        {"type": "diesel_medium_car", "unit": "miles", "consumption": 100, "no_of_passenger": 9},
        "diesel_medium_car",
        "miles",
        "0.27696",
        "0.027696",
    ),
    (
        "Q13",
        {"type": "hgv", "class": "all", "unit": "tonne.km", "no_of_tonne": 18, "travel": 250},
        "hgv.all",
        "tonne.km",
        "0.07431",
        "0.334395",
    ),
    (
        "Q13",
        {"type": "rail", "class": "train", "unit": "tonne.km", "no_of_tonne": 100, "travel": 600},
        "rail.train",
        "tonne.km",
        "0.02779",
        "1.6673999999999998",
    ),
    (
        "Q13",
        {"type": "hgv", "class": "all", "unit": "km", "travel": 250},
        "hgv.all",
        "km",
        "1.01203",
        "0.2530075",
    ),
    (
        "Q18",
        {"type": "hgv", "class": "all", "unit": "tonne_km", "no_of_tonne": 18, "travel": 250},
        "hgv.all",
        "tonne_km",
        "1.60568",
        "7.225560000000001",
    ),
    (
        "Q18",
        {"type": "rail", "class": "train", "unit": "tonne_km", "no_of_tonne": 100, "travel": 600},
        "rail.train",
        "tonne_km",
        "0.02779",
        "1.6673999999999998",
    ),
    (
        "Q18",
        {"type": "hgv", "class": "all", "unit": "km", "travel": 250},
        "hgv.all",
        "km",
        "1.01203",
        "0.2530075",
    ),
    (
        "Q14",
        {"type": "hotel_stay_uk", "no_of_rooms": 3, "no_of_nights": 2},
        "hotel_stay_uk",
        "hotel_stay",
        "10.4",
        "0.062400000000000004",
    ),
    (
        "Q14",
        {"type": "hotel_stay_uk", "no_of_rooms": 1, "no_of_nights": 14},
        "hotel_stay_uk",
        "hotel_stay",
        "10.4",
        "0.1456",
    ),
    (
        "Q15",
        {"type": "average_meal", "unit": "meal", "consumption": 200},
        "average_meal",
        "meal",
        "4.7",
        "0.94",
    ),
    (
        "Q15",
        {"type": "beverage", "unit": "litre", "consumption": 500},
        "beverage",
        "litre",
        "0.2",
        "0.1",
    ),
    (
        "Q16",
        {
            "type": "cars_by_size",
            "class": "cng",
            "air_type": "large_car",
            "unit": "km",
            "consumption": 30,
        },
        "cars_by_size.cng.large_car",
        "km",
        "0.23463",
        "0.0070389",
    ),
    (
        "Q16",
        {
            "type": "bus",
            "air_type": "coach",
            "unit": "passenger_km",
            "no_of_passenger": 40,
            "travel": 25,
        },
        "bus.coach",
        "passenger_km",
        "0.03948",
        "0.03948",
    ),
    (
        "Q17",
        {"type": "country_india", "unit": "kwh", "consumption": 50000},
        "country_india",
        "kwh",
        "0.0188",
        "0.94",
    ),
    (
        "Q17",
        {"type": "country_usa", "unit": "kwh", "consumption": 10000},
        "country_usa",
        "kwh",
        "0.0188",
        "0.188",
    ),
    (
        "Q17",
        {"type": "country_usa", "unit": "kwh", "consumption": 12000},
        "country_usa",
        "kwh",
        "0.0188",
        "0.22560000000000002",
    ),
    (
        "Q19",
        {"type": "country_india", "unit": "kwh", "consumption": 80000},
        "country_india",
        "kwh",
        "0.70903",
        "56.7224",
    ),
    (
        "Q19",
        {"type": "country_india", "unit": "kwh", "consumption": 10000},
        "country_india",
        "kwh",
        "1.35",
        "13.5",
    ),
    (
        "Q19",
        {"type": "country_chad", "unit": "kwh", "consumption": 80000},
        "country_chad",
        "kwh",
        "0.62403",
        "49.9224",
    ),
]


@pytest.mark.parametrize(
    ("code", "payload", "context", "unit", "factor", "stored"),
    EXAMPLES,
    ids=[f"{e[0]}-{i}" for i, e in enumerate(EXAMPLES)],
)
def test_worked_examples(
    code: str, payload: dict[str, Any], context: str, unit: str, factor: str, stored: str
) -> None:
    result = run(code, payload, context, unit, factor)

    assert str(result.emission) == stored
    assert result.factor == Decimal(factor)
    assert (result.context_key, result.unit_key) == (context, unit)
    assert (result.source_key, result.source_label) == ("d", "Defra")


def test_calculation_text_switches_to_exponent_below_a_millionth() -> None:
    result = run("Q2", {"type": "t", "unit": "kg", "consumption": d("0.0001")}, "t", "kg", "0.002")

    assert str(result.emission) == "2E-10"  # JavaScript stores "2e-10"
    assert result.emission == Decimal("2e-10")


# Energy


def test_q1_energy_unit_is_net_only_and_rounded() -> None:
    result = run(
        "Q1",
        {"type": "gaseous_fuels_natural_gas", "unit": "kwh_net_cv", "consumption": 12000},
        "gaseous_fuels_natural_gas",
        "kwh_net_cv",
        "0.18293",
    )

    assert result.energy_present
    assert result.energy == {
        "energy_gj": d("43.2"),
        "cv_factor_used": d("0.0036"),
        "cv_type": "net",
    }


def test_q1_gross_kwh_has_no_net_energy_so_energy_is_null() -> None:
    result = run(
        "Q1",
        {"type": "gaseous_fuels_natural_gas", "unit": "kwh_gross_cv", "consumption": 10},
        "gaseous_fuels_natural_gas",
        "kwh_gross_cv",
        "0.2",
    )

    assert (result.energy_present, result.energy) == (True, None)


def test_q1_physical_unit_uses_the_fuel_table_net_and_gross() -> None:
    result = run(
        "Q1",
        {"type": "gaseous_fuels_butane", "unit": "kg", "consumption": 100},
        "gaseous_fuels_butane",
        "kg",
        "3",
    )

    # 100 x 12.583 x 0.0036 and 100 x 13.639 x 0.0036, Math.round(x * 1000) / 1000.
    assert result.energy == {
        "energy_gj": d("4.53"),
        "cv_factor_used": d("12.583"),
        "cv_type": "net",
        "energy_net_cv": {"gj": d("4.53"), "cv_factor": d("12.583")},
        "energy_gross_cv": {"gj": d("4.91"), "cv_factor": d("13.639")},
    }


def test_q1_fuel_without_that_calorific_value_stores_null_energy() -> None:
    result = run(
        "Q1",
        {"type": "unknown_fuel", "unit": "tonnes", "consumption": 5},
        "unknown_fuel",
        "tonnes",
        "3",
    )

    assert (result.energy_present, result.energy) == (True, None)


def test_q1_zero_consumption_skips_the_energy_step() -> None:
    result = run(
        "Q1",
        {"type": "gaseous_fuels_butane", "unit": "kg", "consumption": 0},
        "gaseous_fuels_butane",
        "kg",
        "3",
    )

    assert (result.energy_present, result.energy) == (False, None)


def test_q1_custom_cv_override() -> None:
    payload = {"type": "diesel", "unit": "litres", "consumption": 500}
    emission_factors = factors("diesel", "litres", d="Defra=2.55")

    result = calculate(
        "Q1",
        YEAR,
        payload,
        config("Q1", emission_factors),
        cv_override={"netCV": d("9.8"), "grossCV": None},
    )

    assert str(result.emission) == "1.275"
    assert result.energy == {
        "energy_gj": d("17.64"),
        "cv_factor_used": d("9.8"),
        "cv_type": "net",
        "energy_net_cv": {"gj": d("17.64"), "cv_factor": d("9.8")},
        "energy_gross_cv": {"gj": None, "cv_factor": None},
    }


def test_q1_custom_cv_for_tonnes_is_gj_per_unit() -> None:
    payload = {"type": "coal", "unit": "tonnes", "consumption": 2}
    override = {"netCV": d("25.1"), "grossCV": d("26.5")}

    result = calculate(
        "Q1", YEAR, payload, config("Q1", factors("coal", "tonnes", d="D=2")), cv_override=override
    )

    assert result.energy is not None
    assert result.energy["energy_net_cv"] == {"gj": d("50.2"), "cv_factor": d("25.1")}
    assert result.energy["energy_gross_cv"] == {"gj": d("53"), "cv_factor": d("26.5")}


@pytest.mark.parametrize("code", ["Q4", "Q5", "Q19"])
def test_electricity_energy_is_kwh_times_0_0036_unrounded(code: str) -> None:
    result = run(code, {"type": "c", "unit": "kwh", "consumption": 123}, "c", "kwh", "0.2")

    assert result.energy == {
        "energy_gj": d("0.44279999999999997"),
        "cv_factor_used": d("0.0036"),
        "cv_type": "net",
    }


@pytest.mark.parametrize(("unit", "consumption"), [("mwh", 10), ("gj", 10), ("kwh", 0)])
def test_electricity_energy_only_for_kwh_and_a_consumption(unit: str, consumption: int) -> None:
    result = run("Q4", {"type": "c", "unit": unit, "consumption": consumption}, "c", unit, "0.2")

    assert (result.energy_present, result.energy) == (False, None)


def test_other_questions_have_no_energy() -> None:
    result = run("Q2", {"type": "t", "unit": "kwh", "consumption": 10}, "t", "kwh", "0.2")

    assert (result.energy_present, result.energy) == (False, None)


# The generic factor pick (Q1 to Q11, Q19)


def test_a_stored_factor_is_reused_with_its_stored_source() -> None:
    payload = {
        "type": "diesel_medium_car",
        "unit": "km",
        "consumption": 900,
        "emissionFactor": d("0.17209"),
        "emissionSource": "old",
        "emissionSourceLabel": "Old set",
        "unitLabel": "Kilometres",
    }

    result = run("Q2", payload, "diesel_medium_car", "km", "0.5")

    assert str(result.emission) == "0.154881"
    assert result.reused_stored_factor
    assert (result.factor, result.source_key, result.source_label, result.unit_label) == (
        d("0.17209"),
        "old",
        "Old set",
        "Kilometres",
    )
    assert (result.context_key, result.unit_key) == (None, None)


def test_a_reused_factor_takes_source_then_dashes() -> None:
    payload = {"unit": "km", "consumption": 1, "emissionFactor": "2", "source": "s"}

    result = calculate("Q2", YEAR, payload, {})

    assert (result.source_key, result.source_label, result.unit_label) == ("s", "-", None)


@pytest.mark.parametrize("stored", [None, ""])
def test_a_null_or_empty_stored_factor_is_looked_up(stored: Any) -> None:
    payload = {"type": "t", "unit": "km", "consumption": 10, "emissionFactor": stored}

    assert not run("Q2", payload, "t", "km", "0.5").reused_stored_factor


def test_own_handlers_never_reuse_a_stored_factor() -> None:
    payload = {"type": "meal", "unit": "meal", "consumption": 10, "emissionFactor": d("99")}

    result = run("Q15", payload, "meal", "meal", "2")

    assert (str(result.emission), result.reused_stored_factor) == ("0.02", False)


def test_source_by_key_by_name_any_case_and_first_by_default() -> None:
    emission_factors = factors("t", "km", a="Alpha=1", b="Beta Set=2")

    def chosen(**extra: Any) -> tuple[str | None, Decimal | None]:
        payload = {"type": "t", "unit": "km", "consumption": 1000, **extra}
        result = calculate("Q2", YEAR, payload, config("Q2", emission_factors))
        return result.source_key, result.factor

    assert chosen(emissionSource="b") == ("b", d("2"))
    assert chosen(source="b") == ("b", d("2"))
    assert chosen(emissionSource="  beta SET ") == ("b", d("2"))
    assert chosen() == ("a", d("1"))
    assert chosen(emissionSource="") == ("a", d("1"))


def test_an_unknown_source_is_refused() -> None:
    payload = {"type": "t", "unit": "km", "consumption": 1, "emissionSource": "zzz"}

    assert refused("Q2", payload, factors("t", "km", a="Alpha=1")) == (
        "Emission source not found for provided inputs"
    )


def test_an_inline_factor_has_source_dash() -> None:
    payload = {"type": "t", "unit": "km", "consumption": 1000}

    result = calculate("Q2", YEAR, payload, config("Q2", factors("t", "km", "3")))

    assert (str(result.emission), result.source_key, result.source_label, result.unit_label) == (
        "3",
        None,
        "-",
        "Km",
    )


def test_a_unit_with_neither_sources_nor_factor_is_refused() -> None:
    emission_factors = {"t": {str(YEAR): {"km": {"label": "Km"}}}}

    assert refused("Q2", {"type": "t", "unit": "km", "consumption": 1}, emission_factors) == (
        "Emission source not found for provided inputs"
    )


def test_the_unit_label_falls_back_to_the_unit() -> None:
    emission_factors = {"t": {str(YEAR): {"km": {"factor": d("1")}}}}

    result = calculate(
        "Q2", YEAR, {"type": "t", "unit": "km", "consumption": 1}, config("Q2", emission_factors)
    )

    assert result.unit_label == "km"


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ({"type": "t", "consumption": 1}, "Unit must be selected for emission calculation"),
        (
            {"type": "t", "unit": "", "consumption": 1},
            "Unit must be selected for emission calculation",
        ),
        ({"unit": "km", "consumption": 1}, "Required fields for emission factor key are missing"),
        (
            {"type": "other", "unit": "km", "consumption": 1},
            "Emission factor not found for provided inputs",
        ),
        (
            {"type": "t", "unit": "miles", "consumption": 1},
            "Emission factor not found for provided inputs",
        ),
        ({"type": "t", "unit": "km", "consumption": -5}, "Consumption cannot be negative"),
        ({"type": "t", "unit": "km", "consumption": "abc"}, "Consumption cannot be negative"),
    ],
)
def test_generic_messages(payload: dict[str, Any], message: str) -> None:
    assert refused("Q2", payload, factors("t", "km", d="D=1")) == message


def test_no_unit_field_dependencies() -> None:
    with pytest.raises(
        CalculationError, match=r"^Unit field dependencies not found in configuration$"
    ):
        calculate("Q2", YEAR, {"type": "t", "unit": "km", "consumption": 1}, {"fields": []})


def test_q8_empty_loop_drops_out_of_the_key() -> None:
    payload = {"type": "m", "loop": "", "unit": "tonnes", "consumption": 1}

    assert refused("Q8", payload, factors("m.closed", "tonnes", d="D=1")) == (
        "Emission factor not found for provided inputs"
    )
    assert str(run("Q8", payload, "m", "tonnes", "2").emission) == "0.002"


def test_q10_consumption_zero_wins_over_passengers_times_distance() -> None:
    payload = {
        "type": "a",
        "class": "b",
        "air_type": "c",
        "unit": "passenger_km",
        "consumption": 0,
        "no_of_passenger": 3,
        "travel": 1200,
    }

    assert str(run("Q10", payload, "a.b.c", "passenger_km", "0.15").emission) == "0"


def test_q10_falls_back_to_kilometres_travelled() -> None:
    payload = {
        "type": "a",
        "class": "b",
        "air_type": "c",
        "unit": "passenger_km",
        "no_of_passenger": 2,
        "kilo_meters_travelled": 100,
    }

    assert str(run("Q10", payload, "a.b.c", "passenger_km", "0.5").emission) == "0.1"


def test_q11_ignores_consumption() -> None:
    payload = {
        "type": "ferry",
        "unit": "passenger_km",
        "consumption": 500,
        "no_of_passenger": 2,
        "travel": 10,
    }

    assert str(run("Q11", payload, "ferry", "passenger_km", "1").emission) == "0.02"


# Questions with their own handler


def test_q12_km_uses_consumption_only() -> None:
    # The golden Q12 taxi row: passengers and distance given, consumption blank, unit km.
    payload = {
        "type": "taxi",
        "unit": "km",
        "consumption": "",
        "no_of_passenger": 2,
        "travel": 1000,
    }

    assert str(run("Q12", payload, "taxi", "km", "0.208056").emission) == "0"


def test_q12_messages() -> None:
    assert (
        refused("Q12", {"unit": "km"}, {}) == "Fuel type must be selected for emission calculation"
    )
    assert (
        refused("Q12", {"type": "car", "unit": "km"}, {})
        == "Emission factor not found for fuel type: car"
    )
    assert refused(
        "Q12", {"type": "car", "unit": "km", "consumption": -1}, factors("car", "km", d="D=1")
    ) == ("Consumption cannot be negative")


def test_q12_non_numeric_consumption_is_refused_instead_of_stored_as_nan() -> None:
    assert (
        refused(
            "Q12",
            {"type": "car", "unit": "km", "consumption": "abc"},
            factors("car", "km", d="D=1"),
        )
        == NOT_FINITE
    )


@pytest.mark.parametrize("code", ["Q13", "Q18"])
def test_freight_key_follows_the_conditional_dependencies(code: str) -> None:
    vans = {
        "type": "vans",
        "fuel_type": "diesel",
        "class": "class_i",
        "air_type": "x",
        "unit": "km",
        "travel": 10,
    }
    flights = {
        "type": "freight_flights",
        "fuel_type": "x",
        "class": "long",
        "air_type": "rf",
        "unit": "km",
        "travel": 10,
    }

    assert run(code, vans, "vans.diesel.class_i", "km", "1").context_key == "vans.diesel.class_i"
    assert (
        run(code, flights, "freight_flights.long.rf", "km", "1").context_key
        == "freight_flights.long.rf"
    )


@pytest.mark.parametrize(
    ("code", "unit"),
    [("Q13", "tonne.km"), ("Q13", "tonne_km"), ("Q18", "tonne_km"), ("Q18", "tonne.km")],
)
def test_freight_tonne_units_multiply_weight_by_distance(code: str, unit: str) -> None:
    payload = {
        "type": "rail",
        "class": "t",
        "unit": unit,
        "tonnes": 3,
        "distance": 10,
        "no_of_tonne": 99,
        "travel": 99,
    }

    assert str(run(code, payload, "rail.t", unit, "1").emission) == "0.03"


def test_q18_tonne_km_with_null_tonnes_gives_zero() -> None:
    payload = {"type": "rail", "class": "t", "unit": "tonne_km", "no_of_tonne": None, "travel": 30}

    assert str(run("Q18", payload, "rail.t", "tonne_km", "0.4").emission) == "0"


def test_freight_has_no_negative_check_and_its_own_message() -> None:
    payload = {"type": "rail", "class": "t", "unit": "km", "travel": -10}

    assert str(run("Q18", payload, "rail.t", "km", "1").emission) == "-0.01"
    assert (
        refused("Q13", payload, {})
        == 'Emission factor not found for key="rail.t", year="2026", unit="km"'
    )
    assert (
        refused("Q13", {"type": "rail"}, {})
        == 'Emission factor not found for key="rail", year="2026", unit="undefined"'
    )


def test_freight_reads_emission_source_not_source() -> None:
    payload = {"type": "rail", "class": "t", "unit": "km", "travel": 1000, "source": "b"}
    emission_factors = factors("rail.t", "km", a="A=1", b="B=2")

    assert calculate("Q18", YEAR, payload, config("Q18", emission_factors)).source_key == "a"
    payload["emissionSource"] = "b"
    assert calculate("Q18", YEAR, payload, config("Q18", emission_factors)).source_key == "b"


def test_q14_forces_hotel_stay_and_multiplies_rooms_by_nights() -> None:
    result = run(
        "Q14",
        {"type": "uk", "unit": "km", "no_of_rooms": 2, "no_of_nights": 5},
        "uk",
        "hotel_stay",
        "10",
    )

    assert (str(result.emission), result.unit_key, result.unit_label) == (
        "0.1",
        "hotel_stay",
        "Hotel_Stay",
    )


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        (
            {"no_of_rooms": 1, "no_of_nights": 1},
            "Country must be selected for emission calculation",
        ),
        (
            {"type": "uk", "no_of_rooms": 0, "no_of_nights": 1},
            "Number of rooms must be greater than 0",
        ),
        (
            {"type": "uk", "no_of_rooms": "-1", "no_of_nights": 1},
            "Number of rooms must be greater than 0",
        ),
        ({"type": "uk", "no_of_rooms": 1}, "Number of nights must be greater than 0"),
        (
            {"type": "uk", "no_of_rooms": 1, "no_of_nights": 0},
            "Number of nights must be greater than 0",
        ),
        (
            {"type": "fr", "no_of_rooms": 1, "no_of_nights": 1},
            "Emission factor not found for country: fr",
        ),
    ],
)
def test_q14_messages(payload: dict[str, Any], message: str) -> None:
    assert refused("Q14", payload, factors("uk", "hotel_stay", d="D=1")) == message


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ({"unit": "meal", "consumption": 1}, "Food type must be selected for emission calculation"),
        ({"type": "meal", "unit": "meal"}, "Consumption is required"),
        ({"type": "meal", "unit": "meal", "consumption": None}, "Consumption is required"),
        ({"type": "meal", "unit": "meal", "consumption": -3}, "Consumption cannot be negative"),
        (
            {"type": "fish", "unit": "meal", "consumption": 1},
            "Emission factor not found for food type: fish",
        ),
        ({"type": "meal", "unit": "meal", "consumption": "abc"}, NOT_FINITE),
    ],
)
def test_q15_messages(payload: dict[str, Any], message: str) -> None:
    assert refused("Q15", payload, factors("meal", "meal", d="D=1")) == message


def test_q15_checks_consumption_before_the_factor() -> None:
    assert (
        refused("Q15", {"type": "fish", "unit": "meal", "consumption": -1}, {})
        == "Consumption cannot be negative"
    )


def test_q16_cars_by_size_key_and_source_from_source() -> None:
    payload = {
        "type": "cars_by_size",
        "class": "petrol",
        "air_type": "small",
        "unit": "km",
        "consumption": 1000,
        "source": "b",
        "emissionSource": "a",
    }
    emission_factors = factors("cars_by_size.petrol.small", "km", a="A=1", b="B=2")

    result = calculate("Q16", YEAR, payload, config("Q16", emission_factors))

    assert (result.context_key, result.source_key, str(result.emission)) == (
        "cars_by_size.petrol.small",
        "b",
        "2",
    )


def test_q16_other_types_skip_the_fuel_in_the_key() -> None:
    payload = {
        "type": "bus",
        "class": "petrol",
        "air_type": "coach",
        "unit": "km",
        "consumption": 10,
    }

    assert run("Q16", payload, "bus.coach", "km", "1").context_key == "bus.coach"
    assert (
        refused("Q16", {"type": "bus", "unit": "km"}, {})
        == "Emission factor not found for provided inputs"
    )


def test_q16_negative_consumption_passes() -> None:
    payload = {"type": "bus", "air_type": "coach", "unit": "km", "consumption": -10}

    assert str(run("Q16", payload, "bus.coach", "km", "0.17").emission) == "-0.0017000000000000001"


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ({"unit": "kwh", "consumption": 1}, "Country must be selected for emission calculation"),
        (
            {"type": "country_chad", "unit": "kwh", "consumption": 1},
            "Emission factor not found for country: country_chad",
        ),
        (
            {"type": "country_india", "unit": "kwh", "consumption": -1},
            "Consumption cannot be negative",
        ),
        ({"type": "country_india", "unit": "kwh", "consumption": "abc"}, NOT_FINITE),
    ],
)
def test_q17_messages(payload: dict[str, Any], message: str) -> None:
    assert refused("Q17", payload, factors("country_india", "kwh", d="D=1")) == message


@pytest.mark.parametrize("code", ["q1", "C1", "Q20", "Q0", "1", ""])
def test_codes_outside_q1_to_q19_are_not_implemented(code: str) -> None:
    with pytest.raises(CalculationError) as err:
        calculate(code, YEAR, {}, {})

    assert str(err.value) == f"Emission calculation not implemented for question code: {code}"


# The pick on its own (the validate preview)


def test_pick_keeps_the_config_digits_and_matches_the_calculation() -> None:
    emission_factors = factors("meal", "meal", d="Defra=1.50")
    payload = {"type": "meal", "unit": "meal", "consumption": 2}

    picked = pick("Q15", YEAR, payload, config("Q15", emission_factors))

    assert (str(picked.factor), picked.source_key, picked.source_label, picked.unit_label) == (
        "1.50",
        "d",
        "Defra",
        "Meal",
    )
    assert calculate("Q15", YEAR, payload, config("Q15", emission_factors)).factor == Decimal("1.5")


def test_pick_refuses_a_factor_that_is_not_a_number() -> None:
    emission_factors = {"t": {str(YEAR): {"km": {"source": {"s": {"name": "S"}}}}}}

    with pytest.raises(CalculationError, match=f"^{re.escape(NOT_FINITE)}$"):
        pick("Q12", YEAR, {"type": "t", "unit": "km"}, {"emissionFactors": emission_factors})
