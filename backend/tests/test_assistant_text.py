"""The pure parts of an answer: marks in streamed text and the check on its figures."""

import time
from decimal import Decimal

import pytest

from assistant.figures import NBSP, Figures
from assistant.marks import Mark, Marks


def read(*pieces: str) -> list[str | Mark]:
    marks = Marks()
    out: list[str | Mark] = []
    for part in [*(p for piece in pieces for p in marks.feed(piece)), *marks.flush()]:
        if isinstance(part, str) and out and isinstance(out[-1], str):
            out[-1] += part
        else:
            out.append(part)
    return out


def test_a_mark_is_found_wherever_the_pieces_break() -> None:
    text = "Here it is.\n[[table:r1]]\nPune leads."
    whole = ["Here it is.\n", Mark("table", "r1"), "\nPune leads."]

    assert read(text) == whole
    assert read(*text) == whole
    assert read(text[:14], text[14:20], text[20:]) == whole


@pytest.mark.parametrize(
    "text",
    ["a [link](x) b", "ends with [", "[[table:r1", "[[image:r1]]", "[[table:r1 \nnext", "[["],
)
def test_other_brackets_stay_text(text: str) -> None:
    assert read(text) == [text]
    assert read(*text) == [text]


def test_text_before_a_possible_mark_is_not_held_back() -> None:
    assert list(Marks().feed("Pune leads. [[tab")) == ["Pune leads. "]


@pytest.mark.parametrize(
    ("locale", "written"),
    [
        ("en", "1,234,567.89"),
        ("de", "1.234.567,89"),
        ("sv", f"1{NBSP}234{NBSP}567,89"),
        ("hi", "12,34,567.89"),
        ("xx", "1,234,567.89"),
    ],
)
def test_amounts_are_written_as_the_locale_does(locale: str, written: str) -> None:
    assert Figures(locale).amount(Decimal("1234567.885")) == written


def test_small_and_negative_amounts() -> None:
    figures = Figures("en")
    assert figures.amount(Decimal("0.0042")) == "0.0042"
    assert figures.amount(Decimal("-12.5")) == "-12.50"
    assert figures.amount(Decimal(0)) == "0.00"
    assert figures.percent(Decimal("-8.349")) == "-8.3%"


GIVEN = ["Total: 1,203.40 tCO2e, was 1,310.02 (-8.1%)", "I used 500 litres"]


@pytest.mark.parametrize(
    "text",
    [
        "Your total is **1,203.40 tCO2e**.",
        "About 1,200 tCO2e, down 8.1% from 1,310.",
        "3 sites in 2025, for Q4 and CO2e, FY 2025-26.",
        "You typed 500 litres.",
    ],
)
def test_given_figures_pass(text: str) -> None:
    assert Figures("en").unknown(text, GIVEN) == []


@pytest.mark.parametrize(
    ("text", "figure"),
    [("The total is 1,230.40.", "1,230.40"), ("Roughly 900 tCO2e.", "900"), ("Up 12.5%.", "12.5")],
)
def test_a_figure_from_nowhere_is_named(text: str, figure: str) -> None:
    assert Figures("en").unknown(text, GIVEN) == [figure]


def test_figures_are_read_as_the_locale_writes_them() -> None:
    given = ["Total: 1.203,40 tCO2e"]
    assert Figures("de").unknown("Insgesamt 1.203,40 tCO2e.", given) == []
    assert Figures("de").unknown("Insgesamt 1.302,40 tCO2e.", given) == ["1.302,40"]


def test_a_label_that_ends_in_a_number_is_not_part_of_the_figure() -> None:
    given = ["Scope 2: 1,234.50; Scope 3: 100.00"]

    assert Figures("en").unknown("Scope 2 1,234.50 and Scope 3 100.00", given) == []
    assert Figures("en").unknown("Scope 2 200.00", given) == ["200.00"]
    assert Figures("sv").unknown("Totalt 2 200,00", given) == ["2 200,00"]


def test_a_pasted_row_of_numbers_is_read_one_by_one() -> None:
    """Together they are one number of 100 digits, which no rounding can hold."""
    row = " ".join(str(n) for n in range(4001, 4026))

    assert Figures("en").unknown(f"The first is 4001, not 9,876.54. {row}", [row]) == ["9,876.54"]
    assert Figures("en").unknown("9" * 40, [row]) == ["9" * 40]


def test_checking_many_figures_is_quick() -> None:
    given = [" ; ".join(f"{n}.{n % 97:02d}" for n in range(1000, 9000))]
    said = " ; ".join(f"{n}.98" for n in range(1000, 2000))
    began = time.perf_counter()

    assert len(Figures("en").unknown(said, given)) == 1000
    assert time.perf_counter() - began < 2
