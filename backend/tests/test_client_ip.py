"""The client address stored in audit and sign-in logs comes from trusted proxy hops only."""

import pytest
from django.http import HttpRequest
from django.test import RequestFactory, override_settings

from accounts.adapter import client_ip

FORGED = {"HTTP_X_REAL_IP": "10.9.9.9", "HTTP_X_FORWARDED_FOR": "6.6.6.6"}


def request(remote: str = "203.0.113.7", **headers: str) -> HttpRequest:
    return RequestFactory().get("/", REMOTE_ADDR=remote, **headers)  # type: ignore[arg-type]


@override_settings(TRUSTED_PROXY_HOPS=0)
def test_without_a_proxy_headers_are_ignored() -> None:
    assert client_ip(request(**FORGED)) == "203.0.113.7"


@override_settings(TRUSTED_PROXY_HOPS=1)
def test_one_proxy_takes_the_address_it_appended() -> None:
    forwarded = request("127.0.0.1", HTTP_X_FORWARDED_FOR="6.6.6.6, 198.51.100.4")

    assert client_ip(forwarded) == "198.51.100.4"


@override_settings(TRUSTED_PROXY_HOPS=2)
def test_two_proxies_skip_the_inner_one() -> None:
    forwarded = request("127.0.0.1", HTTP_X_FORWARDED_FOR="6.6.6.6, 198.51.100.4, 10.0.0.2")

    assert client_ip(forwarded) == "198.51.100.4"


@override_settings(TRUSTED_PROXY_HOPS=1)
def test_x_real_ip_is_never_trusted() -> None:
    assert client_ip(request("127.0.0.1", HTTP_X_REAL_IP="10.9.9.9")) == "127.0.0.1"


@override_settings(TRUSTED_PROXY_HOPS=2)
def test_fewer_entries_than_hops_falls_back_to_the_peer() -> None:
    assert client_ip(request("127.0.0.1", HTTP_X_FORWARDED_FOR="6.6.6.6")) == "127.0.0.1"


@pytest.mark.parametrize("value", ["not-an-ip", "0.0.0.0", ""])  # noqa: S104 (a value, not a bind)
@override_settings(TRUSTED_PROXY_HOPS=1)
def test_unusable_addresses_are_dropped(value: str) -> None:
    assert client_ip(request("", HTTP_X_FORWARDED_FOR=value)) is None
