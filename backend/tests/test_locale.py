"""The UI locale (translations.md, "Set locale" and "Resolve locale per request")."""

from typing import Any

import pytest
from django.test import Client, RequestFactory

from core.locale import SUPPORTED_LOCALES, normalize_locale, request_locale
from tests.conftest import post_json
from tests.factories import make_org, make_user

LOCALE = "/api/v1/accounts/locale"
YEAR = 60 * 60 * 24 * 365


@pytest.fixture
def browser() -> Client:
    client = Client(enforce_csrf_checks=True)
    client.get("/api/v1/csrf")
    return client


def test_the_fourteen_locales() -> None:
    assert list(SUPPORTED_LOCALES) == [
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
    ]


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        (("de",), "de"),
        ((" FR ",), "fr"),
        (("xx", "ja"), "ja"),
        ((None, "zh"), "zh"),
        ((3, ["de"], "hi"), "hi"),
        (("de-DE",), "en"),
        ((), "en"),
        (("", None), "en"),
    ],
)
def test_normalize_takes_the_first_supported_value(values: tuple[Any, ...], expected: str) -> None:
    assert normalize_locale(*values) == expected


def test_the_request_reads_next_locale_then_app_locale() -> None:
    factory = RequestFactory()

    both = factory.get("/", HTTP_COOKIE="NEXT_LOCALE=de; app_locale=fr")
    invalid_first = factory.get("/", HTTP_COOKIE="NEXT_LOCALE=xx; app_locale=fr")
    only_second = factory.get("/", HTTP_COOKIE="app_locale=PL")
    none = factory.get("/", HTTP_ACCEPT_LANGUAGE="de")

    assert request_locale(both) == "de"
    assert request_locale(invalid_first) == "fr"
    assert request_locale(only_second) == "pl"
    assert request_locale(none) == "en"


def _cookie(response: Any, name: str) -> Any:
    return response.cookies[name]


@pytest.mark.django_db
def test_a_visitor_sets_both_cookies_for_a_year(browser: Client) -> None:
    response = post_json(browser, LOCALE, {"locale": "  DE "})

    assert response.status_code == 200
    assert response.json() == {"locale": "de"}
    for name in ("NEXT_LOCALE", "app_locale"):
        cookie = _cookie(response, name)
        assert cookie.value == "de"
        assert cookie["path"] == "/"
        assert cookie["max-age"] == YEAR
        assert cookie["samesite"] == "Lax"
        assert not cookie["httponly"]


@pytest.mark.django_db
def test_a_signed_in_user_sets_it_too_and_nothing_is_saved(
    signed_in: Any,
) -> None:
    user = make_user(make_org())
    client = signed_in(user)

    response = post_json(client, LOCALE, {"locale": "ja"})

    assert response.status_code == 200
    assert _cookie(response, "NEXT_LOCALE").value == "ja"
    assert request_locale(RequestFactory().get("/", HTTP_COOKIE="NEXT_LOCALE=ja")) == "ja"


@pytest.mark.django_db
@pytest.mark.parametrize("body", [{"locale": "xx"}, {"locale": 4}, {"locale": None}, {}])
def test_an_unknown_locale_is_400(browser: Client, body: dict[str, Any]) -> None:
    response = post_json(browser, LOCALE, body)

    assert response.status_code == 400
    assert response["Content-Type"] == "application/problem+json"
    assert response.json()["detail"] == "Invalid locale provided."
    assert "NEXT_LOCALE" not in response.cookies


@pytest.mark.django_db
def test_without_the_csrf_header_it_is_refused(browser: Client) -> None:
    response = browser.post(LOCALE, {"locale": "de"}, content_type="application/json")

    assert response.status_code == 403
    assert "NEXT_LOCALE" not in response.cookies


@pytest.mark.django_db
@pytest.mark.parametrize("body", ["not json", "[1]"])
def test_a_body_that_is_not_an_object_is_400(browser: Client, body: str) -> None:
    token = browser.cookies["csrftoken"].value
    response = browser.post(LOCALE, body, content_type="application/json", HTTP_X_CSRFTOKEN=token)

    assert response.status_code == 400
    assert response["Content-Type"] == "application/problem+json"
