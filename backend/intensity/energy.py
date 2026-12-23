"""Energy consumed in GJ for intensity: today's `calculateEntriesEnergySync`
(calculateEntriesEnergy.ts:206-262), fed as `calculateTotalEnergy` feeds it
(intensity-calculator/index.ts:240-321).

Each row's GJ is today's double result, worked out through `jsnum` like the entry's own energy
(ADR 0016); the rows are then added as `Decimal`. Every row value has at most three decimals,
so the exact sum is what today's rounded double total shows.
"""

import math
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Any, Final
from uuid import UUID

from ghg.calc import jsnum
from ghg.calc.energy import _with_custom_cv  # today's calculateEnergyWithCustomCV
from ghg.calc.jsnum import get, truthy
from ghg.totals.rows import EXACT

# Fetched by the calculator; the engine counts only Q1, Q4, Q5 and Q19, so Q2 is read and dropped
# and Q5 is never read (intensity.md E2, kept).
FETCHED_CODES: Final = ("Q1", "Q2", "Q4", "Q19")
_COUNTED: Final = ("Q1", "Q4", "Q5", "Q19")
_KWH_TO_GJ: Final = 0.0036

# JavaScript's StrWhiteSpaceChar, which parseFloat skips before the number.
_JS_SPACE: Final = "".join(
    map(chr, (0x20, 0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0xA0, 0x1680, *range(0x2000, 0x200B)))
) + "".join(map(chr, (0x2028, 0x2029, 0x202F, 0x205F, 0x3000, 0xFEFF)))
_FLOAT_PREFIX: Final = re.compile(
    r"[+-]?(?:Infinity|(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)", re.ASCII
)


@dataclass(frozen=True)
class EnergyRow:
    site_id: UUID
    question_code: str
    info: Any


def parse_float(value: Any) -> float:
    """`parseFloat(String(value || 0))`: the longest numeric prefix, NaN when there is none."""
    if not truthy(value):
        return 0.0
    if isinstance(value, (int, float, Decimal)) and not isinstance(value, bool):
        return jsnum.number(value)
    match = _FLOAT_PREFIX.match(jsnum.js_string(value).lstrip(_JS_SPACE))
    if match is None:
        return math.nan
    text = match.group(0)
    if text.lstrip("+-") == "Infinity":
        return -math.inf if text.startswith("-") else math.inf
    return float(text)


def _round3(x: float) -> float:
    return jsnum.div(jsnum.math_round(jsnum.mul(x, 1000.0)), 1000.0)


def fuel_energy(
    info: Mapping[str, Any], overrides: Mapping[str, Mapping[str, Any]]
) -> tuple[float | None, float | None]:
    """calculateQ1Energy: the net and gross GJ, with the site's calorific value when one is
    stored."""
    fuel, unit = get(info, "type"), get(info, "unit")
    consumption = parse_float(get(info, "consumption"))
    # NaN passes this check, as today, and makes the whole total null.
    if not truthy(fuel) or not truthy(unit) or consumption <= 0:
        return None, None
    fuel_key, unit_key = jsnum.js_string(fuel), jsnum.js_string(unit)
    custom = overrides.get(f"{fuel_key}:{unit_key}")
    (net, _), (gross, _) = _with_custom_cv(fuel_key, consumption, unit_key, custom)
    return net, gross


def _electricity(info: Mapping[str, Any]) -> float | None:
    """calculateElectricityEnergy: the number is kWh whatever the unit says (E2)."""
    consumption = parse_float(get(info, "consumption"))
    if consumption <= 0:
        return None
    return _round3(jsnum.mul(consumption, _KWH_TO_GJ))


def row_energy(code: str, info: Any, overrides: Mapping[str, Mapping[str, Any]]) -> float | None:
    if not isinstance(info, Mapping) or code not in _COUNTED:
        return None
    return fuel_energy(info, overrides)[0] if code == "Q1" else _electricity(info)


def total_energy(
    rows: Iterable[EnergyRow], overrides: Mapping[str, Mapping[str, Any]]
) -> Decimal | None:
    """Net GJ over the rows, or None when there are no rows or the total is not above 0.

    `overrides` is every row's site merged into one map (`sites.cv_overrides.merged_overrides`),
    so one site's value applies to all (E3, kept).
    """
    listed = list(rows)
    if not listed:
        return None
    total = Decimal(0)
    for row in listed:
        gj = row_energy(row.question_code, row.info, overrides)
        if gj is None:
            continue
        exact = jsnum.json_number(gj)
        # A NaN row makes today's total NaN, which is not above 0. Infinity cannot be held; it
        # would show as no value on today's screen too (JSON null).
        if exact is None:
            return None
        with localcontext(EXACT):
            total += exact
    total = total.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    return total if total > 0 else None
