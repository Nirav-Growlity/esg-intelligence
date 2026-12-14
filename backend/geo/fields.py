"""Country and state checks shared by the site and organization forms (ADR 0012).

Declare `country` before `state` in a schema: the state check reads the validated country.
"""

from typing import Annotated

from pydantic import AfterValidator, ValidationInfo
from pydantic_core import PydanticCustomError

from geo.catalog import is_country, is_state_of


def _invalid(message: str) -> PydanticCustomError:
    return PydanticCustomError("invalid", message)


def _country(value: str | None) -> str:
    if not value:
        raise _invalid("Country is required")
    if not is_country(value):
        raise _invalid("Select a valid country")
    return value


def _state(value: str | None, info: ValidationInfo) -> str:
    if not value:
        return ""
    country = info.data.get("country")
    # An invalid country already has its own error; the state can't be judged without it.
    if country and not is_state_of(country, value):
        raise _invalid("Select a valid state")
    return value


CountryCode = Annotated[str, AfterValidator(_country)]
StateCode = Annotated[str, AfterValidator(_state)]
