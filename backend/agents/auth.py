"""Outside agents calling with an OAuth access token on behalf of a person.

A bearer token is the only credential here: a request that carries one is never judged by its
session cookie, so a page in the person's browser can't borrow their session through these
routes. The token's person passes the same live checks as a session (accounts.principal), and
the request runs as an agent actor, which can only preview (operations.core.run_operation).
"""

from typing import Any

from allauth.idp.oidc.internal.oauthlib.server import get_server
from allauth.idp.oidc.internal.oauthlib.utils import extract_params, get_validator_context
from allauth.idp.oidc.internal.resources import is_resources_subset
from allauth.idp.oidc.models import Token
from django.conf import settings
from django.http import HttpRequest
from ninja.security.base import AuthBase

from accounts.http_auth import SessionAuth
from accounts.models import User
from accounts.principal import (
    Principal,
    client_details,
    live_check,
    request_id,
    scope_for,
    staff_context,
)
from agents.builtin import DOCUMENTS_CLIENT
from agents.models import AgentAccess
from operations.core import OperationError
from orgs.features import effective_state, org_states
from orgs.models import Organization
from tenancy.scope import Scope, activate, scoped

READ = "ghg:read"
PROPOSE = "ghg:propose"

INVALID_TOKEN = OperationError(401, "invalid_token", "The access token is missing or not valid.")
AGENTS_OFF = OperationError(
    403, "agents_off", "Outside agents are not enabled for this organization."
)
NOT_ALLOWED = OperationError(
    403, "agent_not_allowed", "Agents can act only for people of an organization."
)


def bearer(request: HttpRequest) -> str | None:
    header = request.headers.get("authorization", "")
    scheme, _, value = header.partition(" ")
    return value.strip() or None if scheme.lower() == "bearer" else None


def agents_enabled(org_id: Any, client_id: str | None = None) -> bool:
    """Whether this agent may act for the org. Outside agents wait for staff to turn them on;
    the document reader comes with the AI assistant until staff turn it off."""
    with scoped(Scope(kind="org", org_id=org_id)):
        access = AgentAccess.objects.filter(org_id=org_id).first() or AgentAccess()
        if client_id != DOCUMENTS_CLIENT:
            return access.enabled
        org = Organization.objects.filter(pk=org_id).first()
        return (
            access.documents_enabled
            and org is not None
            and effective_state(org_states(org), "ai_assistant") == "enabled"
        )


def may_authorize(user: User) -> OperationError | None:
    """Whether this person may hand an agent a token, checked again on every call."""
    if staff_context(user) is not None or user.org_id is None:
        return NOT_ALLOWED
    if not agents_enabled(user.org_id):
        return AGENTS_OFF
    return None


def token_principal(request: HttpRequest, resource: str, scope: str) -> Principal:
    """The person and client behind the request's access token, or a refusal.

    `resource` is the address the token must have been issued for (RFC 8707): a token for
    the MCP endpoint does not open the REST API, and the other way round.
    """
    ip, agent = client_details(request)
    activate(Scope(kind="auth", request_id=request_id(), ip_address=ip, user_agent=agent))
    valid, _ = get_server().verify_request(*extract_params(request), scopes=[])
    token: Token | None = get_validator_context().access_token if valid else None
    if token is None or token.user is None or token.client_id is None:
        raise INVALID_TOKEN
    # A token without resources would be good anywhere (is_resources_subset), so require one.
    granted = token.get_resources()
    if not granted or not is_resources_subset([resource], granted):
        raise INVALID_TOKEN
    scopes = frozenset(token.get_scopes())
    if scope not in scopes:
        raise OperationError(403, "insufficient_scope", "The token does not allow this.")
    user = token.user
    if not isinstance(user, User) or live_check(user) is not None:
        raise INVALID_TOKEN
    refused = may_authorize(user)
    if refused is not None:
        raise refused
    return Principal(user=user, staff=None, agent_client_id=token.client_id, agent_scopes=scopes)


class AgentTokenAuth(AuthBase):
    """`Authorization: Bearer` for the API routes agents may read. Returns None without a
    bearer header so the next auth class (the session) can judge the request."""

    openapi_type = "http"
    openapi_scheme = "bearer"

    def __init__(self, scope: str = READ) -> None:
        super().__init__()
        self.scope = scope

    def __call__(self, request: HttpRequest) -> Principal | None:
        if bearer(request) is None:
            return None
        resource = f"{settings.APP_URL}/api/v1/"
        principal = token_principal(request, resource, self.scope)
        activate(scope_for(principal, request))
        return principal


def agent_or_session() -> list[Any]:
    """Auth for a read route agents may call; order matters (see AgentTokenAuth)."""
    return [AgentTokenAuth(READ), SessionAuth()]
