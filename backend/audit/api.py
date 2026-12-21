"""Reads of the three audit screens (audit.md O3, O4, O6, O7).

/org: the viewer's own org, for its org_admin and owner. /growlity: Growlity Audit Logs, for
staff with `audit_logs.view`. /admin: Admin Logs, for staff with `admin_logs.view`. Staff
screens read in platform scope, entered only after the permission check. Audit Logs and
Growlity Audit Logs export CSV and Excel files (`export.py`). Archived years are appended
after live rows (`archived.py`); Growlity Audit Logs downloads an archived year's raw file.
"""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Annotated, Any
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse
from ninja import Query, Router
from ninja.errors import HttpError

from accounts.http_auth import SessionAuth
from accounts.models import ClientRole
from accounts.principal import Principal
from audit import archived, export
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
from audit.models import AuditArchive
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
from audit.visibility import Screen, ScreenKind, visible, visible_archived
from audit.writer import record
from core.problems import Problem
from core.schema import Schema
from files.storage import store
from orgs.models import Organization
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
    archive: archived.ArchiveState


class ArchiveDownload(Schema):
    url: str
    sha256: str


ARCHIVE_LINK_SECONDS = 15 * 60


def _download_archive(archive_id: UUID) -> ArchiveDownload:
    """O9: a 15-minute link to the raw file, which holds every column as stored, so Growlity
    Audit Logs alone offers it. The download is audited under the archive's org."""
    found = AuditArchive.objects.filter(pk=archive_id).first()
    if found is None:
        raise HttpError(404, "Archive not found")
    org = Organization.objects.filter(pk=found.org_id).first() if found.org_id else None
    owner = (
        org.company_name
        if org
        else ("platform" if found.org_id is None else f"org #{found.org_id}")
    )
    with scoped(current().acting_in(found.org_id) if found.org_id else current()):
        record(
            action="export",
            module="admin",
            object_type="audit_log_archives",
            object_id=found.pk,
            summary=f"Downloaded archived audit log {found.label} ({owner})",
        )
    name = f"audit-log-{found.org_id or 'platform'}-{found.label}.jsonl.gz"
    url = store().signed_get(found.storage_key, name, ARCHIVE_LINK_SECONDS)
    return ArchiveDownload(url=url, sha256=found.sha256)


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
            plan = archived.plan(screen, filters)
            newest = ("-action_at", "-id")
            live = apply(archived.after_cutoff(visible(screen)), screen, filters)
            old = archived.reading(apply(visible_archived(screen), screen, filters), plan)
            # Archived rows follow the live ones: a page past the live rows reads on into them.
            live_total = live.count()
            offset = (filters.page - 1) * filters.limit
            page: list[Any] = list(live.order_by(*newest)[offset : offset + filters.limit])
            start = max(0, offset - live_total)
            page += old.order_by(*newest)[start : start + filters.limit - len(page)]
            return LogPage(
                rows=rows_out(page), total=live_total + old.count(), archive=plan.state()
            )

    def log(
        request: HttpRequest,
        log_id: UUID,
        archive_id: Annotated[UUID | None, Query(alias="archiveId")] = None,
    ) -> LogDetail:
        with _screen(request, kind) as screen:
            row: Any
            if archive_id is not None:
                row = visible_archived(screen).filter(pk=log_id, archive_id=archive_id).first()
            else:
                row = archived.after_cutoff(visible(screen)).filter(pk=log_id).first()
            if row is None:
                raise HttpError(404, screen.not_found)
            return detail_out(row, show_ip=screen.platform)

    def archive(request: HttpRequest, archive_id: UUID) -> ArchiveDownload:
        with _screen(request, kind):
            return _download_archive(archive_id)

    def options(request: HttpRequest, filters: Query[OptionFilters]) -> FilterOptions:
        with _screen(request, kind) as screen:
            # Options list live rows only, as today (audit.md edge case 12).
            everywhere = in_range(archived.after_cutoff(visible(screen)), filters)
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
            live = archived.after_cutoff(visible(screen))
            rows = by_actor(by_module(in_range(live, filters), filters), screen, [actor_id])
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
    if with_export and kind == "growlity":
        # A POST, like the export: it writes an audit row (audit.md O9). Admin Logs has no
        # download (audit.md edge case 4), and the org screen never gets the raw file.
        router.post(
            f"/{kind}/archives/{{archive_id}}",
            response={200: ArchiveDownload, **ERRORS},
            operation_id=f"audit_{kind}_archive_download",
        )(archive)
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
