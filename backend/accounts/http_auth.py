"""Ninja `auth=` classes. They run before Ninja reads the body, so CSRF is refused before any
field validation, and they set the request's scope before the operation touches a table."""

from dataclasses import dataclass
from typing import Any

from django.core.exceptions import PermissionDenied
from django.http import HttpRequest
from ninja.security import APIKeyCookie
from ninja.utils import check_csrf

from accounts.principal import Principal, client_details, request_id, resolve, scope_for
from tenancy.scope import Scope, activate


def _require_csrf(request: HttpRequest) -> None:
    # Safe methods pass; unsafe ones need the X-CSRFToken header matching the cookie.
    if check_csrf(request) is not None:
        raise PermissionDenied("CSRF check failed.")


class SessionAuth(APIKeyCookie):
    """A signed-in person; every call re-runs the live checks (accounts.principal)."""

    param_name = "sessionid"

    def __call__(self, request: HttpRequest) -> Principal:
        _require_csrf(request)
        principal = resolve(request)
        activate(scope_for(principal, request))
        return principal

    def authenticate(self, request: HttpRequest, key: str | None) -> Any:  # pragma: no cover
        raise NotImplementedError  # __call__ does the work


@dataclass(frozen=True)
class Visitor:
    """Truthy stand-in for Ninja when nobody is signed in (invitation, sign-in helpers)."""


VISITOR = Visitor()


class PublicAuth(APIKeyCookie):
    """No sign-in needed, but still CSRF-checked and run in an empty scope."""

    param_name = "csrftoken"

    def __call__(self, request: HttpRequest) -> Visitor:
        _require_csrf(request)
        ip, agent = client_details(request)
        activate(Scope(kind="none", request_id=request_id(), ip_address=ip, user_agent=agent))
        return VISITOR

    def authenticate(self, request: HttpRequest, key: str | None) -> Any:  # pragma: no cover
        raise NotImplementedError
