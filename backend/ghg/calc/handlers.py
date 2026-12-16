"""Today's calculateEmission for DEFRA Q1 to Q19 (`calculate-emission.ts`), per question: the
factor pick with its own key, source field and messages, then the quantity and the emission in
today's operand order. Arithmetic goes through jsnum; payload values stay raw as JSON holds them.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Final

from ghg.calc import energy, jsnum
from ghg.calc.jsnum import UNDEFINED, get, js_string, nullish, number, or_, truthy
from ghg.validation import resolve_depends_on

# ADR 0016: a NaN or infinite result is refused instead of stored as "NaN".
NOT_FINITE: Final = "Emission could not be calculated from the inputs provided"


class CalculationError(ValueError):
    """The calculation refused the inputs; `str(error)` is today's message."""


@dataclass(frozen=True)
class Pick:
    """The factor an entry would use, before any quantity is read."""

    factor: Decimal  # with the digits the config (or the reused stored factor) holds
    source_key: str | None
    source_label: str | None
    unit_label: str | None
    context_key: str | None
    unit_key: str | None
    reused_stored_factor: bool


@dataclass(frozen=True)
class Calculation:
    emission: Decimal  # Decimal of the text JavaScript would have stored
    factor: Decimal | None  # info.emissionFactor
    source_key: str | None  # info.emissionSource
    source_label: str | None  # info.emissionSourceLabel
    unit_label: str | None  # info.unitLabel
    context_key: str | None  # None when a stored factor was reused
    unit_key: str | None
    reused_stored_factor: bool
    energy: dict[str, Any] | None  # info.energy
    # Whether today's result carries an `energy` key: Q1 stores `energy: null` when it reaches
    # the energy step without a value, and no key at all when it skips the step.
    energy_present: bool


@dataclass(frozen=True)
class _Selection:
    value: float  # Number(factor)
    raw: Any  # the factor as the config or the payload holds it
    source_key: Any
    source_label: Any
    unit_label: Any
    context_key: str | None
    unit_key: str | None
    reused: bool = False


def _text(value: Any) -> str | None:
    if value is None or value is UNDEFINED:
        return None
    return value if isinstance(value, str) else js_string(value)


def _prop(obj: Any, key: Any) -> Any:
    """`obj?.[key]`, None standing for undefined."""
    if not isinstance(obj, Mapping):
        return None
    return obj.get(key if isinstance(key, str) else js_string(key))


def _factor_entry(config: Mapping[str, Any], key: Any, year: str, unit: Any) -> Any:
    """`config.emissionFactors?.[key]?.[year]?.[unit]`."""
    return _prop(_prop(_prop(_prop(config, "emissionFactors"), key), year), unit)


def _join_truthy(values: list[Any]) -> str:
    """`values.filter(Boolean).join(".")`."""
    return ".".join(js_string(v) for v in values if truthy(v))


def _unit_depends_on(config: Mapping[str, Any]) -> Any:
    """`config.fields?.find((f) => f.id === "unit")?.options?.dependsOn`."""
    fields = _prop(config, "fields")
    if not isinstance(fields, list):
        return None
    for field in fields:
        if isinstance(field, Mapping) and field.get("id") == "unit":
            return _prop(_prop(field, "options"), "dependsOn")
    return None


def _dependency_key(depends_on: Any, payload: Mapping[str, Any]) -> str:
    deps = resolve_depends_on(depends_on, payload)
    return _join_truthy([_prop(payload, dep) for dep in deps])


def _pick_factor_and_source(
    entry: Any, requested: Any, unit_value: Any, context_key: str, unit_key: str
) -> _Selection:
    """pickFactorAndSource (calculate-emission.ts:681-745)."""
    sources = _prop(entry, "source")
    sources = sources if isinstance(sources, Mapping) else {}
    keys = list(sources)
    unit_label = or_(_prop(entry, "label"), unit_value, None)

    if keys:
        source_key = requested
        # Bulk import sends source names; match them on name or label, trimmed, any case.
        if truthy(requested) and not truthy(_prop(sources, requested)):
            wanted = jsnum.trim(js_string(requested)).lower()
            for key in keys:
                source = sources[key] if isinstance(sources[key], Mapping) else {}
                name = jsnum.trim(js_string(or_(get(source, "name"), ""))).lower()
                label = jsnum.trim(js_string(or_(get(source, "label"), ""))).lower()
                if wanted in (name, label):
                    source_key = key
                    break
        source_key = or_(source_key, keys[0])
        chosen = _prop(sources, source_key)
        if not truthy(source_key) or not truthy(chosen):
            raise CalculationError("Emission source not found for provided inputs")
        raw = get(chosen, "factor") if isinstance(chosen, Mapping) else UNDEFINED
        label_value = (
            or_(get(chosen, "name"), get(chosen, "label")) if isinstance(chosen, Mapping) else None
        )
        return _Selection(
            value=number(raw),
            raw=raw,
            source_key=source_key,
            source_label=label_value,
            unit_label=unit_label,
            context_key=context_key,
            unit_key=unit_key,
        )

    if isinstance(entry, Mapping) and "factor" in entry:
        raw = entry["factor"]
        return _Selection(
            value=number(raw),
            raw=raw,
            source_key=None,
            source_label="-",
            unit_label=unit_label,
            context_key=context_key,
            unit_key=unit_key,
        )

    raise CalculationError("Emission source not found for provided inputs")


# Factor picks


def _pick_generic(year: str, payload: Mapping[str, Any], config: Mapping[str, Any]) -> _Selection:
    """resolveEmissionFactor (calculate-emission.ts:214-288): Q1 to Q11 and Q19."""
    stored = get(payload, "emissionFactor")
    if stored is not UNDEFINED and stored is not None and stored != "":
        # Edits keep the factor the entry was saved with.
        return _Selection(
            value=number(stored),
            raw=stored,
            source_key=or_(get(payload, "emissionSource"), get(payload, "source"), None),
            source_label=or_(get(payload, "emissionSourceLabel"), "-"),
            unit_label=or_(get(payload, "unitLabel"), None),
            context_key=None,
            unit_key=None,
            reused=True,
        )

    unit_value = get(payload, "unit")
    if not truthy(unit_value):
        raise CalculationError("Unit must be selected for emission calculation")
    depends_on = _unit_depends_on(config)
    if not truthy(depends_on):
        raise CalculationError("Unit field dependencies not found in configuration")
    key = _dependency_key(depends_on, payload)
    if not key:
        raise CalculationError("Required fields for emission factor key are missing")
    entry = _factor_entry(config, key, year, unit_value)
    if not truthy(entry):
        raise CalculationError("Emission factor not found for provided inputs")
    requested = or_(get(payload, "emissionSource"), get(payload, "source"), UNDEFINED)
    return _pick_factor_and_source(entry, requested, unit_value, key, js_string(unit_value))


def _pick_q12(year: str, payload: Mapping[str, Any], config: Mapping[str, Any]) -> _Selection:
    fuel_type, unit = get(payload, "type"), get(payload, "unit")
    if not truthy(fuel_type):
        raise CalculationError("Fuel type must be selected for emission calculation")
    entry = _factor_entry(config, fuel_type, year, unit)
    if not truthy(entry):
        raise CalculationError(f"Emission factor not found for fuel type: {js_string(fuel_type)}")
    return _pick_factor_and_source(
        entry, get(payload, "emissionSource"), unit, js_string(fuel_type), js_string(unit)
    )


def _pick_q18(year: str, payload: Mapping[str, Any], config: Mapping[str, Any]) -> _Selection:
    """Q13 and Q18: the key follows the unit field's conditional dependsOn."""
    unit = get(payload, "unit")
    depends_on = _unit_depends_on(config)
    if not truthy(depends_on):
        raise CalculationError("Unit field dependencies not found in configuration")
    key = _dependency_key(depends_on, payload)
    entry = _factor_entry(config, key, year, unit)
    if not truthy(entry):
        raise CalculationError(
            f'Emission factor not found for key="{key}", year="{year}", unit="{js_string(unit)}"'
        )
    return _pick_factor_and_source(
        entry, get(payload, "emissionSource"), unit, key, js_string(unit)
    )


def _pick_q17(year: str, payload: Mapping[str, Any], config: Mapping[str, Any]) -> _Selection:
    country, unit = get(payload, "type"), get(payload, "unit")
    if not truthy(country):
        raise CalculationError("Country must be selected for emission calculation")
    entry = _factor_entry(config, country, year, unit)
    if not truthy(entry):
        raise CalculationError(f"Emission factor not found for country: {js_string(country)}")
    return _pick_factor_and_source(
        entry, get(payload, "emissionSource"), unit, js_string(country), js_string(unit)
    )


def _pick_q15(year: str, payload: Mapping[str, Any], config: Mapping[str, Any]) -> _Selection:
    food, unit, consumption = (
        get(payload, "type"),
        get(payload, "unit"),
        get(payload, "consumption"),
    )
    if not truthy(food):
        raise CalculationError("Food type must be selected for emission calculation")
    # Today says "cannot be negative" for a missing value too; the wrong message is fixed.
    if consumption is UNDEFINED or consumption is None:
        raise CalculationError("Consumption is required")
    if number(consumption) < 0:
        raise CalculationError("Consumption cannot be negative")
    entry = _factor_entry(config, food, year, unit)
    if not truthy(entry):
        raise CalculationError(f"Emission factor not found for food type: {js_string(food)}")
    return _pick_factor_and_source(
        entry, get(payload, "emissionSource"), unit, js_string(food), js_string(unit)
    )


def _pick_q16(year: str, payload: Mapping[str, Any], config: Mapping[str, Any]) -> _Selection:
    commute, fuel, vehicle = get(payload, "type"), get(payload, "class"), get(payload, "air_type")
    unit = get(payload, "unit")
    if commute == "cars_by_size":
        key = _join_truthy([commute, fuel, vehicle])
    else:
        key = _join_truthy([commute, vehicle])
    entry = _factor_entry(config, key, year, unit)
    if not truthy(entry):
        raise CalculationError("Emission factor not found for provided inputs")
    # Q16 reads its source from `source`, not `emissionSource`.
    return _pick_factor_and_source(entry, get(payload, "source"), unit, key, js_string(unit))


def _pick_q14(year: str, payload: Mapping[str, Any], config: Mapping[str, Any]) -> _Selection:
    country = get(payload, "type")
    rooms, nights = get(payload, "no_of_rooms"), get(payload, "no_of_nights")
    if not truthy(country):
        raise CalculationError("Country must be selected for emission calculation")
    if not truthy(rooms) or number(rooms) <= 0:
        raise CalculationError("Number of rooms must be greater than 0")
    if not truthy(nights) or number(nights) <= 0:
        raise CalculationError("Number of nights must be greater than 0")
    unit = "hotel_stay"
    entry = _factor_entry(config, country, year, unit)
    if not truthy(entry):
        raise CalculationError(f"Emission factor not found for country: {js_string(country)}")
    return _pick_factor_and_source(
        entry, get(payload, "emissionSource"), unit, js_string(country), unit
    )


# Quantities


def _negative(value: float) -> bool:
    return jsnum.is_nan(value) or value < 0


def _quantity_basic(payload: Mapping[str, Any]) -> float:
    consumption = number(nullish(get(payload, "consumption"), 0))
    if _negative(consumption):
        raise CalculationError("Consumption cannot be negative")
    return consumption


def _passengers_times(payload: Mapping[str, Any], *distance_fields: str) -> float:
    passengers = number(or_(get(payload, "no_of_passenger"), 0))
    distance = number(or_(*(get(payload, f) for f in distance_fields), 0))
    return jsnum.mul(passengers, distance)


def _quantity_q10(payload: Mapping[str, Any]) -> float:
    # A consumption of 0 is not null, so it wins over passengers times distance.
    direct = nullish(get(payload, "consumption"), None)
    if direct is not None and direct is not UNDEFINED:
        total = number(direct)
    else:
        total = _passengers_times(payload, "travel", "kilo_meters_travelled")
    if _negative(total):
        raise CalculationError("Consumption cannot be negative")
    return total


def _quantity_q11(payload: Mapping[str, Any]) -> float:
    total = _passengers_times(payload, "travel")
    if _negative(total):
        raise CalculationError("Consumption cannot be negative")
    return total


def _distance_or_passenger_km(payload: Mapping[str, Any]) -> float:
    if get(payload, "unit") == "passenger_km":
        return _passengers_times(payload, "travel")
    return number(or_(get(payload, "consumption"), 0))


def _quantity_q12(payload: Mapping[str, Any]) -> float:
    # Only `< 0` is checked: a NaN goes on and is refused as a result.
    total = _distance_or_passenger_km(payload)
    if total < 0:
        raise CalculationError("Consumption cannot be negative")
    return total


def _quantity_q16(payload: Mapping[str, Any]) -> float:
    return _distance_or_passenger_km(payload)


def _quantity_q18(payload: Mapping[str, Any]) -> float:
    unit = get(payload, "unit")
    distance = number(or_(get(payload, "distance"), get(payload, "travel"), 0))
    tonnes = number(or_(get(payload, "tonnes"), get(payload, "no_of_tonne"), 0))
    if isinstance(unit, str) and unit in ("tonne.km", "tonne_km"):
        return jsnum.mul(tonnes, distance)
    return distance


def _quantity_q17(payload: Mapping[str, Any]) -> float:
    consumption = number(or_(get(payload, "consumption"), 0))
    if consumption < 0:
        raise CalculationError("Consumption cannot be negative")
    return consumption


def _quantity_q15(payload: Mapping[str, Any]) -> float:
    return number(get(payload, "consumption"))


def _quantity_q14(payload: Mapping[str, Any]) -> float:
    return jsnum.mul(number(get(payload, "no_of_rooms")), number(get(payload, "no_of_nights")))


# Energy


EnergyStep = Callable[[Mapping[str, Any], Mapping[str, Any] | None], tuple[bool, Any]]


def _energy_q1(
    payload: Mapping[str, Any], cv_override: Mapping[str, Any] | None
) -> tuple[bool, Any]:
    return energy.stationary(payload, cv_override)


def _energy_electricity(
    payload: Mapping[str, Any], cv_override: Mapping[str, Any] | None
) -> tuple[bool, Any]:
    return energy.electricity(payload)


@dataclass(frozen=True)
class _Question:
    pick: Callable[[str, Mapping[str, Any], Mapping[str, Any]], _Selection]
    quantity: Callable[[Mapping[str, Any]], float]
    energy: EnergyStep | None = None


_BASIC = _Question(_pick_generic, _quantity_basic)
_ELECTRICITY = _Question(_pick_generic, _quantity_basic, _energy_electricity)
_FREIGHT = _Question(_pick_q18, _quantity_q18)

# The dispatcher matches the code exactly (calculate-emission.ts:805-836).
QUESTIONS: Final[dict[str, _Question]] = {
    "Q1": _Question(_pick_generic, _quantity_basic, _energy_q1),
    "Q2": _BASIC,
    "Q3": _BASIC,
    "Q4": _ELECTRICITY,
    "Q5": _ELECTRICITY,
    "Q6": _BASIC,
    "Q7": _BASIC,
    "Q8": _BASIC,
    "Q9": _BASIC,
    "Q10": _Question(_pick_generic, _quantity_q10),
    "Q11": _Question(_pick_generic, _quantity_q11),
    "Q12": _Question(_pick_q12, _quantity_q12),
    "Q13": _FREIGHT,
    "Q14": _Question(_pick_q14, _quantity_q14),
    "Q15": _Question(_pick_q15, _quantity_q15),
    "Q16": _Question(_pick_q16, _quantity_q16),
    "Q17": _Question(_pick_q17, _quantity_q17),
    "Q18": _FREIGHT,
    "Q19": _ELECTRICITY,
}


def _question(code: str) -> _Question:
    question = QUESTIONS.get(code)
    if question is None:
        raise CalculationError(f"Emission calculation not implemented for question code: {code}")
    return question


def _exact(selection: _Selection) -> Decimal:
    raw = selection.raw
    if isinstance(raw, Decimal) and raw.is_finite():
        return raw
    if isinstance(raw, int) and not isinstance(raw, bool):
        return Decimal(raw)
    return jsnum.result(selection.value)


def pick(code: str, year: int, payload: Mapping[str, Any], config: Mapping[str, Any]) -> Pick:
    """The factor `calculate` would use, with the same checks and messages up to that point."""
    selection = _question(code).pick(str(year), payload, config)
    if not jsnum.is_finite(selection.value):
        raise CalculationError(NOT_FINITE)
    return Pick(
        factor=_exact(selection),
        source_key=_text(selection.source_key),
        source_label=_text(selection.source_label),
        unit_label=_text(selection.unit_label),
        context_key=selection.context_key,
        unit_key=selection.unit_key,
        reused_stored_factor=selection.reused,
    )


def calculate(
    code: str,
    year: int,
    payload: Mapping[str, Any],
    config: Mapping[str, Any],
    *,
    cv_override: Mapping[str, Any] | None = None,
) -> Calculation:
    """Today's calculateEmission for one Q-code row. `cv_override` is the site's calorific
    value for this fuel and unit (`{"netCV", "grossCV"}`), used by Q1's physical units only."""
    question = _question(code)
    selection = question.pick(str(year), payload, config)
    quantity = question.quantity(payload)
    emission = jsnum.div(jsnum.mul(quantity, selection.value), 1000.0)
    energy_present, energy_value = (
        question.energy(payload, cv_override) if question.energy else (False, None)
    )
    try:
        stored = jsnum.result(emission)
    except jsnum.NotFinite:
        raise CalculationError(NOT_FINITE) from None
    return Calculation(
        emission=stored,
        factor=jsnum.json_number(selection.value),
        source_key=_text(selection.source_key),
        source_label=_text(selection.source_label),
        unit_label=_text(selection.unit_label),
        context_key=selection.context_key,
        unit_key=selection.unit_key,
        reused_stored_factor=selection.reused,
        energy=energy_value,
        energy_present=energy_present,
    )
