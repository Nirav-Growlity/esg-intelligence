"""Responses a route finishes after the request's transaction has committed.

Every API request runs in one transaction (`ATOMIC_REQUESTS`) that also carries the org scope
RLS reads. Django renders a response that has `render()` only after the view has returned and
its atomic block has ended, as it does for `TemplateResponse` (`BaseHandler._get_response`). A
route reads its data and runs its checks in the view, inside the transaction, then returns
`AfterCommit(request, finish)`. The request's database connection is closed first (Django opens
another if a later step needs one), then `finish` makes the slow calls (Gotenberg, object
storage) and returns the route's result or raises as the view would have. Both go through the
API's own response and error handlers, so the answer is exactly the view's.

`finish` must not read the database: the org scope ended with the transaction, so RLS would show
it nothing.
"""

from collections.abc import Callable

from django.db import connection
from django.http import HttpRequest, HttpResponse

from core.schema import Schema


class AfterCommit(HttpResponse):
    def __init__(self, request: HttpRequest, finish: Callable[[], Schema]) -> None:
        super().__init__()
        self._request = request
        self._finish = finish

    def render(self) -> HttpResponse:
        # Imported here: the API imports every route.
        from config.api import api

        # Still inside a transaction only when a caller wrapped the request (a test).
        if not connection.in_atomic_block:
            connection.close()
        try:
            result = self._finish()
        except Exception as error:
            return api.on_exception(self._request, error)
        return api.create_response(self._request, result.model_dump(by_alias=True), status=200)
