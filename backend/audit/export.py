"""Audit log export (audit.md O8, "Reports and exports"): today's CSV and Excel files.

The file is built inside the request, not streamed: the RLS scope lives in the request's
transaction, which a streaming body would outlive. Archived rows of the range follow the
live ones, up to the same cap (O8).
"""

import io
import re
from collections.abc import Iterator
from datetime import datetime, timedelta
from itertools import batched, chain
from typing import Final, Literal

import xlsxwriter
from django.core.cache import cache
from django.db import connection
from django.db.models import QuerySet
from django.http import HttpResponse
from django.utils import timezone
from ninja.errors import HttpError

from audit import archived
from audit.filters import LogFilters, apply
from audit.labels import ACTIONS, FIELDS, MODULES, OBJECT_TYPES, ROLES, label
from audit.models import AuditRecord
from audit.reading import KOLKATA, LogRow, rows_out
from audit.visibility import Screen, visible, visible_archived
from audit.writer import record
from tenancy.scope import current, scoped

MAX_ROWS = 100_000
PAGE_SIZE: Final = 1000
MAX_RANGE: Final = timedelta(days=366)
EXPORTS_PER_WINDOW: Final = 5
WINDOW: Final = timedelta(seconds=60)

NO_RANGE: Final = "Pick a from and to date to export"
TOO_LONG: Final = "Export at most 1 year at a time"
TOO_MANY: Final = "Too many exports, try again in a minute"

HEADERS: Final = [
    "Time (IST)",
    "Actor",
    "Role",
    "Action",
    "Module",
    "Site",
    "Summary",
    "Changed fields",
    "Record type",
    "Record ID",
]
# IP and request id are for Growlity support work, so only the Growlity file has them.
GROWLITY_HEADERS: Final = [*HEADERS, "Organization", "IP", "Request ID"]
CSV_TYPE: Final = "text/csv; charset=utf-8"
XLSX_TYPE: Final = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
# OWASP CSV injection: a cell starting with one of these runs as a formula in Excel.
_FORMULA_START = re.compile(r"^[=+\-@\t\r]")
_NEEDS_QUOTES = re.compile(r'[",\r\n]')


class ExportFilters(LogFilters):
    format: Literal["csv", "xlsx"] = "csv"


def _now() -> datetime:
    return timezone.now()


def _allowed(key: str) -> bool:
    """Five exports a minute, the minute starting at the first (src/utils/rate-limit.ts). Kept
    in the shared cache, so every server process counts together (audit.md edge case 7).

    The count commits with the request, after the file is built, so one person's exports take
    a lock and run one at a time: parallel ones would all read the same old count."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", [key])
    now = _now()
    count, ends = cache.get(key) or (0, now)
    if ends <= now:
        count, ends = 0, now + WINDOW
    if count >= EXPORTS_PER_WINDOW:
        return False
    cache.set(key, (count + 1, ends), timeout=(ends - now).total_seconds())
    return True


def _range(f: ExportFilters) -> tuple[datetime, datetime]:
    if f.from_ is None or f.to is None:
        raise HttpError(400, NO_RANGE)
    if f.to - f.from_ > MAX_RANGE:
        raise HttpError(400, TOO_LONG)
    return f.from_, f.to


def _audit(screen: Screen, f: ExportFilters) -> None:
    filters = f.model_dump(
        mode="json",
        by_alias=True,
        exclude_defaults=True,
        exclude={"page", "limit", "format", "org_id", "platform_only"},
    )
    after: dict[str, object] = {"format": f.format, "filters": filters}
    org_id = screen.org_id
    if screen.platform:
        after["platformOnly"] = f.platform_only
        # The row belongs to the picked org, or to none (export/route.ts:36).
        org_id = f.org_id
    with scoped(current().acting_in(org_id) if org_id else current()):
        record(
            action="export",
            module="admin",
            object_type="audit_logs",
            summary=f"Exported the audit log as {f.format.upper()}",
            after=after,
        )


def _pages[M: AuditRecord](rows: QuerySet[M], cap: int) -> Iterator[list[M]]:
    """Newest first, up to the cap, through one server-side cursor: one query, not one per page.
    The snapshots can be 256 KB each and the file never shows them."""
    rows = rows.defer("old_data", "new_data", "user_agent", "actor_email")
    newest = rows.order_by("-action_at", "-id")[:cap]
    for page in batched(newest.iterator(chunk_size=PAGE_SIZE), PAGE_SIZE, strict=False):
        yield list(page)


def _cells(row: AuditRecord, shown: LogRow, growlity: bool) -> list[str]:
    actor = shown.actor_name or (f"User #{row.actor_id}" if row.actor_id else "")
    values = [
        row.action_at.astimezone(KOLKATA).strftime("%Y-%m-%d %H:%M:%S"),
        actor,
        label(ROLES, row.actor_role),
        label(ACTIONS, row.action),
        label(MODULES, row.module) if row.module else "",
        shown.site_name or "",
        shown.summary,
        ", ".join(label(FIELDS, field) for field in row.changed_fields or []),
        label(OBJECT_TYPES, row.object_type),
        str(row.object_id) if row.object_id else "",
    ]
    if growlity:
        values += [shown.org_name or "Platform", row.ip_address, row.request_id]
    return values


def _lines(screen: Screen, f: ExportFilters) -> Iterator[list[str]]:
    """Live rows, then archived ones while the cap allows (queryAuditLogs.ts:528-543)."""
    plan = archived.plan(screen, f)
    live = apply(archived.after_cutoff(visible(screen)), screen, f)
    old = archived.reading(apply(visible_archived(screen), screen, f), plan)
    written = 0
    for rows in (live, old):
        if written >= MAX_ROWS:
            break
        for page in _pages(rows, MAX_ROWS - written):
            written += len(page)
            for row, shown in zip(page, rows_out(page), strict=True):
                yield _cells(row, shown, screen.platform)


def _csv_cell(text: str) -> str:
    if _FORMULA_START.match(text):
        text = f"'{text}"
    return f'"{text.replace('"', '""')}"' if _NEEDS_QUOTES.search(text) else text


def _csv(headers: list[str], lines: Iterator[list[str]]) -> bytes:
    out = io.BytesIO()
    # The BOM makes Excel read the file as UTF-8, so ₂ and ₹ show correctly.
    out.write("\ufeff".encode())
    for cells in chain([headers], lines):
        out.write((",".join(_csv_cell(cell) for cell in cells) + "\r\n").encode())
    return out.getvalue()


def _xlsx(headers: list[str], lines: Iterator[list[str]]) -> bytes:
    out = io.BytesIO()
    # Excel never evaluates a string cell, so these cells need no formula guard.
    book = xlsxwriter.Workbook(
        out,
        {
            "constant_memory": True,
            "strings_to_formulas": False,
            "strings_to_urls": False,
            "strings_to_numbers": False,
        },
    )
    sheet = book.add_worksheet("Audit log")
    for index, cells in enumerate(chain([headers], lines)):
        for column, cell in enumerate(cells):
            sheet.write_string(index, column, cell)
    book.close()
    return out.getvalue()


def respond(screen: Screen, f: ExportFilters) -> HttpResponse:
    """In today's order: rate limit, range, the export's own audit row, then the file."""
    if not _allowed(f"audit-export:{screen.kind}:{screen.viewer_id}"):
        raise HttpError(429, TOO_MANY)
    start, end = _range(f)
    _audit(screen, f)
    growlity = screen.platform
    headers = GROWLITY_HEADERS if growlity else HEADERS
    lines = _lines(screen, f)
    body = _csv(headers, lines) if f.format == "csv" else _xlsx(headers, lines)
    first = start.astimezone(KOLKATA).date().isoformat()
    last = end.astimezone(KOLKATA).date().isoformat()
    response = HttpResponse(body, content_type=CSV_TYPE if f.format == "csv" else XLSX_TYPE)
    response["Content-Disposition"] = (
        f'attachment; filename="audit-log-{first}-to-{last}.{f.format}"'
    )
    response["Cache-Control"] = "no-store"
    return response
