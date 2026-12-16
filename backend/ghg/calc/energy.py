"""The energy side value stored as `info.energy` (`energyCalculator.ts`, `calculate-emission.ts`
Q1 and `calculateElectricityEnergy`). Arithmetic in jsnum, numbers out as JSON would store them.

Each function answers `(present, energy)`: `present` is whether today's result object carries an
`energy` key at all (so the stored `info.energy` is replaced, by null when `energy` is None).
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from decimal import Decimal
from pathlib import Path
from typing import Any, Final

from ghg.calc import jsnum
from ghg.calc.jsnum import UNDEFINED, get, json_number, number, truthy

# `src/data/fuelProperties/2025/fuelPropertiesData.ts`: the calorific values only, as JavaScript
# prints the literals.
_FUELS: Final[dict[str, Any]] = json.loads(
    Path(__file__).with_name("fuel_properties_2025.json").read_text(encoding="utf-8"),
    parse_float=Decimal,
)

PHYSICAL_UNITS: Final = ("tonnes", "litres", "cubic_metres", "kg")
ENERGY_UNITS: Final = ("kwh_net_cv", "kwh_gross_cv", "kwh", "gj")
_CV_KEY: Final = {
    "tonnes": "gj_per_tonne",
    "cubic_metres": "gj_per_m3",
    "kg": "kwh_per_kg",
    "litres": "kwh_per_litre",
}
# Calorific values per kg and per litre are in kWh, converted at 1 kWh = 0.0036 GJ.
_KWH_BASED: Final = ("kg", "litres")
_KWH_TO_GJ: Final = 0.0036

Energy = dict[str, Any]
_Gj = tuple[float | None, float | None]  # (energy in GJ, calorific factor used)


def _round3(x: float) -> float:
    return jsnum.div(jsnum.math_round(jsnum.mul(x, 1000.0)), 1000.0)


def _in_gj(fuel: str, consumption: float, unit: str, cv_type: str) -> _Gj:
    """calculateEnergyInGJ: (None, None) wherever today's answer has `energy_gj: null`."""
    props = _FUELS.get(fuel)
    if props is None:
        return None, None
    cv_data = props["netCV" if cv_type == "net" else "grossCV"]
    if unit in _CV_KEY:
        raw = get(cv_data, _CV_KEY[unit])
        if raw is UNDEFINED:
            return None, None
        cv = number(raw)
        energy = jsnum.mul(consumption, cv)
        if unit in _KWH_BASED:
            energy = jsnum.mul(energy, _KWH_TO_GJ)
        return _round3(energy), None if raw is None else cv
    if unit in ("kwh_net_cv", "kwh"):
        if cv_type != "net":
            return None, None
        return _round3(jsnum.mul(consumption, _KWH_TO_GJ)), _KWH_TO_GJ
    if unit == "kwh_gross_cv":
        if cv_type != "gross":
            return None, None
        return _round3(jsnum.mul(consumption, _KWH_TO_GJ)), _KWH_TO_GJ
    if unit == "gj":
        if cv_type != "net":
            return None, None
        return _round3(consumption), 1.0
    return None, None


def _both_cv(fuel: str, consumption: float, unit: str) -> tuple[_Gj, _Gj]:
    return _in_gj(fuel, consumption, unit, "net"), _in_gj(fuel, consumption, unit, "gross")


def _with_custom_cv(
    fuel: str, consumption: float, unit: str, custom: Mapping[str, Any] | None
) -> tuple[_Gj, _Gj]:
    """calculateEnergyWithCustomCV: a site's own net (and optional gross) calorific value."""
    if custom is None:
        return _both_cv(fuel, consumption, unit)
    if consumption <= 0:
        return (None, None), (None, None)
    if unit in ENERGY_UNITS:
        return _both_cv(fuel, consumption, unit)
    conversion = _KWH_TO_GJ if unit in _KWH_BASED else 1.0
    net_cv = number(get(custom, "netCV"))
    net = jsnum.mul(jsnum.mul(consumption, net_cv), conversion)
    gross_raw = get(custom, "grossCV")
    gross: float | None = None
    if truthy(gross_raw):
        gross = jsnum.mul(jsnum.mul(consumption, number(gross_raw)), conversion)
    gross_cv = None if gross_raw is None or gross_raw is UNDEFINED else number(gross_raw)
    return (
        (_round3(net), net_cv),
        (_round3(gross) if gross is not None and truthy(gross) else None, gross_cv),
    )


def _pair(gj: _Gj) -> Energy:
    return {"gj": json_number(gj[0]), "cv_factor": json_number(gj[1])}


def stationary(
    payload: Mapping[str, Any], cv_override: Mapping[str, Any] | None
) -> tuple[bool, Energy | None]:
    """Q1, after its emission: physical units through the fuel's (or the site's) calorific
    values, energy units as net only, rounded to three decimals."""
    fuel_type, unit, consumption = (
        get(payload, "type"),
        get(payload, "unit"),
        get(payload, "consumption"),
    )
    if not (truthy(fuel_type) and truthy(unit) and truthy(consumption)):
        return False, None
    value = number(consumption)
    if jsnum.is_nan(value) or value < 0:
        return False, None
    fuel = jsnum.js_string(fuel_type)
    if isinstance(unit, str) and unit in PHYSICAL_UNITS:
        net, gross = _with_custom_cv(fuel, value, unit, cv_override)
        if net[0] is None:
            return True, None
        return True, {
            "energy_gj": json_number(net[0]),
            "cv_factor_used": json_number(net[1]),
            "cv_type": "net",
            "energy_net_cv": _pair(net),
            "energy_gross_cv": _pair(gross),
        }
    if isinstance(unit, str) and unit in ENERGY_UNITS:
        gj, cv = _in_gj(fuel, value, unit, "net")
        if gj is None:
            return True, None
        return True, {
            "energy_gj": json_number(gj),
            "cv_factor_used": json_number(cv),
            "cv_type": "net",
        }
    return True, None


def electricity(payload: Mapping[str, Any]) -> tuple[bool, Energy | None]:
    """Q4, Q5 and Q19: kWh times 0.0036, unrounded, only for the unit `kwh`."""
    unit, consumption = get(payload, "unit"), get(payload, "consumption")
    if not (isinstance(unit, str) and unit == "kwh") or not truthy(consumption):
        return False, None
    value = number(consumption)
    if jsnum.is_nan(value) or value < 0:
        return False, None
    return True, {
        "energy_gj": json_number(jsnum.mul(value, _KWH_TO_GJ)),
        "cv_factor_used": json_number(_KWH_TO_GJ),
        "cv_type": "net",
    }
