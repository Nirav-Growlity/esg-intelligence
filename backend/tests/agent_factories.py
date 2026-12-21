"""Outside agents in tests: an OAuth client, access tokens as allauth stores them, the switch."""

import secrets
from collections.abc import Iterable
from datetime import timedelta
from typing import Any

from allauth.idp.oidc.models import Client, Token
from django.conf import settings
from django.utils import timezone

from accounts.models import User
from agents.models import AgentAccess
from orgs.models import Organization
from tenancy.scope import Scope, scoped

CLIENT_ID = "https://agent.example/client.json"
MCP = f"{settings.APP_URL}/mcp"
API = f"{settings.APP_URL}/api/v1/"


def agent_client(client_id: str = CLIENT_ID) -> Client:
    client, _ = Client.objects.get_or_create(
        id=client_id, defaults={"name": "Test agent", "type": Client.Type.PUBLIC}
    )
    return client


def agent_token(
    user: User,
    *,
    scopes: Iterable[str] = ("ghg:read", "ghg:propose"),
    resources: Iterable[str] = (MCP, API),
    expires_in: timedelta = timedelta(hours=1),
    client_id: str = CLIENT_ID,
) -> str:
    value = secrets.token_urlsafe(32)
    token = Token(
        type=Token.Type.ACCESS_TOKEN,
        client=agent_client(client_id),
        user=user,
        expires_at=timezone.now() + expires_in,
    )
    token.set_value(value)
    token.set_scopes(list(scopes))
    token.set_resources(list(resources))
    with scoped(Scope(kind="auth")):
        token.set_user_auth_hash()
    token.save()
    return value


def allow_agents(org: Organization, enabled: bool = True) -> None:
    with scoped(Scope(kind="org", org_id=org.pk)):
        AgentAccess.objects.update_or_create(org=org, defaults={"enabled": enabled})


def bearer(value: str) -> dict[str, Any]:
    return {"HTTP_AUTHORIZATION": f"Bearer {value}"}
