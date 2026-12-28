"""Figures as the person's language writes them, and the check that an answer states only figures
it was given (ADR 0038, decision 8)."""

import re
from collections.abc import Iterable
from contextlib import suppress
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Context, Decimal, InvalidOperation
from typing import Final

NBSP: Final = "\u00a0"
# Group and decimal signs per UI locale, as `Intl.NumberFormat` writes them there.
_SIGNS: Final[dict[str, tuple[str, str]]] = {
    "en": (",", "."),
    "hi": (",", "."),
    "ja": (",", "."),
    "zh": (",", "."),
    "da": (".", ","),
    "de": (".", ","),
    "es": (".", ","),
    "it": (".", ","),
    "nl": (".", ","),
    "pt": (".", ","),
    "fi": (NBSP, ","),
    "fr": ("\u202f", ","),
    "pl": (NBSP, ","),
    "sv": (NBSP, ","),
}
_WIDE: Final = Context(prec=60, rounding=ROUND_HALF_UP)
_SPACES: Final = f" {NBSP}\u202f"
# A run of digits with signs between them, not part of a word or code (Q4, CO2, r1).
_RUN: Final = re.compile(rf"(?<![\w.,])-?\d+(?:[.,{_SPACES}]\d+)*(?!\w)")
_GROUPED: Final = re.compile(r"-?\d{1,3}(?: \d{3})+(?:[.,]\d+)?")
# Longer is a pasted row of numbers, not a figure. Twice this fits `_WIDE`.
_MAX_DIGITS: Final = 30
# Counts, days and months say nothing about emissions; years are checked by nobody.
_SMALL: Final = 31
_YEARS: Final = range(1900, 2101)


@dataclass(frozen=True)
class Figures:
    locale: str

    def amount(self, value: Decimal) -> str:
        """Two decimals as the tables show, four for a figure that would read as nothing."""
        tiny = value != 0 and abs(value) < Decimal("0.01")
        return self._write(value, 4 if tiny else 2)

    def percent(self, value: Decimal) -> str:
        return f"{self._write(value, 1)}%"

    def _write(self, value: Decimal, places: int) -> str:
        group, point = _SIGNS.get(self.locale, _SIGNS["en"])
        rounded = value.quantize(Decimal(1).scaleb(-places), context=_WIDE)
        whole, _, rest = f"{abs(rounded):f}".partition(".")
        sign = "-" if rounded < 0 else ""
        return f"{sign}{_grouped(whole, self.locale).replace(',', group)}{point}{rest}"

    def unknown(self, text: str, given: Iterable[str]) -> list[str]:
        """Figures in `text` that are in none of the `given` texts, also not rounded."""
        known = _Known(
            number
            for source in given
            for run in _RUN.findall(source)
            for piece in {run, *run.split(" ")}
            for number in self._readings(piece)
        )
        spaced = _SIGNS.get(self.locale, _SIGNS["en"])[0] in _SPACES
        out: list[str] = []
        for run in _RUN.findall(text):
            if self._found(run, known):
                continue
            # "Scope 2 100.00" and, where spaces group digits, "2 100.00" look the same.
            missing = [piece for piece in run.split(" ") if not self._found(piece, known)]
            if missing:
                out += [run] if spaced and _GROUPED.fullmatch(run) else missing
        return out

    def _found(self, written: str, known: _Known) -> bool:
        return any(
            _plain(written, number) or known.holds(number) for number in self._readings(written)
        )

    def _readings(self, written: str) -> set[Decimal]:
        """What a figure can mean: the person's own way of writing, or English."""
        if sum(char.isdigit() for char in written) > _MAX_DIGITS:
            return set()
        readings = set()
        for group, point in (_SIGNS.get(self.locale, _SIGNS["en"]), _SIGNS["en"]):
            plain = re.sub(rf"[{re.escape(group)}{_SPACES}]", "", written)
            with suppress(InvalidOperation):
                readings.add(Decimal(plain.replace(point, ".")))
        return readings


class _Known:
    """The figures an answer was given, without their signs: one may be put in words ("fell by
    40")."""

    def __init__(self, numbers: Iterable[Decimal]) -> None:
        self._exact = {abs(number) for number in numbers}
        self._rounded: dict[int, set[Decimal]] = {}

    def holds(self, said: Decimal) -> bool:
        """`said` is one of them, or one rounded to the places `said` is written with ("about
        1,200" for 1,203.4)."""
        said = abs(said)
        if said in self._exact:
            return True
        _, digits, exponent = said.normalize().as_tuple()
        if not isinstance(exponent, int) or len(digits) < 2:
            return False
        if exponent not in self._rounded:
            places = Decimal(1).scaleb(exponent)
            self._rounded[exponent] = {n.quantize(places, context=_WIDE) for n in self._exact}
        return said in self._rounded[exponent]


def _grouped(whole: str, locale: str) -> str:
    if locale != "hi" or len(whole) <= 3:
        return f"{int(whole):,}"
    head, tail = whole[:-3], whole[-3:]
    pairs = [head[max(0, end - 2) : end] for end in range(len(head), 0, -2)]
    return ",".join([*reversed(pairs), tail])


def _plain(written: str, number: Decimal) -> bool:
    if not written.lstrip("-").isdigit():
        return False
    return abs(number) <= _SMALL or int(number) in _YEARS
