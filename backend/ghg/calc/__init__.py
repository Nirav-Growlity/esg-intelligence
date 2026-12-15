"""The per-row emission calculation for DEFRA Q1 to Q19, as today's `calculateEmission` does it
(ADR 0016: JavaScript double arithmetic in `jsnum`, results as the text JavaScript stored)."""

from collections.abc import Mapping
from typing import Any

import structlog

from ghg.calc import handlers
from ghg.calc.handlers import NOT_FINITE, Calculation, CalculationError, Pick

__all__ = ["NOT_FINITE", "Calculation", "CalculationError", "Pick", "calculate", "pick"]

log = structlog.get_logger(__name__)

# Today any exception inside the calculation reaches the route's catch and becomes the save's
# error message; here an unexpected one is logged and answered with a calculation error, never a
# 500 (AGENTS.md exception 2).
_UNEXPECTED = (LookupError, TypeError, ValueError, ArithmeticError)


def calculate(
    code: str,
    year: int,
    payload: Mapping[str, Any],
    config: Mapping[str, Any],
    *,
    cv_override: Mapping[str, Any] | None = None,
) -> Calculation:
    try:
        return handlers.calculate(code, year, payload, config, cv_override=cv_override)
    except CalculationError:
        raise
    except _UNEXPECTED as err:
        log.exception("ghg_calculation_failed", code=code, year=year)
        raise CalculationError(NOT_FINITE) from err


def pick(code: str, year: int, payload: Mapping[str, Any], config: Mapping[str, Any]) -> Pick:
    try:
        return handlers.pick(code, year, payload, config)
    except CalculationError:
        raise
    except _UNEXPECTED as err:
        log.exception("ghg_factor_pick_failed", code=code, year=year)
        raise CalculationError(NOT_FINITE) from err
