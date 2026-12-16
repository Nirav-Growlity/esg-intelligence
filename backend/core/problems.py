"""RFC 9457 problem details: the one error shape every API response uses (ADR 0005 D3)."""

from http import HTTPStatus
from typing import Any

from django.http import HttpResponse, JsonResponse

from core.schema import Schema

PROBLEM_CONTENT_TYPE = "application/problem+json"


def problem_response(
    status: int,
    *,
    detail: str | None = None,
    type_: str = "about:blank",
    title: str | None = None,
    errors: list[dict[str, Any]] | None = None,
    reason: str | None = None,
) -> HttpResponse:
    body: dict[str, Any] = {
        "type": type_,
        "title": title or HTTPStatus(status).phrase,
        "status": status,
    }
    if detail:
        body["detail"] = detail
    if errors is not None:
        body["errors"] = errors
    if reason is not None:
        body["reason"] = reason
    return JsonResponse(body, status=status, content_type=PROBLEM_CONTENT_TYPE)


class FieldError(Schema):
    field: str
    message: str


class Problem(Schema):
    type: str
    title: str
    status: int
    detail: str | None = None
    errors: list[FieldError] | None = None
    # Why a session ended (401 session_ended): no_session, user_deleted, org_deleted, expired.
    reason: str | None = None
