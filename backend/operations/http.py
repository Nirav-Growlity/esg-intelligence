from collections.abc import Iterable
from typing import Annotated, Any

import structlog
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse
from ninja import Body, NinjaAPI, Query, Router
from ninja.errors import HttpError, ValidationError
from ninja.utils import check_csrf
from pydantic import create_model

from core.api import router as core_router
from core.problems import Problem, problem_response
from core.schema import Schema
from operations.core import ANONYMOUS, Context, OperationError, run_operation
from operations.registry import OperationClass

log = structlog.get_logger(__name__)


def build_api(operations: Iterable[OperationClass], *, namespace: str = "api-v1") -> NinjaAPI:
    api = NinjaAPI(
        title="Growlity ESG Intelligence API",
        version="1",
        urls_namespace=namespace,
        openapi_url="/openapi.json" if settings.DEV_ENDPOINTS else None,
    )
    _install_problem_handlers(api)
    api.add_router("/", core_router)
    routers: dict[str, Router] = {}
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
        if check_csrf(request) is not None:
            return problem_response(403, detail="CSRF check failed.")
        # M1 resolves the signed-in user or agent here.
        request_id = structlog.contextvars.get_contextvars().get("request_id")
        ctx = Context(actor=ANONYMOUS, dry_run=dry_run, request_id=request_id)
        result = run_operation(op_class(), ctx, payload)
        return result_model(dry_run=dry_run, result=result)

    router.post(
        f"/{action}",
        response={200: result_model, 403: Problem, 409: Problem, 422: Problem},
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
    parts = list(loc)
    if parts[:1] == ["body"]:
        return parts[2:]
    return parts[1:]
