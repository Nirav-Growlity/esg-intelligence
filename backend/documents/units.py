"""The units customers write, to catch one read as another: MWh entered as kWh is a thousand times
too little. A unit that is not listed is nobody's mistake, so it is let through."""

import re
from typing import Final

# In joules, grams, millilitres and metres.
_ENERGY: Final = {
    ("wh", "watthour"): 3_600,
    ("kwh", "kwhr", "kilowatthour"): 3_600_000,
    ("mwh", "mwhr", "megawatthour"): 3_600_000_000,
    ("gwh", "gwhr", "gigawatthour"): 3_600_000_000_000,
    # "Million units", as Indian power bills count.
    ("mu",): 3_600_000_000_000,
    ("mj", "megajoule"): 1_000_000,
    ("gj", "gigajoule"): 1_000_000_000,
    ("tj", "terajoule"): 1_000_000_000_000,
    ("therm",): 105_505_585,
    ("mmbtu",): 1_055_055_853,
}
_WEIGHT: Final = {
    ("g", "gm", "gram"): 1,
    ("lb", "pound"): 454,
    ("kg", "kilo", "kilogram"): 1_000,
    ("quintal", "qtl"): 100_000,
    ("t", "mt", "ton", "tonne", "metricton", "metrictonne"): 1_000_000,
}
# "ML" is left out: it may be a millilitre or a megalitre. A gallon is some gallon, and no litre.
_VOLUME: Final = {
    ("l", "lt", "ltr", "litre", "liter"): 1_000,
    ("gal", "gallon"): 3_785,
    ("kl", "kilolitre", "kiloliter", "m3", "cbm", "cum", "cubicmetre", "cubicmeter"): 1_000_000,
}
_DISTANCE: Final = {("km", "kilometre", "kilometer"): 1_000, ("mi", "mile"): 1_609}

_UNITS: Final[dict[str, tuple[str, int]]] = {
    name: (kind, size)
    for kind, sizes in (
        ("energy", _ENERGY),
        ("weight", _WEIGHT),
        ("volume", _VOLUME),
        ("distance", _DISTANCE),
    )
    for names, size in sizes.items()
    for name in names
}

_COUNTS: Final = {
    "thousand": 1_000,
    "lakh": 100_000,
    "lac": 100_000,
    "million": 1_000_000,
    "mn": 1_000_000,
    "crore": 10_000_000,
    "cr": 10_000_000,
}
# "'000 kWh", "1,000 kWh", "kWh x 1000", "Lakh kWh"; not the 33 of 33t, nor 100% renewable.
_COUNT: Final = re.compile(
    r"(?<![\w.,])(?:x\s*)?(?:(1(?:,?0{2,3})+|0{3})(?:'s\b)?(?![\d%])"
    rf"|({'|'.join(_COUNTS)})s?\b)",
    re.IGNORECASE,
)
_ASIDE: Final = re.compile(r"[(\[]([^()\[\]]*)[)\]]")


def _read(text: str) -> tuple[int, tuple[str, int] | None]:
    """How many of which unit it counts in. An option may stand behind its group and say more in
    brackets: "Energy - kWh (Net CV)". Brackets with nothing but a count are one: "kWh (000's)"."""
    text = text.replace("³", "3").replace("\u2019", "'")
    asides = _ASIDE.findall(text)
    main = _ASIDE.sub(" ", text).strip() or " ".join(asides)
    main = main.rpartition(" - ")[2]
    counts = [a for a in asides if re.fullmatch(r"\W*(?:in\b)?\W*", _COUNT.sub(" ", a))]
    count = 1
    for digits, word in _COUNT.findall(" ".join((main, *counts))):
        # "000" is the thousands' own way of writing.
        count *= _COUNTS[word.lower()] if word else int(digits.replace(",", "")) or 1_000
    name = "".join(c for c in _COUNT.sub(" ", main).lower() if c.isalnum())
    unit = _UNITS.get(name) or _UNITS.get(name.removesuffix("s"))
    return count, unit and (unit[0], unit[1] * count)


def differ(written: str, option: str) -> bool:
    """Whether the option is a unit and the text a different one, or many of something else."""
    (count, one), (_, other) = _read(written), _read(option)
    if other is None:
        return False
    return count > 1 if one is None else one != other


def other_size(written: str, option: str) -> bool:
    """Whether both measure the same thing, in units of another size. Thousands of a thing with
    no unit of its own ("'000 units") are of another size than any."""
    (count, one), (_, other) = _read(written), _read(option)
    if other is None:
        return False
    return count > 1 if one is None else one[0] == other[0] and one != other


def named_in(label: str) -> str:
    """The unit a field's own label gives its amounts: "Tonnes", "Quantity Processed (kg)"."""
    return next((text for text in (label, *_ASIDE.findall(label)) if _read(text)[1]), "")
