"""A site's own calorific values (today's `siteFuelCVOverrides.ts`), in the shape
`ghg.calc.calculate(..., cv_override=)` and `ghg.calc.energy` take: `{"netCV", "grossCV"}`.

Read in the caller's org scope (the manager filters to it).
"""

from collections.abc import Iterable
from decimal import Decimal
from typing import Any
from uuid import UUID

from sites.models import SiteFuelCvOverride

CvOverride = dict[str, Decimal | None]


def _shape(row: SiteFuelCvOverride) -> CvOverride:
    # Today the stored text is truthy even for 0, so only a missing gross value becomes null.
    return {"netCV": row.net_cv_value, "grossCV": row.gross_cv_value}


def cv_override_for(site_id: UUID, fuel: Any, unit: Any) -> CvOverride | None:
    """getCVOverrideForFuel: the site's value for this fuel and unit, or None.

    Today's entry calculation looks it up for Q1 only, with the payload's `type` and `unit`
    (calculate-emission.ts:79); anything but text finds nothing.
    """
    if not isinstance(fuel, str) or not isinstance(unit, str):
        return None
    row = SiteFuelCvOverride.objects.filter(site_id=site_id, fuel_type_key=fuel, unit=unit).first()
    return _shape(row) if row is not None else None


def merged_overrides(site_ids: Iterable[UUID]) -> dict[str, CvOverride]:
    """`fuel:unit` to override over several sites, as the intensity calculator merges them: a
    later site's value replaces an earlier one's for the same key (intensity.md E3, kept)."""
    order = list(dict.fromkeys(site_ids))
    rows = SiteFuelCvOverride.objects.filter(site_id__in=order)
    by_site: dict[UUID, list[SiteFuelCvOverride]] = {}
    for row in rows:
        by_site.setdefault(row.site_id, []).append(row)
    merged: dict[str, CvOverride] = {}
    for site_id in order:
        for row in by_site.get(site_id, []):
            merged[f"{row.fuel_type_key}:{row.unit}"] = _shape(row)
    return merged
