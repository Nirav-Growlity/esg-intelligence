"""jsnum against JavaScript (ADR 0016). The expected texts were printed by Node."""

import math
import struct
from decimal import Decimal
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from ghg.calc import jsnum

finite = st.floats(allow_nan=False, allow_infinity=False)


@given(finite)
def test_to_string_round_trips_every_finite_double(x: float) -> None:
    assert float(jsnum.to_string(x)) == x


@given(finite)
def test_to_string_has_the_shortest_digits(x: float) -> None:
    # Same value and digits as Python's repr, which is the shortest round-trip form too.
    assert Decimal(jsnum.to_string(x)) == Decimal(repr(x))


@given(st.integers(min_value=0, max_value=2**64 - 1))
def test_to_string_of_any_bit_pattern(bits: int) -> None:
    (x,) = struct.unpack("<d", struct.pack("<Q", bits))
    text = jsnum.to_string(x)
    if math.isnan(x):
        assert text == "NaN"
    elif math.isinf(x):
        assert text in ("Infinity", "-Infinity")
    else:
        assert float(text) == x
        mantissa = text.lstrip("-").split("e")[0]
        # Plain notation from 1e-6 up to 1e21, exponent notation outside it.
        assert ("e" in text) == (x != 0 and not 1e-6 <= abs(x) < 1e21)
        assert not mantissa.endswith(".")


@pytest.mark.parametrize(
    ("x", "text"),
    [
        (1e21, "1e+21"),
        (1e-7, "1e-7"),
        (123e-20, "1.23e-18"),
        (0.000001, "0.000001"),
        (0.0000012345, "0.0000012345"),
        (1.5e300, "1.5e+300"),
        (-0.0, "0"),
        (2.0**53, "9007199254740992"),
        (0.1 + 0.2, "0.30000000000000004"),
        (100.0, "100"),
        (1e20, "100000000000000000000"),
        (123456789012345680000.0, "123456789012345680000"),
        (5e-324, "5e-324"),
        (1.7976931348623157e308, "1.7976931348623157e+308"),
        (-1.5e-9, "-1.5e-9"),
        (0.18710000000000002, "0.18710000000000002"),
        (1.0344423000000001e-9, "1.0344423000000001e-9"),
        (3.3650325016421496e50, "3.3650325016421496e+50"),
        (1 / 3, "0.3333333333333333"),
        (-2 / 3, "-0.6666666666666666"),
        (4.35, "4.35"),
        (1e100, "1e+100"),
        (999999999999999900000.0, "999999999999999900000"),
        (0.00001, "0.00001"),
        (math.nan, "NaN"),
        (math.inf, "Infinity"),
        (-math.inf, "-Infinity"),
    ],
)
def test_to_string_matches_javascript(x: float, text: str) -> None:
    assert jsnum.to_string(x) == text


@pytest.mark.parametrize(
    ("value", "text"),
    [
        (" 12 ", "12"),
        ("", "0"),
        ("  ", "0"),
        ("0x1A", "26"),
        ("0X1a", "26"),
        ("0b101", "5"),
        ("0o17", "15"),
        ("1e3", "1000"),
        (".5", "0.5"),
        ("5.", "5"),
        ("+5", "5"),
        ("-5", "-5"),
        ("abc", "NaN"),
        ("1,000", "NaN"),
        ("Infinity", "Infinity"),
        ("-Infinity", "-Infinity"),
        ("+Infinity", "Infinity"),
        ("infinity", "NaN"),
        ("1_000", "NaN"),
        ("-0x10", "NaN"),
        ("0x", "NaN"),
        ("\u00a012\ufeff", "12"),
        ("\n\t7\r", "7"),
        ("1e", "NaN"),
        ("e5", "NaN"),
        ("0.0.1", "NaN"),
        ("00012", "12"),
        ("-.5e-3", "-0.0005"),
        ("12abc", "NaN"),
        ("0b102", "NaN"),
        ("1E+2", "100"),
        ("٣", "NaN"),
        (None, "0"),
        (jsnum.UNDEFINED, "NaN"),
        (True, "1"),
        (False, "0"),
        (Decimal("2.51233"), "2.51233"),
        (Decimal("0.1"), "0.1"),
        (7, "7"),
        ([], "0"),
        (["7"], "7"),
        ([1, 2], "NaN"),
        ({}, "NaN"),
    ],
)
def test_number_follows_javascript(value: Any, text: str) -> None:
    assert jsnum.to_string(jsnum.number(value)) == text


@given(finite)
def test_number_of_the_printed_text_is_the_same_double(x: float) -> None:
    assert jsnum.number(jsnum.to_string(x)) == x
    assert jsnum.number(Decimal(jsnum.to_string(x))) == x


@pytest.mark.parametrize(
    ("x", "text"),
    [
        (0.5, "1"),
        (-0.5, "-0"),
        (2.5, "3"),
        (-2.5, "-2"),
        (1.4999999999999998, "1"),
        (0.49999999999999994, "0"),
        (-0.49999999999999994, "-0"),
        (-1.5, "-1"),
        (4503599627370495.5, "4503599627370496"),
        (-4503599627370495.5, "-4503599627370495"),
        (1e300, "1e+300"),
        (-0.2, "-0"),
    ],
)
def test_math_round_halves_go_up(x: float, text: str) -> None:
    result = jsnum.math_round(x)
    shown = "-0" if result == 0 and math.copysign(1.0, result) < 0 else jsnum.to_string(result)

    assert shown == text


@given(finite)
def test_math_round_is_the_nearest_integer_with_halves_up(x: float) -> None:
    result = jsnum.math_round(x)

    assert result == math.floor(x) or result == math.floor(x) + 1
    assert abs(Decimal(result) - Decimal(x)) <= Decimal("0.5")
    if Decimal(x) - Decimal(math.floor(x)) == Decimal("0.5"):
        assert result == math.floor(x) + 1


@pytest.mark.parametrize(
    ("value", "truthy"),
    [
        (jsnum.UNDEFINED, False),
        (None, False),
        (0, False),
        (Decimal("0.0"), False),
        ("", False),
        (False, False),
        ("0", True),
        (" ", True),
        (Decimal("-1"), True),
        ([], True),
        ({}, True),
        (math.nan, False),
    ],
)
def test_truthiness(value: Any, truthy: bool) -> None:
    assert jsnum.truthy(value) is truthy


def test_or_and_nullish() -> None:
    assert jsnum.or_("", 0, None) is None
    assert jsnum.or_(0, "x") == "x"
    assert jsnum.nullish(0, 5) == 0
    assert jsnum.nullish(None, jsnum.UNDEFINED, "") == ""
    assert jsnum.nullish(jsnum.UNDEFINED, None) is None


def test_get_tells_a_missing_key_from_null() -> None:
    assert jsnum.get({"a": None}, "a") is None
    assert jsnum.get({}, "a") is jsnum.UNDEFINED


def test_division_by_zero_follows_javascript() -> None:
    assert jsnum.div(1.0, 0.0) == math.inf
    assert jsnum.div(-1.0, 0.0) == -math.inf
    assert jsnum.div(1.0, -0.0) == -math.inf
    assert math.isnan(jsnum.div(0.0, 0.0))


def test_result_refuses_what_numeric_cannot_hold() -> None:
    assert jsnum.result(0.1 + 0.2) == Decimal("0.30000000000000004")
    for x in (math.nan, math.inf, -math.inf):
        with pytest.raises(jsnum.NotFinite):
            jsnum.result(x)


def test_json_number_is_null_when_not_finite() -> None:
    assert jsnum.json_number(2.88) == Decimal("2.88")
    assert jsnum.json_number(math.nan) is None
    assert jsnum.json_number(None) is None


def test_an_integer_past_the_largest_double_is_infinity() -> None:
    assert jsnum.number(10**400) == math.inf
    assert jsnum.number(-(10**400)) == -math.inf
