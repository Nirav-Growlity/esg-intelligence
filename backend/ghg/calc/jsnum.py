"""JavaScript number semantics for the per-row emission calculation (ADR 0016).

Today's calculator works in IEEE 754 doubles and stores `emissions.toString()`. Python's
`float` is the same binary64 arithmetic with the same rounding, so this module does the
calculation step in `float`, in today's operand order, and hands back `Decimal` built from the
text JavaScript would have printed. No `float` leaves this module.

Values arrive raw, as a JSON payload holds them: `None` (JSON null), `UNDEFINED` (a missing
key), `bool`, `int`, `Decimal` (JSON numbers parsed with `parse_float=Decimal`), `str`.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from decimal import Decimal
from typing import Any, Final


class _Undefined:
    """A missing key: JavaScript's `undefined`, which `Number()` turns into NaN, not 0."""

    _instance: _Undefined | None = None

    def __new__(cls) -> _Undefined:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __repr__(self) -> str:
        return "UNDEFINED"

    def __bool__(self) -> bool:
        return False


UNDEFINED: Final = _Undefined()

NAN: Final = math.nan


def get(payload: Mapping[str, Any], key: str) -> Any:
    """`payload.key`: the raw value, or UNDEFINED when the key is absent."""
    return payload.get(key, UNDEFINED)


# StrWhiteSpaceChar: WhiteSpace and LineTerminator (ECMA-262 7.2, 12.2, 12.3).
_JS_SPACE = (
    "\t\n\v\f\r \u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a"
    "\u2028\u2029\u202f\u205f\u3000\ufeff"
)
_DECIMAL_LITERAL = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?", re.ASCII)
_NON_DECIMAL = re.compile(r"0([xXoObB])([0-9a-fA-F]+)", re.ASCII)
_RADIX = {"x": 16, "o": 8, "b": 2}


def _string_to_number(text: str) -> float:
    s = text.strip(_JS_SPACE)
    if s == "":
        return 0.0
    if s in ("Infinity", "+Infinity"):
        return math.inf
    if s == "-Infinity":
        return -math.inf
    if _DECIMAL_LITERAL.fullmatch(s):
        # Python parses the same literal with the same correct rounding.
        return float(s)
    m = _NON_DECIMAL.fullmatch(s)
    if m:
        radix = _RADIX[m.group(1).lower()]
        try:
            return float(int(m.group(2), radix))
        except ValueError:
            return NAN
    return NAN


def number(value: Any) -> float:
    """`Number(value)` for a scalar from a JSON payload."""
    if value is UNDEFINED:
        return NAN
    if value is None:
        return 0.0
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, (int, Decimal)):
        # The JSON text parsed by JavaScript and float() of its exact value round alike.
        try:
            return float(value)
        except OverflowError:
            # An integer past the largest double: JavaScript parses it as Infinity.
            return math.inf if value > 0 else -math.inf
    if isinstance(value, float):
        return value
    if isinstance(value, str):
        return _string_to_number(value)
    if isinstance(value, list):
        # Number([]) is 0 and Number([x]) is Number(String(x)); nothing else is a number.
        if not value:
            return 0.0
        if len(value) == 1 and not isinstance(value[0], (list, dict)):
            return _string_to_number(js_string(value[0]))
    return NAN


def number_or(value: Any, default: float) -> float:
    """`Number(value) || default`: NaN and 0 both give the default."""
    x = number(value)
    return x if x != 0 and not math.isnan(x) else default


def js_string(value: Any) -> str:
    """`String(value)` for a scalar (used where JavaScript coerces to text)."""
    if value is UNDEFINED:
        return "undefined"
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float, Decimal)):
        return to_string(number(value))
    if isinstance(value, list):
        return ",".join("" if v is None or v is UNDEFINED else js_string(v) for v in value)
    if isinstance(value, dict):
        return "[object Object]"
    return str(value)


def truthy(value: Any) -> bool:
    """JavaScript truthiness of a raw payload value (`"0"` is truthy, `0` and `""` are not)."""
    if value is UNDEFINED or value is None:
        return False
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, Decimal)):
        return value != 0 and not (isinstance(value, Decimal) and value.is_nan())
    if isinstance(value, float):
        return value != 0 and not math.isnan(value)
    if isinstance(value, str):
        return value != ""
    return True


def or_(*values: Any) -> Any:
    """`a || b || ...`: the first truthy value, else the last one."""
    for v in values[:-1]:
        if truthy(v):
            return v
    return values[-1]


def nullish(*values: Any) -> Any:
    """`a ?? b ?? ...`: the first value that is neither null nor undefined, else the last one."""
    for v in values[:-1]:
        if v is not None and v is not UNDEFINED:
            return v
    return values[-1]


def math_round(x: float) -> float:
    """`Math.round`: the nearest integer, halves towards +∞, NaN and infinities unchanged."""
    if math.isnan(x) or math.isinf(x):
        return x
    floor = math.floor(x)
    # x - floor(x) is exact for every double, so the halfway test is exact too.
    result = float(floor + 1) if x - floor >= 0.5 else float(floor)
    if result == 0 and (x < 0 or math.copysign(1.0, x) < 0):
        return -0.0
    return result


def to_string(x: float) -> str:
    """`Number.prototype.toString()` (ECMA-262 Number::toString, radix 10).

    Python's repr picks the same shortest round-trip digits as JavaScript; only the switch to
    exponent notation differs, so the digits and exponent are re-laid out here."""
    if math.isnan(x):
        return "NaN"
    if x == 0:
        return "0"
    if math.isinf(x):
        return "Infinity" if x > 0 else "-Infinity"
    if x < 0:
        return "-" + to_string(-x)
    _, digit_tuple, exponent = Decimal(repr(x)).normalize().as_tuple()
    if not isinstance(exponent, int):  # only NaN and infinities have a letter exponent
        raise ValueError(x)
    digits = "".join(map(str, digit_tuple))
    k = len(digits)
    n = exponent + k  # value = 0.digits x 10^n
    if k <= n <= 21:
        return digits + "0" * (n - k)
    if 0 < n <= 21:
        return digits[:n] + "." + digits[n:]
    if -6 < n <= 0:
        return "0." + "0" * (-n) + digits
    e = n - 1
    exp = f"e{'+' if e >= 0 else '-'}{abs(e)}"
    if k == 1:
        return digits + exp
    return digits[0] + "." + digits[1:] + exp


class NotFinite(ArithmeticError):
    """A result JavaScript would store as `NaN` or `Infinity` (ADR 0016: refused instead)."""


def result(x: float) -> Decimal:
    """The value today's code stores, as `Decimal`: `Decimal(String(x))`."""
    if math.isnan(x) or math.isinf(x):
        raise NotFinite(to_string(x))
    return Decimal(to_string(x))


def is_nan(x: float) -> bool:
    return math.isnan(x)


def is_finite(x: float) -> bool:
    return math.isfinite(x)


def mul(a: float, b: float) -> float:
    """`a * b`."""
    return a * b


def add(a: float, b: float) -> float:
    """`a + b` on two numbers (never string concatenation: callers pass `Number()` results)."""
    return a + b


def div(a: float, b: float) -> float:
    """`a / b`, with JavaScript's answer for a zero divisor instead of ZeroDivisionError."""
    if b == 0:
        if a == 0 or math.isnan(a):
            return NAN
        negative = (a < 0) != (math.copysign(1.0, b) < 0)
        return -math.inf if negative else math.inf
    return a / b


def json_number(x: float | None) -> Decimal | None:
    """A number as `JSON.stringify` writes it: its `toString`, or null when it is not finite."""
    if x is None or math.isnan(x) or math.isinf(x):
        return None
    return Decimal(to_string(x))


def trim(text: str) -> str:
    """`String.prototype.trim`."""
    return text.strip(_JS_SPACE)
