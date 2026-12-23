"""Sector, sub-sector and industry: the ISIC list, today's older sector names mapped onto it, and
whether an organization follows it (organizations.md, "Sector classification").

`isic.json` is today's `isic_classification.json` with the repeated keys left out. The `LEGACY_*`
sectors in it are kept for organizations saved with them; no form offers them.
"""

import json
import re
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from typing import Final, NamedTuple

DATA = Path(__file__).resolve().parent / "isic.json"


@dataclass(frozen=True)
class Entry:
    code: str
    name: str
    slug: str = ""

    def named(self, key: str) -> bool:
        return key in (_key(self.name), _key(self.code), _key(self.slug))


@dataclass(frozen=True)
class SubSector(Entry):
    id: int = 0
    industries: tuple[Entry, ...] = ()


@dataclass(frozen=True)
class Sector(Entry):
    id: int = 0
    # What a row stores: the name, except for the older sectors.
    value: str = ""
    sub_sectors: tuple[SubSector, ...] = field(default=())

    @property
    def legacy(self) -> bool:
        return self.code.startswith("LEGACY")

    def named(self, key: str) -> bool:
        return key == _key(self.value) or super().named(key)


# Older sector value -> its ISIC section, and the divisions its sub-sectors may land in.
_LEGACY: Final[dict[str, tuple[str, tuple[str, ...]]]] = {
    "food_and_beverage": ("C", ("10", "11")),
    "manufacturing_light": ("C", ("13", "14", "15", "16", "17", "18", "31", "32", "33")),
    "manufacturing_heavy": ("C", ("20", "21", "22", "23", "24", "35", "36", "37", "38", "39")),
    "manufacturing_advanced": ("C", ("25", "26", "27", "28", "29", "30", "33")),
    "construction": ("F", ("41", "42", "43")),
    "transport": ("H", ("49", "50", "51", "52", "53")),
    "ict": ("J", ("58", "59", "60", "61", "62", "63")),
}


def _key(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip()).lower()


@cache
def sectors() -> tuple[Sector, ...]:
    raw = json.loads(DATA.read_text(encoding="utf-8"))
    return tuple(
        Sector(
            **{
                **sector,
                "sub_sectors": tuple(
                    SubSector(**{**sub, "industries": tuple(Entry(**i) for i in sub["industries"])})
                    for sub in sector["sub_sectors"]
                ),
            }
        )
        for sector in raw
    )


def isic_sectors() -> list[Sector]:
    """The 22 sections the forms offer."""
    return [sector for sector in sectors() if not sector.legacy]


def form_sectors() -> list[Sector]:
    """The offered sections, and the older sectors no section replaces: an organization keeps one of
    those, with its sub-sectors, until it picks a section."""
    return [sector for sector in sectors() if sector.value not in _LEGACY]


class Resolved(NamedTuple):
    sector: Sector | None
    sub_sector: SubSector | None


def _find_sub(sector: Sector, key: str, *, by_id: bool) -> SubSector | None:
    if by_id:
        number = int(key) if key.isdecimal() else None
        return next((sub for sub in sector.sub_sectors if sub.id == number), None)
    return next(
        (sub for sub in sector.sub_sectors if key and (sub.named(key) or str(sub.id) == key)), None
    )


def resolve(sector: str, sub_sector: str = "") -> Resolved:
    """The listed sector and sub-sector a stored or sent pair stands for
    (organization-classification.ts:24-55)."""
    key, sub_key = _key(sector), _key(sub_sector)
    configured = next((s for s in sectors() if key and (s.named(key) or str(s.id) == key)), None)
    # A sector given by its number takes its sub-sector by number too.
    by_id = configured is not None and not configured.named(key)
    legacy = _LEGACY.get(key) or (_LEGACY.get(configured.value) if configured else None)
    selected = next(s for s in sectors() if s.code == legacy[0]) if legacy else configured
    if selected is None:
        return Resolved(None, None)
    found = _find_sub(selected, sub_key, by_id=by_id)
    if found is None and sub_key:
        # An older sub-sector names an ISIC group or class; the division above it is the answer.
        # Today's app does the same for a current sector, so this isn't limited to older ones.
        older = _find_sub(configured, sub_key, by_id=by_id) if legacy and configured else None
        industry_key = _key(older.code) if older else sub_key
        divisions = legacy[1] if legacy else ("",)
        found = next(
            (
                sub
                for sub in selected.sub_sectors
                for industry in sub.industries
                if industry.named(industry_key) and industry.code.startswith(divisions)
            ),
            None,
        )
    return Resolved(selected, found)


def industry_name(sub_sector: SubSector | None, industry: str) -> str:
    """The industry by name when it is stored as its code, else as stored."""
    listed = sub_sector.industries if sub_sector else ()
    return next((entry.name for entry in listed if entry.code == industry), industry)


def follows_isic(sector: str, sub_sector: str, industry: str) -> bool:
    """All three stored by name, each inside the one before. From then on only staff change them."""
    return any(
        industry == entry.name
        for section in isic_sectors()
        if section.value == sector
        for sub in section.sub_sectors
        if sub.name == sub_sector
        for entry in sub.industries
    )
