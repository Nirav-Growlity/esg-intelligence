"""Today's form config for one question, year and month (getFormConfig): the form file joined
with the published set's options and resolver trees, factors keyed under the requested year.
The entry operations, the forms API and validation all read this one shape."""

from typing import Any

from factors.lookup import Factors, Resolved, resolve
from factors.models import Method
from ghg.forms import load_form
from ghg.legacy_config import join


class ConfigNotFound(LookupError):
    """No form version or no published factor set for the question and year (today's null
    config, "Form config not found"). `what` is "form" or "factors"."""

    def __init__(self, what: str, code: str, year: int) -> None:
        super().__init__(f"No {what} for {code} in {year}.")
        self.what = what


def with_factors(form: dict[str, Any], factors: Factors, year: int) -> dict[str, Any]:
    """The shape ghg.validation and ghg.calc read: factors under the requested year, even when an
    earlier DEFRA year's set supplied them, with their exact Decimals."""
    return {
        **form,
        "emissionFactors": {ctx: {str(year): units} for ctx, units in factors.items()},
    }


def entry_config(
    code: str,
    year: int,
    month: int | None,
    bulk: bool,
    *,
    method: str = Method.DEFRA,
) -> tuple[dict[str, Any], Resolved]:
    """`month` and `bulk` only change the India CEA factor of Q4 and Q19. Raises ConfigNotFound,
    and `legacy_config.MissingFormData` when the published set lacks a list the form names."""
    structure = load_form(method, code, year)
    if structure is None:
        raise ConfigNotFound("form", code, year)
    resolved = resolve(method, code, year, month, bulk)
    if resolved is None:
        raise ConfigNotFound("factors", code, year)
    form = join(structure, resolved.choice_lists, resolved.resolver_data)
    return with_factors(form, resolved.factors, year), resolved
