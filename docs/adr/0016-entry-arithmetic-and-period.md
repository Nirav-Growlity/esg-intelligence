# 0016 Entry arithmetic and period storage

- Status: accepted
- Date: 2026-12-15
- Decided by: the owner, during M4
- Overrides: `AGENTS.md` "Decimal everywhere in calculations, never float" for one step only (the per-row calculation in `ghg/calc/jsnum.py`), and `entries.md` "entry_month, entry_year: `String(month)`, `String(year)` exactly as sent".

## Context

Today's calculator works in JavaScript doubles and stores `emissions.toString()` (`entries.md`, "Common formula and pipeline"). The golden export shows what that means for stored values: of the 26,389 Q1 to Q19 rows that match in the old app, 9,313 store binary rounding noise (`"0.18710000000000002"` where the exact product is `0.1871`), and 5 use exponent notation. Measured on those rows:

| Arithmetic | Stored text identical | Within the golden 1e-9 tCO2e rule |
|---|---|---|
| Exact `Decimal` | 17,076 | 26,384 (5 fail: large values where a double's step exceeds 1e-9) |
| One rounding of the exact product to a double | 17,393 | not measured |
| Double operations in today's order, printed as JavaScript prints numbers | 26,389 | 26,389 |

So exact `Decimal` cannot meet "zero new differences": the stored values are the double results, and reproducing them takes the same double operations in the same order. Python's `float` is IEEE 754 binary64 with round-half-even, the arithmetic V8 uses, and `repr` gives the same shortest round-trip digits as JavaScript's `Number.prototype.toString`; only the switch to exponent notation differs (JavaScript: from 1e21 and below 1e-6).

Today the month is also stored as sent, so an API caller can store `march`, and every read, which compares numeric strings, then misses that row. The screens always send numbers.

## Options

| Choice | Option | Trade-off |
|---|---|---|
| Arithmetic | `float` inside one module, `Decimal` in and out | Reproduces every stored value; a narrow, tested exception to "never float" |
| | `Decimal`, rounded to the nearest double after every operation | Same results, more code imitating what `float` does |
| | Exact `Decimal` | Fails 5 golden rows and changes the stored text of 9,313 |
| Month | A number 1 to 12, accepting the same inputs as today | A typed column; a name sent by an API caller is stored as the month it names |
| | Text as sent | Keeps rows that every read misses |

## Decision

- **The per-row calculation runs in binary64 inside `ghg/calc/jsnum.py`, and nowhere else.** The module ports `Number()` conversion, the `||` and `??` fallbacks, the operations in today's operand order, `Math.round`, and `Number.prototype.toString`. Its inputs and outputs are `Decimal` or text: a quantity or factor enters as `Decimal` (or the raw submitted value), and a result leaves as `Decimal(js_to_string(x))`. No `float` escapes the module, and no other module imports `float` arithmetic for calculation.
- **The stored emission is the text JavaScript would have stored**, held as `numeric` with exactly those digits. A result that is not finite (`NaN`, which today's Q12, Q15 and Q17 can produce from a non-numeric input) is refused with the calculation's error instead of being stored, because `numeric` cannot hold it and today's `"NaN"` row breaks every total (crash fix, AGENTS.md exception 2).
- **Everything after the row is `Decimal`**: totals, reports and display rounding.
- **The entry month is stored as a number 1 to 12** and the year as a number. The accepted inputs stay today's: a number, a numeric string or a full English month name (`isValidDate`). The month is normalized before it is stored.

## Consequences

- The golden test compares the stored text exactly, not with a tolerance: 26,389 of 26,389.
- `jsnum.py` has its own property tests (Hypothesis) for conversion and printing.
- Energy (`info.energy`) uses the same module: Q1 rounds with `Math.round(x * 1000) / 1000`, Q4, Q5 and Q19 multiply by 0.0036 unrounded.
