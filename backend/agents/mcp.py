"""The MCP endpoint: stateless Streamable HTTP with JSON responses (ADR 0025).

Each POST is one JSON-RPC message. The caller is an outside agent with an access token issued
for this endpoint (RFC 8707); a 401 points it at the protected resource metadata (RFC 9728).
Tools read through the same functions as the REST routes and write only through
`agents.propose`, so nothing here can save a change.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import structlog
from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from ninja.errors import HttpError
from pydantic import BaseModel, ValidationError

from accounts.principal import Principal, scope_for
from agents.auth import PROPOSE, READ, bearer, token_principal
from agents.models import PendingAction
from agents.operations import ProposeIn, proposable, submit
from operations.core import Actor, Context, OperationError
from tenancy.scope import activate

log = structlog.get_logger(__name__)

PROTOCOL_VERSIONS = ("2026-07-28", "2025-11-25", "2025-06-18")
SERVER_INFO = {"name": "esgtech", "title": "ESGtech.ai", "version": "1"}
# Calls per token per minute, shared by every server process (DatabaseCache).
RATE_LIMIT = 120


def metadata_url() -> str:
    return f"{settings.APP_URL}/.well-known/oauth-protected-resource/mcp"


def resource_url() -> str:
    return f"{settings.APP_URL}/mcp"


# Tools


@dataclass(frozen=True)
class Tool:
    name: str
    title: str
    description: str
    schema: dict[str, Any]
    scope: str
    run: Callable[[HttpRequest, Principal, dict[str, Any]], Any]
    read_only: bool = True


def _obj(properties: dict[str, Any], required: list[str]) -> dict[str, Any]:
    return {"type": "object", "properties": properties, "required": required}


INT = {"type": "integer"}
STR = {"type": "string"}
UUID_ = {"type": "string", "format": "uuid"}


def _dump(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json", by_alias=True)
    return value


def _as(request: HttpRequest, principal: Principal) -> HttpRequest:
    request.auth = principal  # type: ignore[attr-defined]
    return request


def _bounded(args: dict[str, Any], name: str, low: int, high: int) -> int | None:
    """The range checks the API's query parameters make, which a direct call skips."""
    value = args.get(name)
    if value is None or value == "":
        return None
    number = int(value)
    if not low <= number <= high:
        raise ValueError(f"{name} must be between {low} and {high}.")
    return number


def _sites(request: HttpRequest, principal: Principal, args: dict[str, Any]) -> Any:
    from sites.api import site_list

    return site_list(
        _as(request, principal),
        month=_bounded(args, "month", 1, 12),
        year=_bounded(args, "year", 1, 32767),
    )


def _questions(request: HttpRequest, principal: Principal, args: dict[str, Any]) -> Any:
    from ghg.entries_api import scope_questions

    return scope_questions(
        _as(request, principal),
        scope=str(args.get("scope", "1")),
        site_id=args.get("siteId"),
        year=str(args.get("year", "")),
        month=str(args.get("month", "")),
    )


def _form(request: HttpRequest, principal: Principal, args: dict[str, Any]) -> Any:
    from ghg.api import form_config

    return form_config(
        _as(request, principal),
        method=args["method"],
        code=args["code"],
        year=_bounded(args, "year", 1900, 2200) or int(args["year"]),
        month=_bounded(args, "month", 1, 12),
    )


def _form_fields(request: HttpRequest, principal: Principal, args: dict[str, Any]) -> Any:
    from ghg.api import FormBriefIn, form_brief

    payload = FormBriefIn.model_validate(
        {k: args[k] for k in ("year", "month", "values", "search") if args.get(k) is not None}
    )
    return form_brief(_as(request, principal), args["method"], args["code"], payload)


def _validate(request: HttpRequest, principal: Principal, args: dict[str, Any]) -> Any:
    from ghg.api import FormValidateIn, form_validate

    payload = FormValidateIn.model_validate(
        {"year": args["year"], "month": args.get("month"), "values": args.get("values", {})}
    )
    return form_validate(_as(request, principal), args["method"], args["code"], payload)


def _entries(request: HttpRequest, principal: Principal, args: dict[str, Any]) -> Any:
    from ghg.entries_api import entries

    return entries(
        _as(request, principal),
        site_id=UUID(str(args["siteId"])),
        question_code=args["questionCode"],
        month=str(args["month"]),
        year=str(args["year"]),
        methodology=args.get("methodology"),
    )


def _proposals(request: HttpRequest, principal: Principal, args: dict[str, Any]) -> Any:
    rows = PendingAction.objects.filter(
        on_behalf_of=principal.user, agent_client_id=principal.agent_client_id
    )
    if args.get("batchId"):
        rows = rows.filter(batch_id=UUID(str(args["batchId"])))
    return {
        "items": [
            {
                "id": str(a.pk),
                "operation": a.operation,
                "status": a.status,
                "summary": a.summary,
                "batchId": str(a.batch_id) if a.batch_id else None,
                "error": a.error,
            }
            for a in rows.order_by("-created_at")[:200]
        ]
    }


def _ctx(principal: Principal, *, dry_run: bool) -> Context:
    return Context(
        actor=Actor(kind="agent", user_id=principal.user.pk), dry_run=dry_run, principal=principal
    )


def _preview_tool(op_name: str) -> Callable[[HttpRequest, Principal, dict[str, Any]], Any]:
    def run(request: HttpRequest, principal: Principal, args: dict[str, Any]) -> Any:
        from operations.core import run_operation

        op_class = proposable()[op_name]
        data = op_class.input.model_validate(args)
        return run_operation(op_class(), _ctx(principal, dry_run=True), data)

    return run


def _propose_tool(op_name: str) -> Callable[[HttpRequest, Principal, dict[str, Any]], Any]:
    def run(request: HttpRequest, principal: Principal, args: dict[str, Any]) -> Any:
        rest = {k: v for k, v in args.items() if k not in ("idempotencyKey", "batchId")}
        data = ProposeIn(
            operation=op_name,
            input=rest,
            idempotency_key=str(args.get("idempotencyKey") or ""),
            batch_id=args.get("batchId"),
        )
        return submit(_ctx(principal, dry_run=False), data)

    return run


def _op_schema(op_name: str) -> dict[str, Any]:
    schema = proposable()[op_name].input.model_json_schema(by_alias=True)
    return {
        "type": "object",
        "properties": schema.get("properties", {}),
        "required": [],
    }


def _propose_schema(op_name: str) -> dict[str, Any]:
    schema = _op_schema(op_name)
    schema["properties"] = {
        **schema["properties"],
        "idempotencyKey": {**STR, "maxLength": 200},
        "batchId": UUID_,
    }
    schema["required"] = ["idempotencyKey"]
    return schema


OP_TITLES = {
    "ghg.create_entry": "an entry",
    "ghg.update_entry": "a change to an entry",
    "ghg.delete_entry": "deleting an entry",
    "ghg.skip_entry": "skipping a question for a month",
}


def tools() -> list[Tool]:
    period = {"month": {**INT, "minimum": 1, "maximum": 12}, "year": INT}
    out = [
        Tool(
            "list_sites",
            "List sites",
            "The caller's sites with GHG progress for a month.",
            _obj(period, []),
            READ,
            _sites,
        ),
        Tool(
            "list_questions",
            "List questions",
            "The GHG questions of a scope for a site and month; scope 1, 2, 3 or protocol.",
            _obj({"scope": STR, "siteId": UUID_, **period}, ["siteId", "month", "year"]),
            READ,
            _questions,
        ),
        Tool(
            "get_form_fields",
            "Get form fields",
            "The fields of a question's entry form to fill next, without emission factors. "
            "method is defra or ghgp. Send the values so far each time: an answer can show more "
            "fields, and waitingFor names the fields to answer first. Send an option's value, not "
            "its label. When optionCount is more than the options listed, send search with words "
            'for that field, such as {"type": "glass"}. A field with calculate holds the result '
            "of that formula over the other fields. When errors is empty, check the whole entry "
            "with preview_create_entry before proposing it.",
            _obj(
                {
                    "method": STR,
                    "code": STR,
                    **period,
                    "values": {"type": "object"},
                    "search": {"type": "object", "additionalProperties": STR},
                },
                ["method", "code", "year"],
            ),
            READ,
            _form_fields,
        ),
        Tool(
            "get_form",
            "Get form",
            "The whole entry form with every option and emission factor of a question. This can "
            "be very long; use get_form_fields to fill an entry. method is defra or ghgp.",
            _obj({"method": STR, "code": STR, **period}, ["method", "code", "year"]),
            READ,
            _form,
        ),
        Tool(
            "validate_form",
            "Validate form",
            "Checks form values and shows the factor they would use. Saves nothing.",
            _obj(
                {"method": STR, "code": STR, **period, "values": {"type": "object"}},
                ["method", "code", "year", "values"],
            ),
            READ,
            _validate,
        ),
        Tool(
            "list_entries",
            "List entries",
            "A site's saved entries of one question and month.",
            _obj(
                {"siteId": UUID_, "questionCode": STR, **period, "methodology": STR},
                ["siteId", "questionCode", "month", "year"],
            ),
            READ,
            _entries,
        ),
        Tool(
            "list_proposals",
            "List proposals",
            "This agent's proposals for the person and their status.",
            _obj({"batchId": UUID_}, []),
            READ,
            _proposals,
        ),
    ]
    for op_name in sorted(proposable()):
        action = op_name.split(".", 1)[1]
        what = OP_TITLES.get(op_name, op_name)
        out.append(
            Tool(
                f"preview_{action}",
                f"Preview {what}",
                f"Shows the result of {what} without saving anything.",
                _op_schema(op_name),
                READ,
                _preview_tool(op_name),
            )
        )
        out.append(
            Tool(
                f"propose_{action}",
                f"Propose {what}",
                f"Sends {what} to the person for confirmation. Nothing is saved until they "
                "confirm it in ESGtech.ai. Send the same idempotencyKey to retry safely; give "
                "proposals sent together one batchId.",
                _propose_schema(op_name),
                PROPOSE,
                _propose_tool(op_name),
                read_only=False,
            )
        )
    return out


def _tool_entry(tool: Tool) -> dict[str, Any]:
    return {
        "name": tool.name,
        "title": tool.title,
        "description": tool.description,
        "inputSchema": tool.schema,
        "annotations": {"readOnlyHint": tool.read_only, "destructiveHint": False},
    }


# JSON-RPC


class RpcError(Exception):
    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _result(id_: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": id_, "result": result}


def _error(id_: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": id_, "error": {"code": code, "message": message}}


def _tool_result(payload: Any, *, is_error: bool = False) -> dict[str, Any]:
    structured = payload if isinstance(payload, dict) else {"result": payload}
    return {
        "content": [{"type": "text", "text": json.dumps(structured, default=str)}],
        "structuredContent": structured,
        "isError": is_error,
    }


def _call(request: HttpRequest, principal: Principal, params: dict[str, Any]) -> dict[str, Any]:
    name = params.get("name")
    found = {t.name: t for t in tools()}.get(str(name))
    if found is None:
        raise RpcError(-32602, f"Unknown tool: {name}")
    if found.scope not in principal.agent_scopes:
        return _tool_result({"error": "insufficient_scope", "scope": found.scope}, is_error=True)
    args = params.get("arguments") or {}
    if not isinstance(args, dict):
        raise RpcError(-32602, "Arguments must be an object.")
    try:
        return _tool_result(_dump(found.run(request, principal, args)))
    except OperationError as err:
        problem = {"type": err.type_, "detail": err.detail, "errors": err.errors}
        return _tool_result(problem, is_error=True)
    except HttpError as err:
        return _tool_result({"status": err.status_code, "detail": str(err)}, is_error=True)
    except PermissionDenied as err:
        return _tool_result({"type": "forbidden", "detail": str(err)}, is_error=True)
    except ObjectDoesNotExist:
        return _tool_result({"type": "not_found", "detail": "Not found."}, is_error=True)
    except (ValidationError, DjangoValidationError, KeyError, TypeError, ValueError) as err:
        return _tool_result({"type": "invalid_arguments", "detail": str(err)}, is_error=True)


def _dispatch(request: HttpRequest, principal: Principal, message: dict[str, Any]) -> Any:
    method = message.get("method")
    params = message.get("params") or {}
    if method == "initialize":
        asked = params.get("protocolVersion")
        version = asked if asked in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0]
        return {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": SERVER_INFO,
            "instructions": (
                "Read with the list_ and get_ tools. Changes go to the person as proposals; "
                "nothing is saved until they confirm it."
            ),
        }
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [_tool_entry(t) for t in tools() if t.scope in principal.agent_scopes]}
    if method == "tools/call":
        return _call(request, principal, params)
    raise RpcError(-32601, f"Method not found: {method}")


def _unauthorized(error: str | None = None, scope: str | None = None) -> HttpResponse:
    parts = [f'resource_metadata="{metadata_url()}"']
    if error:
        parts.insert(0, f'error="{error}"')
    if scope:
        parts.append(f'scope="{scope}"')
    status = 403 if error == "insufficient_scope" else 401
    response = JsonResponse({"error": error or "invalid_token"}, status=status)
    response["WWW-Authenticate"] = "Bearer " + ", ".join(parts)
    return response


def _limited(token: str) -> bool:
    import hashlib

    # Called outside the request's transaction, so parallel calls with one token don't queue
    # on the counter row and a failed call still counts.
    key = "mcp:" + hashlib.sha256(token.encode()).hexdigest()
    cache.add(key, 0, timeout=60)
    try:
        return cache.incr(key) > RATE_LIMIT
    except ValueError:
        return False


@transaction.non_atomic_requests
@csrf_exempt
def endpoint(request: HttpRequest) -> HttpResponse:
    if request.method != "POST":
        # No server-sent stream: every reply comes back on its own POST.
        return HttpResponse(status=405, headers={"Allow": "POST"})
    token = bearer(request)
    if token is None:
        return _unauthorized()
    if _limited(token):
        return JsonResponse({"error": "rate_limited"}, status=429, headers={"Retry-After": "60"})
    with transaction.atomic():
        return _serve(request, token)


def _serve(request: HttpRequest, token: str) -> HttpResponse:
    try:
        principal = token_principal(request, resource_url(), READ)
    except OperationError as err:
        if err.status == 401:
            return _unauthorized("invalid_token")
        return JsonResponse({"error": err.type_, "detail": err.detail}, status=err.status)
    activate(scope_for(principal, request))
    try:
        message = json.loads(request.body)
    except ValueError:
        return JsonResponse(_error(None, -32700, "Parse error"), status=400)
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        return JsonResponse(_error(None, -32600, "Invalid request"), status=400)
    if "id" not in message:
        return HttpResponse(status=202)  # a notification or a response: nothing to answer
    try:
        reply = _result(message["id"], _dispatch(request, principal, message))
    except RpcError as err:
        reply = _error(message["id"], err.code, err.message)
    return JsonResponse(reply)


def protected_resource(request: HttpRequest) -> JsonResponse:
    """RFC 9728: where to get a token for the MCP endpoint, and what it may hold."""
    response = JsonResponse(
        {
            "resource": resource_url(),
            "authorization_servers": [settings.APP_URL],
            "scopes_supported": [READ, PROPOSE],
            "bearer_methods_supported": ["header"],
            "resource_name": "ESGtech.ai",
        }
    )
    response["Access-Control-Allow-Origin"] = "*"
    return response
