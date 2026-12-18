"""The UI locale (translations.md, "Resolve locale per request"; locale-constants.ts,
locale-cookie.ts)."""

from typing import Final

from django.http import HttpRequest

SUPPORTED_LOCALES: Final = (
    "en",
    "de",
    "fr",
    "es",
    "it",
    "nl",
    "pt",
    "pl",
    "sv",
    "da",
    "fi",
    "ja",
    "zh",
    "hi",
)
DEFAULT_LOCALE: Final = "en"
# Both are written on every change; NEXT_LOCALE is read first.
COOKIES: Final = ("NEXT_LOCALE", "app_locale")


def normalize_locale(*values: object) -> str:
    """The first value that is a supported locale once trimmed and lowercased, else English."""
    for value in values:
        if not isinstance(value, str):
            continue
        locale = value.strip().lower()
        if locale in SUPPORTED_LOCALES:
            return locale
    return DEFAULT_LOCALE


def request_locale(request: HttpRequest) -> str:
    """The cookies only: Accept-Language and the user's profile are never read, as today."""
    return normalize_locale(*(request.COOKIES.get(name) for name in COOKIES))
