import json
from collections.abc import Iterable, Mapping
from typing import Annotated, Any
from uuid import UUID

import structlog
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse
from ninja import Body, File, Form, NinjaAPI, Query, Router, Status, UploadedFile
from ninja.errors import AuthenticationError, HttpError, ValidationError
from pydantic import ValidationError as PydanticValidationError
from pydantic import create_model
from pydantic.alias_generators import to_camel

from accounts.http_auth import PublicAuth, SessionAuth
from accounts.principal import Principal, SessionEnded
from core.api import router as core_router
from core.problems import Problem, problem_response
from core.schema import Schema
from operations.core import ANONYMOUS, Actor, Context, Held, OperationError, run_operation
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


# Room for the multipart boundaries and headers around the file itself.
MULTIPART_OVERHEAD = 64 * 1024


class UploadAuth(SessionAuth):
    """SessionAuth plus a size check on the declared length, before Ninja reads the body."""

    def __init__(self, max_bytes: int) -> None:
        super().__init__()
        self.max_bytes = max_bytes

    def __call__(self, request: HttpRequest) -> Principal:
        # Before the CSRF check, which parses a multipart body to look for a form token.
        length = request.META.get("CONTENT_LENGTH") or ""
        if not length.isdigit():
            raise HttpError(411, "The upload has no length.")
        if int(length) > self.max_bytes + MULTIPART_OVERHEAD:
            raise HttpError(413, _too_large(self.max_bytes))
        return super().__call__(request)


def _too_large(max_bytes: int) -> str:
    return f"The file is larger than {max_bytes // (1024 * 1024)} MB."


def _context(request: HttpRequest, dry_run: bool) -> Context:
    principal = request.auth if isinstance(request.auth, Principal) else None  # type: ignore[attr-defined]
    request_id = structlog.contextvars.get_contextvars().get("request_id")
    return Context(
        actor=(
            Actor(kind="agent" if principal.is_agent else "user", user_id=principal.user.pk)
            if principal
            else ANONYMOUS
        ),
        dry_run=dry_run,
        principal=principal,
        request_id=str(request_id) if request_id else None,
        request=request,
    )


def _result_model(op_class: OperationClass) -> Any:
    return create_model(
        f"{op_class.__name__}Result",
        __base__=Schema,
        dry_run=(bool, ...),
        result=(op_class.output, ...),
    )


class HeldResult(Schema):
    """202: the change waits for Super Admin approval (approvals.md, "Admin change requests")."""

    dry_run: bool
    pending: bool = True
    # None for a dry run: the request it would store was rolled back.
    change_request_id: UUID | None
    detail: str


def _responses(op_class: OperationClass, result_model: Any, problems: Iterable[int]) -> Any:
    responses: dict[int, Any] = {200: result_model}
    if op_class.success_status != 200:
        responses[op_class.success_status] = result_model
    if op_class.may_hold:
        responses[202] = HeldResult
    return {**responses, **{code: Problem for code in problems}}


def _run(
    op_class: OperationClass, result_model: Any, request: HttpRequest, dry_run: bool, payload: Any
) -> Any:
    """Runs the operation and picks the success status. A held change was saved as a request
    (its transaction commits), so it answers 202, not an error."""
    try:
        result = run_operation(op_class(), _context(request, dry_run), payload)
    except Held as held:
        return Status(
            202,
            HeldResult(
                dry_run=dry_run, change_request_id=held.change_request_id, detail=held.detail
            ),
        )
    # A preview created nothing.
    status = 200 if dry_run else op_class.success_status
    return Status(status, result_model(dry_run=dry_run, result=result))


def _mount(router: Router, action: str, op_class: OperationClass) -> None:
    if getattr(op_class, "upload", False):
        _mount_upload(router, action, op_class)
        return
    if op_class.form_file is not None:
        _mount_form(router, action, op_class, op_class.form_file)
        return
    input_model = op_class.input
    result_model = _result_model(op_class)

    def view(
        request: HttpRequest,
        payload: Annotated[input_model, Body()],  # type: ignore[valid-type]
        dry_run: Annotated[bool, Query(alias="dryRun")] = False,
    ) -> Any:
        return _run(op_class, result_model, request, dry_run, payload)

    router.post(
        f"/{action}",
        auth=PublicAuth() if op_class.auth == "public" else SessionAuth(),
        response=_responses(op_class, result_model, (400, 401, 403, 404, 409, 422)),
        operation_id=op_class.name.replace(".", "_"),
        summary=op_class.name,
    )(view)


def _mount_upload(router: Router, action: str, op_class: OperationClass) -> None:
    """An operation whose input is one uploaded file, sent as multipart `file`. It has no
    JSON route, so whatever the operation derives from the bytes (a hash) can't be supplied
    by the caller. The input schema takes `file_name` and `content`."""
    max_bytes: int = op_class.max_upload_bytes  # type: ignore[attr-defined]
    result_model = _result_model(op_class)

    def view(
        request: HttpRequest,
        file: File[UploadedFile],
        dry_run: Annotated[bool, Query(alias="dryRun")] = False,
    ) -> Any:
        content = file.read(max_bytes + 1)
        if len(content) > max_bytes:
            raise HttpError(413, _too_large(max_bytes))
        fields: dict[str, Any] = {"file_name": (file.name or "upload")[:255], "content": content}
        # Operations that check the declared type against the name take it too.
        if "content_type" in op_class.input.model_fields:
            fields["content_type"] = file.content_type or ""
        payload = op_class.input(**fields)
        return _run(op_class, result_model, request, dry_run, payload)

    router.post(
        f"/{action}",
        auth=UploadAuth(max_bytes),
        response=_responses(op_class, result_model, (400, 401, 403, 404, 409, 411, 413, 422)),
        operation_id=op_class.name.replace(".", "_"),
        summary=op_class.name,
    )(view)


def _mount_form(router: Router, action: str, op_class: OperationClass, file_field: str) -> None:
    """Multipart: the input's fields as JSON text in `payload`, and an optional `file` that
    becomes the `file_field` input (`FileIn`). The JSON can't supply that field itself."""
    max_bytes: int = op_class.max_upload_bytes  # type: ignore[attr-defined]
    result_model = _result_model(op_class)

    def view(
        request: HttpRequest,
        payload: Form[str],
        file: File[UploadedFile | None] = None,
        dry_run: Annotated[bool, Query(alias="dryRun")] = False,
    ) -> Any:
        try:
            fields = json.loads(payload)
        except ValueError:
            raise HttpError(422, "Invalid request body.") from None
        if not isinstance(fields, dict):
            raise HttpError(422, "Invalid request body.")
        fields.pop(file_field, None)
        fields.pop(to_camel(file_field), None)
        if file is not None:
            content = file.read(max_bytes + 1)
            if len(content) > max_bytes:
                raise HttpError(413, _too_large(max_bytes))
            fields[file_field] = {
                "name": (file.name or "upload")[:255],
                "content_type": file.content_type or "",
                "content": content,
            }
        try:
            data = op_class.input.model_validate(fields)
        except PydanticValidationError as error:
            raise ValidationError(
                [{**err, "loc": ("body", "payload", *err["loc"])} for err in error.errors()]
            ) from None
        return _run(op_class, result_model, request, dry_run, data)

    router.post(
        f"/{action}",
        auth=UploadAuth(max_bytes),
        response=_responses(op_class, result_model, (400, 401, 403, 404, 409, 411, 413, 422)),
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
        return problem_response(exc.status, type_=exc.type_, detail=exc.detail, errors=exc.errors)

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
