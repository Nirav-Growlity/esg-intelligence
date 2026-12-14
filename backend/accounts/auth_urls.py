"""allauth's headless browser endpoints, cut down to the product's sign-in flows (ADR 0010).

Every view runs in the auth scope, the only scope that may find a user by email before any
org is known. Endpoints the product does not offer (sign-up, email and phone management,
reauthentication, allauth's own password change) are not mounted.
"""

import json
from collections.abc import Callable
from contextlib import suppress
from functools import wraps
from typing import Any
from uuid import UUID

from allauth.headless import urls as headless_urls
from django.http import HttpRequest, HttpResponse
from django.urls import URLPattern, URLResolver

from accounts.models import User
from accounts.principal import (
    IMPERSONATOR_ID,
    SessionEnded,
    client_details,
    request_id,
    resolve,
)
from accounts.sessions import KEEP_SIGNED_IN
from audit.writer import record_auth_event
from tenancy.scope import Scope, activate

MOUNTED = {
    "config",
    "current_session",
    "login",
    "request_login_code",
    "confirm_login_code",
    "request_password_reset",
    "reset_password",
}
# The flows that end in a new session read the "Keep me signed in" box from the body.
REMEMBERS = {"login", "request_login_code", "confirm_login_code"}

View = Callable[..., HttpResponse]


def _body(request: HttpRequest) -> dict[str, Any]:
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _audit_reset_request(request: HttpRequest) -> None:
    email = str(_body(request).get("email", "")).strip()
    user = User.objects.filter(email__iexact=email).first() if email else None
    if user is not None:
        record_auth_event(
            user, action="password_reset_request", summary="Requested a password reset link"
        )
    else:
        record_auth_event(
            None,
            email=email,
            action="password_reset_request",
            summary=f"Password reset requested for unknown email {email}",
        )


def _in_auth_scope(name: str, view: View) -> View:
    @wraps(view)
    def wrapped(request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        ip, agent = client_details(request)
        impersonator = request.session.get(IMPERSONATOR_ID)
        scope = Scope(
            kind="auth",
            request_id=request_id(),
            impersonator_id=UUID(str(impersonator)) if impersonator else None,
            ip_address=ip,
            user_agent=agent,
        )
        activate(scope)
        if name in REMEMBERS and request.method == "POST":
            body = _body(request)
            if "remember" in body:
                request.session[KEEP_SIGNED_IN] = bool(body["remember"])
        if name == "current_session" and request.user.is_authenticated:
            # A session whose user or org is gone answers as signed out, as the API does.
            with suppress(SessionEnded):
                resolve(request)
            # Back to the auth scope, still naming the impersonator for a sign-out's audit row.
            activate(scope)
        response = view(request, *args, **kwargs)
        if name == "request_password_reset" and response.status_code == 200:
            _audit_reset_request(request)
        return response

    return wrapped


def _cut_down(patterns: list[URLPattern | URLResolver]) -> list[URLPattern | URLResolver]:
    kept: list[URLPattern | URLResolver] = []
    for pattern in patterns:
        if isinstance(pattern, URLResolver):
            pattern.urlconf_name = _cut_down(list(pattern.url_patterns))
            pattern.__dict__.pop("url_patterns", None)  # cached_property; re-read the cut list
            kept.append(pattern)
        elif pattern.name in MOUNTED:
            pattern.callback = _in_auth_scope(pattern.name, pattern.callback)
            kept.append(pattern)
    return kept


urlpatterns = _cut_down(list(headless_urls.urlpatterns))
app_name = headless_urls.app_name
