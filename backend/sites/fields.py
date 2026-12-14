"""The site form's rules and messages, in the order the form checks them (sites.md, "Data").

Site code, site name and city check the minimum length before "required", so an empty string
gets the "at least" message and a missing field the "required" one. Address and landmark check
"required" first. Today's server returns these as one message; here each field gets its own.
"""

from collections.abc import Callable
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated

from pydantic import AfterValidator, Field

from accounts.fields import invalid


def _min_first(
    minimum: int, maximum: int, *, required: str, too_short: str, too_long: str
) -> Callable[[str | None], str]:
    def check(value: str | None) -> str:
        if value is None:
            raise invalid(required)
        if len(value) < minimum:
            raise invalid(too_short)
        if len(value) > maximum:
            raise invalid(too_long)
        return value

    return check


def _required_first(
    minimum: int, maximum: int, *, required: str, too_short: str, too_long: str
) -> Callable[[str | None], str]:
    def check(value: str | None) -> str:
        if not value:
            raise invalid(required)
        if len(value) < minimum:
            raise invalid(too_short)
        if len(value) > maximum:
            raise invalid(too_long)
        return value

    return check


def _required(message: str) -> Callable[[str | None], str]:
    def check(value: str | None) -> str:
        if not value:
            raise invalid(message)
        return value

    return check


SiteCode = Annotated[
    str | None,
    AfterValidator(
        _min_first(
            5,
            25,
            required="Site code is required",
            too_short="Site code must be at least 5 characters",
            too_long="Site code must not exceed 25 characters",
        )
    ),
]
SiteName = Annotated[
    str | None,
    AfterValidator(
        _min_first(
            3,
            50,
            required="Site name is required",
            too_short="Site name must be at least 3 characters",
            too_long="Site name must not exceed 50 characters",
        )
    ),
]
Address = Annotated[
    str | None,
    AfterValidator(
        _required_first(
            10,
            100,
            required="Address is required",
            too_short="Address must be at least 10 characters",
            too_long="Address must not exceed 100 characters",
        )
    ),
]
Landmark = Annotated[
    str | None,
    AfterValidator(
        _required_first(
            2,
            100,
            required="Landmark is required",
            too_short="Landmark must be at least 2 characters",
            too_long="Landmark must not exceed 100 characters",
        )
    ),
]
City = Annotated[
    str | None,
    AfterValidator(
        _min_first(
            3,
            50,
            required="City is required",
            too_short="City must be at least 3 characters",
            too_long="City must not exceed 50 characters",
        )
    ),
]
ZipCode = Annotated[str | None, AfterValidator(_required("Zip Code is required"))]
# No list check on the server, as today: the form offers seven facility types.
SiteType = Annotated[str | None, AfterValidator(_required("Type is required"))]


def _four_places(value: Decimal) -> Decimal:
    # The column keeps four places and rounds half away from zero, as MySQL's decimal(20,4)
    # does today; rounding here keeps the audit row's after equal to what is stored.
    return value.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


# decimal(20,4), as today; no other number rule.
FacilityArea = Annotated[
    Decimal, Field(gt=Decimal(-(10**16)), lt=Decimal(10**16)), AfterValidator(_four_places)
]
