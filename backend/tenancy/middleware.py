from collections.abc import Callable

from django.http import HttpRequest, HttpResponse

from tenancy.scope import reset


class ScopeResetMiddleware:
    """Starts and ends every request with no scope (tenancy.scope.reset)."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        reset()
        try:
            return self.get_response(request)
        finally:
            reset()
