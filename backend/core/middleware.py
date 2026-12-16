from collections.abc import Callable

from django.http import HttpRequest, HttpResponse

from core.problems import PROBLEM_CONTENT_TYPE, problem_response


class ApiProblemMiddleware:
    """Django and Ninja answer unknown paths and wrong methods with HTML or empty bodies.

    Under /api/ every error must be problem+json, so those two are rewritten here.
    """

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        response = self.get_response(request)
        if (
            request.path.startswith("/api/")
            # allauth answers its own errors in its own JSON shape, which its client expects.
            and not request.path.startswith("/api/auth/")
            and response.status_code in (404, 405)
            and response.get("Content-Type") != PROBLEM_CONTENT_TYPE
        ):
            rewritten = problem_response(response.status_code)
            if allow := response.get("Allow"):
                rewritten["Allow"] = allow
            return rewritten
        return response
