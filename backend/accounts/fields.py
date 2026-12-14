"""Field rules with the exact messages the forms show (accounts.md, permissions.md).

Raising PydanticCustomError keeps the message as written; Ninja returns it as a 422 field error.
"""

import re
from collections.abc import Callable
from typing import Annotated

from pydantic import AfterValidator
from pydantic_core import PydanticCustomError

from accounts.passwords import new_password_errors

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def invalid(message: str) -> PydanticCustomError:
    return PydanticCustomError("invalid", message)


def length(
    minimum: int, maximum: int, *, required: str, too_short: str, too_long: str
) -> Callable[[str], str]:
    def check(value: str) -> str:
        if value == "":
            raise invalid(required)
        if len(value) < minimum:
            raise invalid(too_short)
        if len(value) > maximum:
            raise invalid(too_long)
        return value

    return check


def _new_password(value: str) -> str:
    if problems := new_password_errors(value):
        raise invalid(problems[0])
    return value


def _email(value: str) -> str:
    value = value.strip().lower()
    if value == "":
        raise invalid("Email address is required.")
    if not EMAIL.match(value):
        raise invalid("Please enter a valid email address.")
    return value


NewPassword = Annotated[str, AfterValidator(_new_password)]
Email = Annotated[str, AfterValidator(_email)]
# The settings Name card (accounts.md, "Change own name"); no trimming, as today.
OwnName = Annotated[
    str,
    AfterValidator(
        length(
            3,
            50,
            required="Name is required",
            too_short="Name is too short!",
            too_long="Name is too long!",
        )
    ),
]
# The user forms (permissions.md, "Client users").
UserName = Annotated[
    str,
    AfterValidator(
        length(
            3,
            50,
            required="Name is required.",
            too_short="Name must be at least 3 characters.",
            too_long="Name cannot exceed the maximum allowed length.",
        )
    ),
]
Mobile = Annotated[
    str,
    AfterValidator(
        length(
            10,
            10,
            required="Mobile number is required.",
            too_short="Mobile number must contain at least 10 digits.",
            too_long="Mobile number cannot exceed the maximum allowed length.",
        )
    ),
]
Designation = Annotated[
    str,
    AfterValidator(
        length(
            3,
            25,
            required="Designation is required.",
            too_short="Designation must be at least 3 characters.",
            too_long="Designation cannot exceed the maximum allowed length.",
        )
    ),
]
