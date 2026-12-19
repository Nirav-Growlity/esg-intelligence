"""allauth's OAuth server, fitted to outside agents (ADR 0025).

Every IdP view runs in the auth scope, which is what reading the signed-in person needs under
RLS. The authorize step refuses people who may not hand an agent a token, and shows consent as
an SPA screen instead of allauth's template. The device flow is switched off: it would grant a
token without those checks.
"""

from collections.abc import Callable
from functools import cache
from typing import Any, Literal
from urllib.parse import urlencode, urlsplit

from allauth.core.internal.httpkit import add_query_params, del_query_params
from allauth.idp.oidc import urls as idp_urls
from allauth.idp.oidc.adapter import DefaultOIDCAdapter
from allauth.idp.oidc.models import Client, PrivateKey
from allauth.idp.oidc.views import AuthorizationView
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.signing import BadSignature, Signer
from django.http import HttpRequest, HttpResponse, HttpResponseNotFound, HttpResponseRedirect
from django.urls import URLPattern, URLResolver

from accounts.models import User
from accounts.principal import IMPERSONATOR_ID, client_details, live_check, request_id
from agents.auth import may_authorize
from tenancy.scope import Scope, activate

# The addresses a token may be issued for (RFC 8707).
RESOURCE_PATHS = ("/mcp", "/api/v1/")


@cache
def _development_key() -> PrivateKey:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    return PrivateKey(pem=pem)


class IdpAdapter(DefaultOIDCAdapter):
    def list_private_keys(
        self,
        *,
        did_activate: Literal[True] | None = None,
        is_active: Literal[True] | None = None,
    ) -> list[PrivateKey]:
        keys: list[PrivateKey] = super().list_private_keys(
            did_activate=did_activate, is_active=is_active
        )
        # Production sets AGENT_SIGNING_KEY (the deploy check refuses without it), so every
        # process signs with the same key. Locally a key made on first use is enough.
        if not keys and settings.DEBUG:
            return [_development_key()]
        return keys

    def get_issuer(self) -> str:
        # The public address, as the MCP resource metadata names it, not the host the request
        # happened to reach (a proxy, the Vite dev server).
        return str(settings.APP_URL).rstrip("/")

    def validate_resource_uris(self, *, uris: list[str], **kwargs: Any) -> None:
        app = urlsplit(settings.APP_URL)
        for uri in uris:
            parts = urlsplit(uri)
            same_host = (parts.scheme, parts.netloc) == (app.scheme, app.netloc)
            if not same_host or parts.path not in RESOURCE_PATHS:
                raise ValidationError("Unknown resource.")


def _consent_url(**params: str) -> str:
    return f"{settings.APP_URL}/agent-consent?{urlencode(params)}"


class AgentAuthorizationView(AuthorizationView):
    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        return self._refusal(request) or super().get(request, *args, **kwargs)

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        return self._refusal(request) or super().post(request, *args, **kwargs)

    def _refusal(self, request: HttpRequest) -> HttpResponse | None:
        user = request.user
        if not isinstance(user, User):
            return None  # allauth sends the browser to sign in first
        # Staff logged in as a client must not mint that client's token.
        if request.session.get(IMPERSONATOR_ID) is not None:
            return HttpResponseRedirect(_consent_url(error="not_allowed"))
        if live_check(user) is not None:
            return HttpResponseRedirect(_consent_url(error="not_allowed"))
        refused = may_authorize(user)
        if refused is not None:
            return HttpResponseRedirect(_consent_url(error=refused.type_))
        return None

    def _handle_login_prompt(self, request: HttpRequest, prompts: list[str]) -> HttpResponse:
        # allauth sends `prompt=login` to its own sign-in page, which headless mode doesn't
        # mount; ours takes the authorize step back as `next` (only that path).
        prompts.remove("login")
        back = request.get_full_path()
        back = (
            add_query_params(back, {"prompt": " ".join(prompts)})
            if prompts
            else del_query_params(back, "prompt")
        )
        return HttpResponseRedirect(f"{settings.LOGIN_URL}?{urlencode({'next': back})}")

    def render_to_response(self, context: dict[str, Any], **kwargs: Any) -> HttpResponse:
        # Consent is an SPA screen; it posts the signed request back here. It shows only what
        # `consent_details` reads from the signed request, never names put in its address.
        return HttpResponseRedirect(_consent_url(request=context["form"].initial["request"]))


def consent_details(signed: str) -> tuple[Client, list[str]] | None:
    """The client and scopes of a signed authorize request; None when the signature fails."""
    try:
        scopes, info = Signer().unsign_object(signed)
        client = Client.objects.get(id=info["client_id"])
    except BadSignature, Client.DoesNotExist, KeyError, TypeError, ValueError:
        return None
    return client, [str(scope) for scope in scopes]


def _not_offered(request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
    return HttpResponseNotFound()


REPLACED: dict[str, Callable[..., HttpResponse]] = {
    "authorization": AgentAuthorizationView.as_view(),
    "device_code": _not_offered,
    "device_authorization": _not_offered,
}


def in_auth_scope(view: Callable[..., HttpResponse]) -> Callable[..., HttpResponse]:
    def wrapped(request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        ip, agent = client_details(request)
        activate(Scope(kind="auth", request_id=request_id(), ip_address=ip, user_agent=agent))
        return view(request, *args, **kwargs)

    for attr in ("csrf_exempt", "login_required"):
        if hasattr(view, attr):
            setattr(wrapped, attr, getattr(view, attr))
    return wrapped


def _wrap(patterns: list[URLPattern | URLResolver]) -> list[URLPattern | URLResolver]:
    out: list[URLPattern | URLResolver] = []
    for pattern in patterns:
        if isinstance(pattern, URLResolver):
            out.append(
                URLResolver(
                    pattern.pattern,
                    _wrap(list(pattern.url_patterns)),
                    pattern.default_kwargs,
                    pattern.app_name,
                    pattern.namespace,
                )
            )
            continue
        view = REPLACED.get(pattern.name or "", pattern.callback)
        out.append(
            URLPattern(pattern.pattern, in_auth_scope(view), pattern.default_args, pattern.name)
        )
    return out


# Mounted as namespace "idp:oidc", the names allauth reverses.
urlpatterns = _wrap(list(idp_urls.urlpatterns))
