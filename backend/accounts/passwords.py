"""Password rules (accounts.md): 8 to 128 on the server for every path; the reset, invite and
settings forms add 8 to 50 with a capital, a digit and a character outside letters and digits."""

import re

from django.core.exceptions import ValidationError


class MaximumLengthValidator:
    def __init__(self, max_length: int = 128) -> None:
        self.max_length = max_length

    def validate(self, password: str, user: object = None) -> None:
        if len(password) > self.max_length:
            raise ValidationError(
                "Password cannot exceed the maximum allowed length.", code="password_too_long"
            )

    def get_help_text(self) -> str:
        return f"At most {self.max_length} characters."


def new_password_errors(password: str) -> list[str]:
    """The reset and settings form rule. No lowercase test, as today."""
    errors = []
    if len(password) < 8:
        errors.append("Password must be at least 8 characters")
    if len(password) > 50:
        errors.append("New password cannot exceed the maximum allowed length.")
    if not re.search(r"[A-Z]", password):
        errors.append("Password must contain at least one uppercase letter")
    if not re.search(r"[0-9]", password):
        errors.append("Password must contain at least one number")
    if not re.search(r"[^a-zA-Z0-9]", password):
        errors.append("Password must contain at least one special character")
    return errors
