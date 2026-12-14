from typing import Literal

from django.db import connection
from django.db.utils import DatabaseError
from django.http import HttpRequest, HttpResponse
from django.middleware.csrf import get_token
from ninja import Router, Status

from core.schema import Schema

router = Router(tags=["core"], by_alias=True)


class Health(Schema):
    status: Literal["ok", "error"]
    database: Literal["ok", "unreachable"]


@router.get("/health", response={200: Health, 503: Health}, operation_id="core_health")
def health(request: HttpRequest) -> Status[Health]:
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        return Status(503, Health(status="error", database="unreachable"))
    return Status(200, Health(status="ok", database="ok"))


@router.get("/csrf", response={204: None}, operation_id="core_csrf")
def csrf(request: HttpRequest) -> HttpResponse:
    """Sets the csrftoken cookie the SPA echoes back in X-CSRFToken on writes."""
    # get_token marks the cookie for CsrfViewMiddleware to set on this response.
    get_token(request)
    return HttpResponse(status=204)
