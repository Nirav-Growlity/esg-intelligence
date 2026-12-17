"""Reads of the three audit screens (audit.md O3, O4, O6, O7).

/org: the viewer's own org, for its org_admin and owner. /growlity: Growlity Audit Logs, for
staff with `audit_logs.view`. /admin: Admin Logs, for staff with `admin_logs.view`. Staff
screens read in platform scope, entered only after the permission check. Audit Logs and
Growlity Audit Logs export CSV and Excel files (`export.py`); archives come with M11.
"""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse
from ninja import Query, Router
from ninja.errors import HttpError

from accounts.http_auth import SessionAuth
from accounts.models import ClientRole
from accounts.principal import Principal
from audit import export
from audit.filters import (
    LogFilters,
    OptionFilters,
    TimeRange,
    apply,
    by_actor,
    by_module,
    in_range,
    in_scope,
)
from audit.reading import (
    ActorSummary,
    FilterOptions,
    LogDetail,
    LogRow,
    actor_summary,
    detail_out,
    filter_options,
    rows_out,
)
from audit.visibility import Screen, ScreenKind, visible
from core.problems import Problem
from core.schema import Schema
from tenancy.scope import current, scoped

router = Router(tags=["audit"], by_alias=True, auth=SessionAuth())

NO_ACCESS = "You don't have access to audit logs"
ORG_VIEWERS = {ClientRole.ORG_ADMIN, ClientRole.OWNER}
GRANT: dict[ScreenKind, str] = {"growlity": "audit_logs.view", "admin": "admin_logs.view"}
ERRORS: dict[int, Any] = {401: Problem, 403: Problem, 404: Problem, 422: Problem}
EXPORT_ERRORS: dict[int, Any] = {**ERRORS, 400: Problem, 429: Problem}
EXPORT_FILE: dict[str, Any] = {
    "responses": {
        200: {
            "description": "The audit log as CSV or Excel",
            "content": {
                media: {"schema": {"type": "string", "format": "binary"}}
                for media in (export.CSV_TYPE, export.XLSX_TYPE)
            },
        }
    }
}


class LogPage(Schema):
    rows: list[LogRow]
    total: int


@contextmanager
def _screen(request: HttpRequest, kind: ScreenKind) -> Iterator[Screen]:
    principal: Principal = request.auth  # type: ignore[attr-defined]
    user = principal.user
    if kind == "org":
        if user.org_id is None or user.role.lower() not in ORG_VIEWERS:
            raise PermissionDenied(NO_ACCESS)
        yield Screen("org", user.pk, org_id=user.org_id)
        return
    staff = principal.require_staff(GRANT[kind])
    with scoped(current().platform()):
        yield Screen(kind, user.pk, super_admin=staff.is_super_admin)


def _actor(raw: str, screen: Screen) -> UUID:
    if raw == "me":
        return screen.viewer_id
    try:
        return UUID(raw)
    except ValueError:
        raise HttpError(422, "Invalid user") from None


def _mount(kind: ScreenKind, *, with_summary: bool, with_export: bool) -> None:
    def logs(request: HttpRequest, filters: Query[LogFilters]) -> LogPage:
        with _screen(request, kind) as screen:
            rows = apply(visible(screen), screen, filters).order_by("-action_at", "-id")
            start = (filters.page - 1) * filters.limit
            page = list(rows[start : start + filters.limit])
            return LogPage(rows=rows_out(page), total=rows.count())

    def log(request: HttpRequest, log_id: UUID) -> LogDetail:
        with _screen(request, kind) as screen:
            row = visible(screen).filter(pk=log_id).first()
            if row is None:
                raise HttpError(404, screen.not_found)
            return detail_out(row, show_ip=screen.platform)

    def options(request: HttpRequest, filters: Query[OptionFilters]) -> FilterOptions:
        with _screen(request, kind) as screen:
            everywhere = in_range(visible(screen), filters)
            if filters.object_type:
                everywhere = everywhere.filter(object_type=filters.object_type)
            all_modules = in_scope(everywhere, screen, filters)
            return filter_options(
                by_module(all_modules, filters),
                all_modules=all_modules,
                every_org=by_module(everywhere, filters) if screen.platform else None,
                pick_org_first=screen.platform
                and not (filters.org_id or filters.platform_only or filters.object_type),
                with_impersonators=screen.platform,
            )

    def summary(request: HttpRequest, actor: str, filters: Query[TimeRange]) -> ActorSummary:
        with _screen(request, kind) as screen:
            actor_id = _actor(actor, screen)
            rows = by_actor(
                by_module(in_range(visible(screen), filters), filters), screen, [actor_id]
            )
            found = actor_summary(rows, actor_id)
            if found is None:
                raise HttpError(404, "No activity for this person")
            return found

    def download(request: HttpRequest, filters: Query[export.ExportFilters]) -> HttpResponse:
        with _screen(request, kind) as screen:
            return export.respond(screen, filters)

    views: list[tuple[str, Callable[..., Any], Any]] = [
        ("/logs", logs, LogPage),
        ("/logs/{log_id}", log, LogDetail),
        ("/filter-options", options, FilterOptions),
    ]
    if with_summary:
        views.append(("/actors/{actor}/summary", summary, ActorSummary))
    if with_export:
        # A POST: an export writes its own audit row and uses up a rate-limit slot, so a link
        # on another site must not set one off (GET skips the CSRF check).
        router.post(
            f"/{kind}/export",
            response=EXPORT_ERRORS,
            operation_id=f"audit_{kind}_export",
            openapi_extra=EXPORT_FILE,
        )(download)
    for path, view, schema in views:
        router.get(
            f"/{kind}{path}",
            response={200: schema, **ERRORS},
            operation_id=f"audit_{kind}_{view.__name__}",
        )(view)


_mount("org", with_summary=True, with_export=True)
_mount("growlity", with_summary=True, with_export=True)
# Admin Logs has no person panel and no export (audit.md O7, O8).
_mount("admin", with_summary=False, with_export=False)
