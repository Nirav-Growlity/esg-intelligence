"""The rows of a site's calorific value settings (today's `getFuelCVSettingsForSite`): every fuel
and physical unit the site's Q1 entries use that the fuel table has a net value for, with the
table's values and the site's own.

Read in the caller's org scope (the managers filter to it).
"""

import json
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any, Final
from uuid import UUID

from django.db.models import Count
from django.db.models.fields.json import KeyTextTransform

from ghg.models import Entry
from sites.models import SiteFuelCvOverride

# The same table entry energy uses (`ghg/calc/energy.py`), read here for its values only.
_FUELS: Final[dict[str, Any]] = json.loads(
    (Path(__file__).parents[1] / "ghg" / "calc" / "fuel_properties_2025.json").read_text(
        encoding="utf-8"
    ),
    parse_float=Decimal,
)
# `fuelName` of `src/data/fuelProperties/2025/fuelPropertiesData.ts`.
_NAMES: Final[dict[str, str]] = json.loads(
    Path(__file__).with_name("fuel_names_2025.json").read_text(encoding="utf-8")
)
# getSystemDefaultCV: the table column and the label each physical unit is shown with. Energy
# units (kWh, GJ) convert at a fixed rate and never appear.
_UNITS: Final = {
    "tonnes": ("gj_per_tonne", "GJ/tonne"),
    "cubic_metres": ("gj_per_m3", "GJ/m³"),
    "kg": ("kwh_per_kg", "kWh/kg"),
    "litres": ("kwh_per_litre", "kWh/litre"),
}


@dataclass(frozen=True)
class FuelCvSetting:
    fuel_type_key: str
    fuel_name: str
    unit: str
    unit_label: str
    system_net_cv: Decimal
    system_gross_cv: Decimal | None
    custom_net_cv: Decimal | None
    custom_gross_cv: Decimal | None
    is_custom: bool
    entry_count: int


def fuel_name(fuel: str) -> str:
    return _NAMES.get(fuel, fuel)


def _system(fuel: str, unit: str) -> tuple[Decimal | None, Decimal | None, str] | None:
    props = _FUELS.get(fuel)
    column = _UNITS.get(unit)
    if props is None or column is None:
        return None
    key, label = column
    return props["netCV"].get(key), props["grossCV"].get(key), label


def fuel_cv_settings(site_id: UUID) -> list[FuelCvSetting]:
    """getUsedFuelTypesForSite counts the site's undeleted Q1 entries, approved or not, by
    `info.type` and `info.unit`, most used first."""
    used = (
        Entry.objects.filter(site_id=site_id, question_code="Q1", deleted_at__isnull=True)
        .annotate(fuel=KeyTextTransform("type", "info"), unit=KeyTextTransform("unit", "info"))
        .filter(fuel__isnull=False, unit__isnull=False)
        .values("fuel", "unit")
        .annotate(entries=Count("id"))
        # Today's ties come back in no set order; fuel and unit make it stable.
        .order_by("-entries", "fuel", "unit")
    )
    overrides = {
        (row.fuel_type_key, row.unit): row
        for row in SiteFuelCvOverride.objects.filter(site_id=site_id)
    }
    settings: list[FuelCvSetting] = []
    for group in used:
        fuel, unit = group["fuel"], group["unit"]
        system = _system(fuel, unit)
        if system is None:
            continue
        net, gross, label = system
        if net is None:
            continue
        override = overrides.get((fuel, unit))
        settings.append(
            FuelCvSetting(
                fuel_type_key=fuel,
                fuel_name=fuel_name(fuel),
                unit=unit,
                unit_label=label,
                system_net_cv=net,
                system_gross_cv=gross,
                custom_net_cv=override.net_cv_value if override else None,
                custom_gross_cv=override.gross_cv_value if override else None,
                is_custom=override is not None,
                entry_count=group["entries"],
            )
        )
    return settings
