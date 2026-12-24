"""Entry reads for the entry page (entries.md E1, E9, E10, E11). Writes are operations.

Mounted under the ghg router (`/api/v1/ghg`). Each read checks the feature, the site in the
caller's org and, unlike today, the caller's site assignment (S30). A locked site's entries are
invisible, as today's site-lock plugin makes them. DEFRA and GHG Protocol rows share `ghg_entry`
(ADR 0019); every read keeps to one family by code, never by scope.
"""

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any, Final
from uuid import UUID

from django.db.models import Q, QuerySet
from django.http import HttpRequest, HttpResponseRedirect
from ninja import Query, Router
from ninja.errors import HttpError

from accounts.http_auth import SessionAuth
from accounts.models import User
from accounts.principal import Principal
from agents.auth import agent_or_session
from audit.models import AuditLog
from core.problems import Problem
from core.schema import Schema
from files.storage import store
from ghg import attachments
from ghg import entry_rules as rules
from ghg.calc.jsnum import truthy
from ghg.models import Entry
from ghg.questions import (
    CATEGORIES,
    PROTOCOL_SCOPE,
    QUESTIONS,
    by_scope,
    feature_for_code,
    is_protocol_code,
)
from ghg.totals.rows import DEFRA_CODES, PROTOCOL_CODES
from orgs.models import Organization
from sites.access import reachable_sites
from sites.models import Site

router = Router(tags=["ghg"], by_alias=True, auth=SessionAuth())

ERRORS: dict[int, Any] = {400: Problem, 401: Problem, 403: Problem, 404: Problem}
# types/revision-history.ts:16
REVISION_ACTIONS: Final = (
    "insert",
    "update",
    "delete",
    "ghg_approval_approved",
    "ghg_approval_rejected",
    "ghg_approval_self_override",
)
PAGE_SIZE: Final = 20
# document/download: today's API streamed; its viewer page signed links for 300 s.
DOCUMENT_LINK_SECONDS: Final = 300
# C rows share `ghg_entry` but keep today's audit object type (ADR 0019).
OBJECT_TYPES: Final = {False: "entries", True: "ghg_protocol_entries"}
SCOPE_FEATURES: Final = {
    "1": "ghg.scope1",
    "2": "ghg.scope2",
    "3": "ghg.scope3.defra",
    "3-ghg": "ghg.scope3.protocol",
}


def _caller(request: HttpRequest) -> tuple[User, Organization]:
    principal: Principal = request.auth  # type: ignore[attr-defined]
    user = principal.user
    org = Organization.objects.filter(pk=user.org_id).first() if user.org_id else None
    if org is None:
        raise HttpError(403, "Feature unavailable")
    return user, org


def _feature(org: Organization, key: str | None) -> None:
    if not rules.feature_on(org, key):
        raise HttpError(403, "Feature unavailable")


def _site(user: User, org: Organization, site_id: UUID) -> Site:
    site = rules.live_site(org, site_id)
    if site is None:
        raise HttpError(404, "Site not found")
    if not rules.reaches(user, site.pk):
        raise HttpError(403, "You do not have access to this site.")
    return site


def _protocol_table(code: str) -> bool:
    """Today's table choice: C-prefixed, and at most three characters before any `-`."""
    return code.upper().startswith("C") and len(code.split("-")[0]) <= 3


def _family(protocol: bool) -> Q:
    return PROTOCOL_CODES if protocol else DEFRA_CODES


def _period(month: str, year: str) -> tuple[int, int]:
    """Today's reads compare the stored text with the query text; the month is a number now
    (ADR 0016), so a month the store could not hold finds nothing."""
    m, y = rules.month_number(month), rules.year_number(year)
    if m is None or y is None or not 0 < y < 32768:
        raise HttpError(400, "Invalid month or year provided")
    return m, y


# The entry grid (E1, get-entries.ts)


class EntryRow(Schema):
    id: UUID
    question_code: str
    month: int
    year: int
    emission: Decimal | None
    info: dict[str, Any]
    created_at: datetime
    # None while maker-checker is off, as today.
    approval_status: str | None
    approved_by: UUID | None
    approval_comment: str | None
    has_file: bool
    # The stored key, which an edit sends back in the file field to keep the file
    # (`ghg.update_entry`), and the name it downloads as.
    file_key: str | None
    file_name: str | None


class EntryList(Schema):
    items: list[EntryRow]


@router.get(
    "/entries",
    response={200: EntryList, **ERRORS},
    operation_id="ghg_entries",
    auth=agent_or_session(),
)
def entries(
    request: HttpRequest,
    site_id: Annotated[UUID, Query(alias="siteId")],
    question_code: Annotated[str, Query(alias="questionCode")],
    month: str,
    year: str,
    methodology: str | None = None,
) -> EntryList:
    """The site's live entries of one question and month, newest first, skips left out. For a
    C code, `methodology` keeps the rows of that methodology, as today's grid shows them."""
    user, org = _caller(request)
    _feature(org, feature_for_code(question_code))
    site = _site(user, org, site_id)
    m, y = _period(month, year)
    protocol = is_protocol_code(question_code)
    rows = (
        Entry.objects.live()
        .filter(_family(protocol))
        .filter(
            org_id=org.pk, site_id=site.pk, question_code=question_code.upper(), month=m, year=y
        )
        .order_by("-created_at", "-pk")
    )
    if protocol and methodology:
        rows = rows.filter(info__methodology=methodology)
    status_on = org.maker_checker_enabled
    return EntryList(
        items=[
            EntryRow(
                id=e.pk,
                question_code=e.question_code,
                month=e.month,
                year=e.year,
                emission=e.emission,
                info=rules.wire(e.info),
                created_at=e.created_at,
                approval_status=e.approval_status if status_on else None,
                approved_by=e.approved_by,
                approval_comment=e.approval_comment,
                has_file=bool(e.file_key),
                file_key=e.file_key or None,
                file_name=attachments.download_name(e.file_key) if e.file_key else None,
            )
            for e in rows
            if isinstance(e.info, dict) and e.info.get("status") != "skipped"
        ]
    )


# The months that hold entries, for the assistant's spreadsheets (ADR 0040)


class FilledMonth(Schema):
    site_id: UUID
    month: int


class FilledMonths(Schema):
    items: list[FilledMonth]


@router.get(
    "/entries/months", response={200: FilledMonths, **ERRORS}, operation_id="ghg_filled_months"
)
def filled_months(
    request: HttpRequest,
    question_code: Annotated[str, Query(alias="questionCode")],
    year: Annotated[int, Query(gt=0, lt=32768)],
) -> FilledMonths:
    """Where the caller's sites already have an entry of one question and year, skips left out."""
    user, org = _caller(request)
    _feature(org, feature_for_code(question_code))
    rows = (
        Entry.objects.live()
        .filter(_family(is_protocol_code(question_code)))
        .filter(
            org_id=org.pk,
            site_id__in=reachable_sites(user).values("pk"),
            question_code=question_code.upper(),
            year=year,
            # A skip has none.
            emission__isnull=False,
        )
        .order_by("site_id", "month")
        .values_list("site_id", "month")
        .distinct()
    )
    return FilledMonths(items=[FilledMonth(site_id=s, month=m) for s, m in rows])


# The left menu (E11, questions/by-scope) and the progress bar (get.ts:380)


class QuestionRow(Schema):
    code: str
    slug: str
    # A live row of this code and month with an emission; a skip has none.
    filled: bool


class Progress(Schema):
    # Questions of the scope with any live row this month, skips included.
    answered: int
    total: int


class ScopeQuestionsOut(Schema):
    questions: list[QuestionRow]
    progress: Progress


@router.get(
    "/questions",
    response={200: ScopeQuestionsOut, **ERRORS},
    operation_id="ghg_scope_questions",
    auth=agent_or_session(),
)
def scope_questions(
    request: HttpRequest,
    scope: str = "1",
    site_id: Annotated[str | None, Query(alias="siteId")] = None,
    year: str | None = None,
    month: str | None = None,
) -> ScopeQuestionsOut:
    user, org = _caller(request)
    if not (truthy(site_id) and truthy(year) and truthy(month)):
        raise HttpError(400, "Missing required parameters: siteId, year, month")
    _feature(org, SCOPE_FEATURES.get(scope))
    site_pk = rules.as_uuid(site_id)
    if site_pk is None:
        raise HttpError(404, "Site not found")
    site = _site(user, org, site_pk)
    m, y = _period(str(month), str(year))
    protocol = scope == PROTOCOL_SCOPE
    menu: list[tuple[str, str]] = (
        [(c.code, c.slug) for c in sorted(CATEGORIES.values(), key=lambda c: c.number)]
        if protocol
        else [(q.code, q.slug) for q in by_scope(scope)]
    )
    live = (
        Entry.objects.live()
        .filter(_family(protocol))
        .filter(org_id=org.pk, site_id=site.pk, month=m, year=y)
    )
    # A C category is filled by a row of any methodology.
    codes = [code for code, _ in menu]
    filled = set(
        live.filter(emission__isnull=False)
        .filter(question_code__in=codes)
        .values_list("question_code", flat=True)
    )
    # By code, never by the stored scope (ADR 0019); every stored scope is its question's.
    answered = live.filter(question_code__in=codes).values("question_code").distinct().count()
    return ScopeQuestionsOut(
        questions=[QuestionRow(code=code, slug=slug, filled=code in filled) for code, slug in menu],
        progress=Progress(answered=answered, total=len(menu)),
    )


# Revision history (E9, E10)


class Revision(Schema):
    id: UUID
    action: str
    at: datetime
    entry_id: UUID | None
    actor_name: str
    actor_email: str
    actor_role: str
    changed_fields: list[str]
    # The audit snapshots as stored; the drawer labels and formats them with the form.
    before: Any
    after: Any


class EntryRevisionsOut(Schema):
    revisions: list[Revision]
    total: int


class QuestionRevisionsOut(EntryRevisionsOut):
    page: int
    limit: int


def _history(entry_ids: list[UUID], *, protocol: bool) -> QuerySet[AuditLog]:
    # Changes staff made while signed in as someone are never shown to the org.
    return AuditLog.objects.filter(
        object_type=OBJECT_TYPES[protocol],
        object_id__in=entry_ids,
        impersonated_by__isnull=True,
        action__in=REVISION_ACTIONS,
    ).order_by("-action_at", "-id")


def _revisions(rows: list[AuditLog]) -> list[Revision]:
    people = {u.pk: u for u in User.objects.filter(pk__in={r.actor_id for r in rows if r.actor_id})}
    out = []
    for r in rows:
        person = people.get(r.actor_id) if r.actor_id else None
        out.append(
            Revision(
                id=r.id,
                action=r.action,
                at=r.action_at,
                entry_id=r.object_id,
                # Today joins the user's current name and email.
                actor_name=(person.name if person else "") or r.actor_name,
                actor_email=(person.email if person else "") or r.actor_email,
                actor_role=r.actor_role,
                changed_fields=list(r.changed_fields or []),
                before=r.old_data,
                after=r.new_data,
            )
        )
    return out


@router.get(
    "/entries/{entry_id}/revisions",
    response={200: EntryRevisionsOut, **ERRORS},
    operation_id="ghg_entry_revisions",
)
def entry_revisions(
    request: HttpRequest,
    entry_id: str,
    question_code: Annotated[str | None, Query(alias="questionCode")] = None,
) -> EntryRevisionsOut:
    user, org = _caller(request)
    pk = rules.as_uuid(entry_id)
    if pk is None:
        raise HttpError(400, "Invalid entry ID")
    protocol = bool(question_code and _protocol_table(question_code))
    # The code only picks the family: a C row is found with a C code, a Q row without one.
    # Today's lookup skips deleted entries too, so their history is reachable from neither
    # endpoint.
    entry = Entry.objects.live().filter(_family(protocol)).filter(org_id=org.pk, pk=pk).first()
    if entry is None:
        raise HttpError(404, "Entry not found")
    _feature(org, feature_for_code(entry.question_code))
    if not rules.reaches(user, entry.site_id):
        raise HttpError(403, "You do not have access to this site.")
    rows = list(_history([entry.pk], protocol=protocol))
    return EntryRevisionsOut(revisions=_revisions(rows), total=len(rows))


@router.get(
    "/entries/{entry_id}/document",
    response={302: None, **ERRORS},
    operation_id="ghg_entry_document",
)
def entry_document(request: HttpRequest, entry_id: str) -> HttpResponseRedirect:
    """The entry's Supporting Document (files.md, "Download GHG entry document"): a 300 s link
    named as today, without the leading `digits_` groups. Today's route looked the file up by
    key with no site check and streamed it; here the entry is found by id, with the site checks
    of every other entry read."""
    user, org = _caller(request)
    pk = rules.as_uuid(entry_id)
    entry = Entry.objects.live().filter(org_id=org.pk, pk=pk).first() if pk else None
    if entry is None:
        raise HttpError(404, "Entry not found")
    _feature(org, feature_for_code(entry.question_code))
    if not rules.reaches(user, entry.site_id):
        raise HttpError(403, "You do not have access to this site.")
    if not entry.file_key or store().head(entry.file_key) is None:
        raise HttpError(404, "File not found")
    name = attachments.download_name(entry.file_key)
    return HttpResponseRedirect(store().signed_get(entry.file_key, name, DOCUMENT_LINK_SECONDS))


@router.get(
    "/revisions",
    response={200: QuestionRevisionsOut, **ERRORS},
    operation_id="ghg_question_revisions",
)
def question_revisions(
    request: HttpRequest,
    question_code: Annotated[str | None, Query(alias="questionCode")] = None,
    month: str | None = None,
    year: str | None = None,
    site_id: Annotated[str | None, Query(alias="siteId")] = None,
    methodology: str | None = None,
    page: int = 1,
) -> QuestionRevisionsOut:
    """`methodology` narrows a C code's rows to `info.methodology`; a Q code ignores it."""
    user, org = _caller(request)
    if not (question_code and month and year and site_id):
        raise HttpError(400, "Missing required parameters")
    _feature(org, feature_for_code(question_code))
    site_pk = rules.as_uuid(site_id)
    site = rules.live_site(org, site_pk) if site_pk else None
    if site is not None and not rules.reaches(user, site.pk):
        raise HttpError(403, "You do not have access to this site.")
    m, y = rules.month_number(month), rules.year_number(year)
    protocol = _protocol_table(question_code)
    code = question_code.upper()
    ids: list[UUID] = []
    known = code in QUESTIONS or code in CATEGORIES
    if site is not None and m is not None and y is not None and known:
        # Only live entries: a deleted entry's history drops out here (kept, quirk 15).
        found = (
            Entry.objects.live()
            .filter(_family(protocol))
            .filter(org_id=org.pk, site_id=site.pk, question_code=code, month=m, year=y)
        )
        if protocol and methodology:
            found = found.filter(info__methodology=methodology)
        ids = list(found.values_list("pk", flat=True))
    if not ids:
        return QuestionRevisionsOut(revisions=[], total=0, page=page, limit=PAGE_SIZE)
    history = _history(ids, protocol=protocol)
    offset = (page - 1) * PAGE_SIZE
    rows = list(history[offset : offset + PAGE_SIZE]) if offset >= 0 else []
    return QuestionRevisionsOut(
        revisions=_revisions(rows), total=history.count(), page=page, limit=PAGE_SIZE
    )
