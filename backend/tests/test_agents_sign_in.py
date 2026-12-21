"""An outside agent signs in for a person: authorization code with PKCE, a client identified by
its metadata document (CIMD), consent on the SPA, a token for the MCP endpoint."""

import base64
import hashlib
import secrets
from collections.abc import Callable
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from django.conf import settings
from django.test import Client
from pytest_django import Settings

from accounts.models import User
from orgs.models import Organization
from tests.agent_factories import CLIENT_ID, allow_agents, bearer
from tests.factories import make_org, make_user

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
REDIRECT = "https://agent.example/callback"
METADATA = {
    "client_id": CLIENT_ID,
    "client_name": "Test agent",
    "redirect_uris": [REDIRECT],
    "grant_types": ["authorization_code", "refresh_token"],
    "response_types": ["code"],
    "token_endpoint_auth_method": "none",
    "scope": "ghg:read ghg:propose",
}


@pytest.fixture(autouse=True)
def trusted_client(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    from allauth.idp.oidc.internal import cimd

    settings.IDP_OIDC_CIMD_ALLOWED_HOSTS = ["agent.example"]
    monkeypatch.setattr(cimd, "fetch_metadata", lambda client_id: dict(METADATA))


@pytest.fixture
def org() -> Organization:
    org = make_org()
    allow_agents(org)
    return org


@pytest.fixture
def admin(org: Organization) -> User:
    return make_user(org, role="org_admin")


def pkce() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode()).digest()
    return verifier, base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


def authorize(client: Client, challenge: str) -> Any:
    return client.get(
        "/identity/o/authorize",
        {
            "response_type": "code",
            "client_id": CLIENT_ID,
            "redirect_uri": REDIRECT,
            "scope": "ghg:read ghg:propose",
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "resource": f"{settings.APP_URL}/mcp",
            "state": "s1",
        },
    )


def query(location: str) -> dict[str, list[str]]:
    return parse_qs(urlsplit(location).query)


def test_the_full_sign_in_gives_a_token_for_mcp(admin: User, signed_in: SignIn) -> None:
    browser = signed_in(admin)
    verifier, challenge = pkce()

    handoff = authorize(browser, challenge)
    assert handoff.status_code == 302
    assert handoff["Location"].startswith(f"{settings.APP_URL}/agent-consent?")
    consent = query(handoff["Location"])
    # The screen names the agent from the signed request, never from the address.
    assert set(consent) == {"request"}
    details = browser.get("/api/v1/agents/consent", {"request": consent["request"][0]})
    assert details.json() == {
        "client": "Test agent",
        "clientId": CLIENT_ID,
        "scopes": ["ghg:read", "ghg:propose"],
    }

    granted = browser.post(
        "/identity/o/authorize",
        {
            "request": consent["request"][0],
            "scopes": details.json()["scopes"],
            "action": "grant",
            "csrfmiddlewaretoken": browser.cookies["csrftoken"].value,
        },
    )
    assert granted.status_code == 302, granted.content
    back = query(granted["Location"])
    assert back["state"] == ["s1"]

    token = Client().post(
        "/identity/o/api/token",
        {
            "grant_type": "authorization_code",
            "code": back["code"][0],
            "redirect_uri": REDIRECT,
            "client_id": CLIENT_ID,
            "code_verifier": verifier,
            "resource": f"{settings.APP_URL}/mcp",
        },
    )
    assert token.status_code == 200, token.content
    access = token.json()["access_token"]

    answer = Client().post(
        "/mcp",
        {"jsonrpc": "2.0", "id": 1, "method": "ping"},
        content_type="application/json",
        **bearer(access),
    )
    assert answer.status_code == 200, answer.content
    assert token.json()["expires_in"] == 3600


def test_signing_in_while_logged_in_as_is_refused(admin: User, signed_in: SignIn) -> None:
    staff = make_user(None, role="", platform_role="super_admin")
    browser = signed_in(admin, as_staff=staff)

    response = authorize(browser, pkce()[1])

    assert query(response["Location"])["error"] == ["not_allowed"]


def test_an_org_without_agents_cannot_sign_one_in(
    org: Organization, admin: User, signed_in: SignIn
) -> None:
    allow_agents(org, enabled=False)

    response = authorize(signed_in(admin), pkce()[1])

    assert query(response["Location"])["error"] == ["agents_off"]


def test_a_signed_out_browser_is_sent_to_sign_in(admin: User) -> None:
    response = authorize(Client(), pkce()[1])

    assert response.status_code == 302
    assert response["Location"].startswith(f"{settings.APP_URL}/login")


def test_the_device_flow_is_not_offered() -> None:
    assert Client().post("/identity/o/api/device/code", {"client_id": CLIENT_ID}).status_code == 404


def test_unknown_resources_are_refused(admin: User, signed_in: SignIn) -> None:
    browser = signed_in(admin)

    response = browser.get(
        "/identity/o/authorize",
        {
            "response_type": "code",
            "client_id": CLIENT_ID,
            "redirect_uri": REDIRECT,
            "scope": "ghg:read",
            "code_challenge": pkce()[1],
            "code_challenge_method": "S256",
            "resource": "https://elsewhere.example/api",
        },
    )

    assert "agent-consent" not in response.get("Location", "")


def test_consent_details_need_a_genuine_signed_request(admin: User, signed_in: SignIn) -> None:
    browser = signed_in(admin)
    _verifier, challenge = pkce()
    signed = query(authorize(browser, challenge)["Location"])["request"][0]

    forged = browser.get("/api/v1/agents/consent", {"request": signed[:-2] + "xx"})
    assert forged.status_code == 404
    assert Client().get("/api/v1/agents/consent", {"request": signed}).status_code == 401


def test_prompt_login_goes_to_our_sign_in_and_back(admin: User) -> None:
    _verifier, challenge = pkce()
    response = Client().get(
        "/identity/o/authorize",
        {
            "response_type": "code",
            "client_id": CLIENT_ID,
            "redirect_uri": REDIRECT,
            "scope": "ghg:read",
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "prompt": "login",
        },
    )

    assert response.status_code == 302
    location = urlsplit(response["Location"])
    assert f"{location.scheme}://{location.netloc}{location.path}" == f"{settings.APP_URL}/login"
    [back] = query(response["Location"])["next"]
    assert back.startswith("/identity/o/authorize?")
    assert "prompt" not in parse_qs(urlsplit(back).query)
