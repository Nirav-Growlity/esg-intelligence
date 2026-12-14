"""Session lifetimes from ADR 0010.

Kept signed in: the session ends after SESSION_COOKIE_AGE (7 days) without activity; every
signed-in request saves the session and so moves the end (SESSION_SAVE_EVERY_REQUEST).
Not kept: a browser-session cookie, and an absolute end one day after sign-in that activity
cannot move.
"""

import time
from collections.abc import Callable
from datetime import timedelta

from django.conf import settings
from django.http import HttpRequest, HttpResponse

KEEP_SIGNED_IN = "keep_signed_in"
SIGNED_IN_UNTIL = "signed_in_until"
NOT_KEPT_LIMIT = timedelta(days=1)
# "Login as" lasts 30 days from its start (accounts.md).
LOGIN_AS_LIFETIME = timedelta(days=30)


def apply_keep_signed_in(request: HttpRequest, keep: bool) -> None:
    if keep:
        request.session.set_expiry(settings.SESSION_COOKIE_AGE)
        request.session.pop(SIGNED_IN_UNTIL, None)
    else:
        request.session.set_expiry(0)
        request.session[SIGNED_IN_UNTIL] = time.time() + NOT_KEPT_LIMIT.total_seconds()


class SessionLimitMiddleware:
    """Ends a not-kept session one day after sign-in, whatever the activity."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        until = request.session.get(SIGNED_IN_UNTIL)
        if until is not None and time.time() >= until:
            request.session.flush()
        return self.get_response(request)
