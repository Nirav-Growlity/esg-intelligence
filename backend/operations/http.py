from collections.abc import Iterable, Mapping
from typing import Annotated, Any

import structlog
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse
from ninja import Body, NinjaAPI, Query, Router
from ninja.errors import AuthenticationError, HttpError, ValidationError
from pydantic import create_model
from pydantic.alias_generators import to_camel

from accounts.http_auth import PublicAuth, SessionAuth
from accounts.principal import Principal, SessionEnded
from core.api import router as core_router
from core.problems import Problem, problem_response
from core.schema import Schema
from operations.core import ANONYMOUS, Actor, Context, OperationError, run_operation
from operations.registry import OperationClass

log = structlog.get_logger(__name__)


def build_api(
    operations: Iterable[OperationClass],
    *,
    read_routers: Mapping[str, Router] | None = None,
    namespace: str = "api-v1",
) -> NinjaAPI:
    api = NinjaAPI(
        title="Growlity ESG Intelligence API",
        version="1",
        urls_namespace=namespace,
        openapi_url="/openapi.json" if settings.DEV_ENDPOINTS else None,
    )
    _install_problem_handlers(api)
    api.add_router("/", core_router)
    routers: dict[str, Router] = {}
    for module, router in (read_routers or {}).items():
        routers[module] = router
    for op in operations:
        module, action = op.name.split(".")
        if module not in routers:
            routers[module] = Router(tags=[module], by_alias=True)
        _mount(routers[module], action, op)
    for module, router in routers.items():
        api.add_router(f"/{module}", router)
    return api


def _mount(router: Router, action: str, op_class: OperationClass) -> None:
    input_model = op_class.input
    result_model = create_model(
        f"{op_class.__name__}Result",
        __base__=Schema,
        dry_run=(bool, ...),
        result=(op_class.output, ...),
    )

    def view(
        request: HttpRequest,
        payload: Annotated[input_model, Body()],  # type: ignore[valid-type]
        dry_run: Annotated[bool, Query(alias="dryRun")] = False,
    ) -> Any:
        principal = request.auth if isinstance(request.auth, Principal) else None  # type: ignore[attr-defined]
        request_id = structlog.contextvars.get_contextvars().get("request_id")
        ctx = Context(
            actor=Actor(kind="user", user_id=principal.user.pk) if principal else ANONYMOUS,
            dry_run=dry_run,
            principal=principal,
            request_id=str(request_id) if request_id else None,
            request=request,
        )
        result = run_operation(op_class(), ctx, payload)
        return result_model(dry_run=dry_run, result=result)

    router.post(
        f"/{action}",
        auth=PublicAuth() if op_class.auth == "public" else SessionAuth(),
        response={
            200: result_model,
            **{code: Problem for code in (400, 401, 403, 404, 409, 422)},
        },
        operation_id=op_class.name.replace(".", "_"),
        summary=op_class.name,
    )(view)


def _install_problem_handlers(api: NinjaAPI) -> None:
    @api.exception_handler(ValidationError)
    def validation(request: HttpRequest, exc: ValidationError) -> HttpResponse:
        errors = [
            {
                "field": ".".join(str(part) for part in _field_path(err["loc"])),
                "message": err["msg"],
            }
            for err in exc.errors
        ]
        return problem_response(422, detail="The request has invalid fields.", errors=errors)

    @api.exception_handler(SessionEnded)
    def session_ended(request: HttpRequest, exc: SessionEnded) -> HttpResponse:
        return problem_response(401, type_="session_ended", detail=str(exc), reason=exc.reason)

    @api.exception_handler(AuthenticationError)
    def unauthenticated(request: HttpRequest, exc: AuthenticationError) -> HttpResponse:
        return problem_response(401, type_="session_ended", detail="Not signed in.")

    @api.exception_handler(PermissionDenied)
    def permission(request: HttpRequest, exc: PermissionDenied) -> HttpResponse:
        return problem_response(403, detail=str(exc) or None)

    @api.exception_handler(OperationError)
    def operation(request: HttpRequest, exc: OperationError) -> HttpResponse:
        return problem_response(exc.status, type_=exc.type_, detail=exc.detail)

    @api.exception_handler(HttpError)
    def http(request: HttpRequest, exc: HttpError) -> HttpResponse:
        return problem_response(exc.status_code, detail=str(exc))

    @api.exception_handler(Exception)
    def unexpected(request: HttpRequest, exc: Exception) -> HttpResponse:
        log.exception("unhandled_api_error", path=request.path)
        return problem_response(500)


def _field_path(loc: tuple[Any, ...] | list[Any]) -> list[Any]:
    # Ninja prefixes body errors with ("body", "payload"); query errors with ("query",).
    # A missing field checked through its default is reported under its Python name; the wire
    # name is the camelCase one (core.schema).
    parts = list(loc)
    parts = parts[2:] if parts[:1] == ["body"] else parts[1:]
    return [to_camel(part) if isinstance(part, str) else part for part in parts]
