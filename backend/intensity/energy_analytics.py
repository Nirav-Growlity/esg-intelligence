"""The energy a site used in a month, split into renewable and not (today's
`getEnergyAnalyticsDataForDateRange` and `calculateEntriesEnergySync`, ADR 0036).

A fuel entry's GJ is today's double result (ADR 0016), to three decimals; the rows are then added
as `Decimal`. Electricity is added as today's SQL adds it, `SUM(consumption * 0.0036)`, and rounded
once, where intensity (`energy.py`) rounds each entry.
"""

import json
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, localcontext
from pathlib import Path
from typing import Any, Final
from uuid import UUID

from ghg.calc import jsnum
from ghg.totals.rows import EXACT, counted_entries
from intensity.cv_settings import fuel_name
from intensity.energy import fuel_energy
from intensity.numerators import mysql_decimal
from orgs.models import Organization
from sites.cv_overrides import merged_overrides

# `category` of `src/data/fuelProperties/2025/fuelPropertiesData.ts`; today's `subCategory` never
# disagrees with it on what is renewable.
_CATEGORIES: Final[dict[str, str]] = json.loads(
    Path(__file__).with_name("fuel_categories_2025.json").read_text(encoding="utf-8")
)
_RENEWABLE: Final = ("Biogas", "Biomass", "Biofuel")
# isRenewableFuel: a fuel the table lacks goes by its name.
_RENEWABLE_NAMES: Final = ("biogas", "biomass", "biofuel", "biodiesel", "bioethanol")
_UNKNOWN: Final = "Unknown"
_KWH_TO_GJ: Final = Decimal("0.0036")
_PURCHASED: Final = ("Q4", "Q5")
_RENEWABLE_ELECTRICITY: Final = "Q19"


@dataclass(frozen=True)
class FuelEnergy:
    fuel_key: str
    fuel_name: str
    category: str
    renewable: bool
    net: Decimal
    gross: Decimal
    emission: Decimal


@dataclass(frozen=True)
class EnergyAnalytics:
    fuels: tuple[FuelEnergy, ...]
    purchased_energy: Decimal
    renewable_electricity: Decimal
    total_net: Decimal
    total_gross: Decimal

    @property
    def fuel_combustion(self) -> Decimal:
        return sum((f.net for f in self.fuels if not f.renewable), Decimal(0))

    @property
    def renewable_fuels(self) -> Decimal:
        return sum((f.net for f in self.fuels if f.renewable), Decimal(0))

    @property
    def non_renewable(self) -> Decimal:
        return self.fuel_combustion + self.purchased_energy

    @property
    def renewable(self) -> Decimal:
        return self.renewable_electricity + self.renewable_fuels


def _round3(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def _gj(value: float | None) -> Decimal | None:
    return None if value is None else jsnum.json_number(value)


def _is_renewable(fuel_key: str) -> bool:
    category = _CATEGORIES.get(fuel_key)
    if category is not None:
        return category in _RENEWABLE
    lower = fuel_key.lower()
    return any(name in lower for name in _RENEWABLE_NAMES)


def energy_analytics(org: Organization, site_id: UUID, month: int, year: int) -> EnergyAnalytics:
    """The month's counted rows of the site; the caller checks who may see it."""
    rows = counted_entries(org).filter(site_id=site_id, month=month, year=year)
    with localcontext(EXACT):
        fuels = _fuels(rows.filter(question_code="Q1").values_list("info", "emission"), site_id)
        power = dict.fromkeys((*_PURCHASED, _RENEWABLE_ELECTRICITY), Decimal(0))
        for code, info in rows.filter(question_code__in=list(power)).values_list(
            "question_code", "info"
        ):
            if isinstance(info, dict) and "consumption" in info:
                power[code] += (mysql_decimal(info["consumption"]) or Decimal(0)) * _KWH_TO_GJ
        electricity = sum(power.values(), Decimal(0))
        return EnergyAnalytics(
            fuels=fuels,
            # Each question is rounded, then added, as today.
            purchased_energy=sum((_round3(power[code]) for code in _PURCHASED), Decimal(0)),
            renewable_electricity=_round3(power[_RENEWABLE_ELECTRICITY]),
            total_net=_round3(sum((f.net for f in fuels), Decimal(0)) + electricity),
            total_gross=_round3(sum((f.gross for f in fuels), Decimal(0)) + electricity),
        )


def _fuels(rows: Any, site_id: UUID) -> tuple[FuelEnergy, ...]:
    overrides = merged_overrides([site_id])
    net: dict[str, Decimal] = {}
    gross: dict[str, Decimal] = {}
    emission: dict[str, Decimal] = {}
    for info, emitted in rows:
        if not isinstance(info, dict) or not jsnum.truthy(info.get("type")):
            continue
        key = jsnum.js_string(info["type"])
        emission[key] = emission.get(key, Decimal(0)) + (emitted or Decimal(0))
        row_net, row_gross = (_gj(value) for value in fuel_energy(info, overrides))
        # Without net energy the entry has none, whatever its gross figure.
        if row_net is None:
            continue
        net[key] = net.get(key, Decimal(0)) + row_net
        gross[key] = gross.get(key, Decimal(0)) + (row_gross or Decimal(0))
    fuels = (
        FuelEnergy(
            fuel_key=key,
            fuel_name=fuel_name(key),
            category=_CATEGORIES.get(key, _UNKNOWN),
            renewable=_is_renewable(key),
            net=net[key],
            gross=gross[key],
            emission=emission[key],
        )
        for key in net
    )
    return tuple(sorted(fuels, key=lambda f: (-f.net, f.fuel_name)))
