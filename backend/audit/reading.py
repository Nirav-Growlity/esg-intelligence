"""What the audit screens show of a row: names, labels, snapshots, option lists and the actor
summary (audit.md O3 step 7, O4, O6, O7)."""

import json
from collections.abc import Iterable, Sequence
from datetime import date, datetime
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from django.db.models import Count, Max, QuerySet
from django.db.models.functions import TruncDate

from accounts.models import User
from audit.labels import fallback_summary, humanize
from audit.models import ArchivedAuditLog, AuditLog, AuditRecord
from audit.writer import SNAPSHOT_LIMIT, redact
from core.schema import Schema
from orgs.models import Organization
from sites.models import Site

KOLKATA = ZoneInfo("Asia/Kolkata")
# Question codes belong to a question bank chosen by the record type; ordered for the picker.
QUESTION_SOURCES = ("ghg", "esg_dm", "esg_score")


class LogRow(Schema):
    id: UUID
    action: str
    action_at: datetime
    module: str
    object_type: str
    object_id: UUID | None
    org_id: UUID | None
    org_name: str | None
    site_id: UUID | None
    site_name: str | None
    summary: str
    changed_fields: list[str] | None
    actor_id: UUID | None
    actor_name: str | None
    actor_role: str
    impersonated_by: UUID | None
    impersonator_name: str | None
    impersonator_role: str | None
    # The outside agent that proposed the change, when a person confirmed an agent's proposal
    # (or the agent's own proposal row).
    agent_name: str | None
    source: str
    request_id: str
    ques_code: str
    ques_label: str | None
    period_start: date | None
    # The archived year the row is read from; None for a live row.
    archive_id: UUID | None


class Snapshot(Schema):
    data: Any
    preview: str | None
    truncated: bool
    size: int


class LogDetail(LogRow):
    ip_address: str | None
    user_agent: str
    old_data: Snapshot
    new_data: Snapshot


def _people(ids: Iterable[UUID | None]) -> dict[UUID, User]:
    wanted = {i for i in ids if i is not None}
    return {u.pk: u for u in User.objects.filter(pk__in=wanted)} if wanted else {}


def _org_names(ids: Iterable[UUID | None]) -> dict[UUID, str]:
    wanted = {i for i in ids if i is not None}
    if not wanted:
        return {}
    return dict(Organization.objects.filter(pk__in=wanted).values_list("pk", "company_name"))


def _site_names(ids: Iterable[UUID | None]) -> dict[UUID, str]:
    # Deleted and locked sites keep their names in the history.
    wanted = {i for i in ids if i is not None}
    if not wanted:
        return {}
    return dict(Site.objects.filter(pk__in=wanted).values_list("pk", "name"))


def _agent_names(ids: Iterable[str | None]) -> dict[str, str]:
    from allauth.idp.oidc.models import Client

    from agents.builtin import NAMES

    wanted = {i for i in ids if i}
    if not wanted:
        return {}
    return NAMES | {
        pk: name or pk
        for pk, name in Client.objects.filter(pk__in=wanted).values_list("pk", "name")
    }


def ques_label(code: str) -> str | None:
    # The question banks arrive with the GHG and ESG milestones; until then the code reads.
    return humanize(code) if code else None


def rows_out(rows: Sequence[AuditRecord]) -> list[LogRow]:
    people = _people(
        [r.actor_id for r in rows if not r.actor_name] + [r.impersonated_by for r in rows]
    )
    orgs = _org_names(r.org_id for r in rows)
    sites = _site_names(r.site_id for r in rows)
    agents = _agent_names(r.agent_client_id for r in rows)
    out = []
    for row in rows:
        actor = people.get(row.actor_id) if row.actor_id else None
        staff = people.get(row.impersonated_by) if row.impersonated_by else None
        label = ques_label(row.ques_code)
        summary = row.summary
        if row.source == "legacy" or not summary:
            summary = fallback_summary(row.action, row.object_type, label, row.period_start)
        out.append(
            LogRow(
                id=row.id,
                action=row.action,
                action_at=row.action_at,
                module=row.module,
                object_type=row.object_type,
                object_id=row.object_id,
                org_id=row.org_id,
                org_name=orgs.get(row.org_id) if row.org_id else None,
                site_id=row.site_id,
                site_name=sites.get(row.site_id) if row.site_id else None,
                summary=summary,
                changed_fields=row.changed_fields,
                actor_id=row.actor_id,
                actor_name=row.actor_name or (actor.name if actor else None) or None,
                actor_role=row.actor_role,
                impersonated_by=row.impersonated_by,
                impersonator_name=staff.name if staff else None,
                impersonator_role=staff.platform_role if staff else None,
                agent_name=(
                    agents.get(row.agent_client_id, row.agent_client_id)
                    if row.agent_client_id
                    else None
                ),
                source=row.source,
                request_id=row.request_id,
                ques_code=row.ques_code,
                ques_label=label,
                period_start=row.period_start,
                archive_id=row.archive_id if isinstance(row, ArchivedAuditLog) else None,
            )
        )
    return out


def snapshot(value: Any) -> Snapshot:
    if value is None:
        return Snapshot(data=None, preview=None, truncated=False, size=0)
    # Masked again on read, so rows stored before the key list grew are masked too.
    masked = redact(value)
    text = json.dumps(masked, indent=2, ensure_ascii=False)
    size = len(text.encode())
    if size > SNAPSHOT_LIMIT:
        return Snapshot(data=None, preview=text[:SNAPSHOT_LIMIT], truncated=True, size=size)
    return Snapshot(data=masked, preview=text, truncated=False, size=size)


def detail_out(row: AuditRecord, *, show_ip: bool) -> LogDetail:
    (listed,) = rows_out([row])
    return LogDetail(
        **listed.model_dump(),
        ip_address=(row.ip_address or None) if show_ip else None,
        user_agent=row.user_agent,
        old_data=snapshot(row.old_data),
        new_data=snapshot(row.new_data),
    )


# Filter options (O6)


class ValueCount(Schema):
    value: str
    count: int


class ActorOption(Schema):
    id: UUID
    name: str
    role: str
    count: int


class NamedCount(Schema):
    id: UUID
    name: str | None
    count: int


class QuestionOption(Schema):
    module: str
    code: str
    label: str
    count: int


class FilterOptions(Schema):
    modules: list[ValueCount]
    actions: list[ValueCount]
    actors: list[ActorOption]
    sites: list[NamedCount]
    questions: list[QuestionOption]
    organizations: list[NamedCount]


def _counts(rows: QuerySet[AuditLog], field: str) -> list[ValueCount]:
    grouped = rows.exclude(**{field: ""}).values(field).annotate(n=Count("id"))
    return [ValueCount(value=g[field], count=g["n"]) for g in grouped.order_by("-n", field)]


def _question_source(object_type: str) -> str | None:
    if object_type in ("entries", "ghg_protocol_entries"):
        return "ghg"
    if object_type == "esg_entries":
        return "esg_score"
    if object_type.startswith(("esg_data_management", "corporate_disclosures")):
        return "esg_dm"
    return None


def _actors(rows: QuerySet[AuditLog], *, with_impersonators: bool) -> list[ActorOption]:
    grouped: list[Any] = list(
        rows.exclude(actor_id__isnull=True)
        .values("actor_id")
        .annotate(n=Count("id"), name=Max("actor_name"), role=Max("actor_role"))
    )
    staff: list[Any] = (
        list(
            rows.exclude(impersonated_by__isnull=True)
            .values("impersonated_by")
            .annotate(n=Count("id"))
        )
        if with_impersonators
        else []
    )
    people = _people([g["actor_id"] for g in grouped] + [s["impersonated_by"] for s in staff])

    def name_of(pk: UUID, stored: str = "") -> str:
        person = people.get(pk)
        return stored or (person.name if person else "") or f"User #{pk}"

    actors = {
        g["actor_id"]: ActorOption(
            id=g["actor_id"], name=name_of(g["actor_id"], g["name"]), role=g["role"], count=g["n"]
        )
        for g in grouped
    }
    for s in staff:
        pk = s["impersonated_by"]
        if pk in actors:
            actors[pk].count += s["n"]
            continue
        person = people.get(pk)
        role = person.platform_role if person else ""
        actors[pk] = ActorOption(id=pk, name=name_of(pk), role=role, count=s["n"])
    return sorted(actors.values(), key=lambda a: (-a.count, a.name))


def _sites(rows: QuerySet[AuditLog], limit: int | None = None) -> list[Any]:
    grouped = (
        rows.exclude(site_id__isnull=True)
        .values("site_id")
        .annotate(n=Count("id"))
        .order_by("-n", "site_id")
    )
    return list(grouped[:limit] if limit else grouped)


def _questions(rows: QuerySet[AuditLog]) -> list[QuestionOption]:
    grouped = rows.exclude(ques_code="").values("object_type", "ques_code").annotate(n=Count("id"))
    merged: dict[tuple[str, str], QuestionOption] = {}
    for g in grouped:
        source = _question_source(g["object_type"])
        if source is None:
            continue
        key = (source, g["ques_code"])
        if key in merged:
            merged[key].count += g["n"]
        else:
            label = ques_label(g["ques_code"]) or g["ques_code"]
            merged[key] = QuestionOption(
                module=source, code=g["ques_code"], label=label, count=g["n"]
            )
    return sorted(
        merged.values(), key=lambda q: (QUESTION_SOURCES.index(q.module), -q.count, q.code)
    )


def filter_options(
    rows: QuerySet[AuditLog],
    *,
    all_modules: QuerySet[AuditLog],
    every_org: QuerySet[AuditLog] | None,
    pick_org_first: bool,
    with_impersonators: bool,
) -> FilterOptions:
    """`rows` is narrowed by every pick, `all_modules` by all but the module, and `every_org`
    (platform screens) by none of the org picks."""
    organizations: list[NamedCount] = []
    if every_org is not None:
        grouped = list(
            every_org.exclude(org_id__isnull=True)
            .values("org_id")
            .annotate(n=Count("id"))
            .order_by("-n")
        )
        names = _org_names(g["org_id"] for g in grouped)
        organizations = [
            NamedCount(id=g["org_id"], name=names[g["org_id"]], count=g["n"])
            for g in grouped
            if g["org_id"] in names
        ]
    # Across every org these lists group the whole table, so staff pick an org first.
    sites = [] if pick_org_first else _sites(rows)
    site_names = _site_names(s["site_id"] for s in sites)
    return FilterOptions(
        modules=_counts(all_modules, "module"),
        actions=_counts(rows, "action"),
        actors=[] if pick_org_first else _actors(rows, with_impersonators=with_impersonators),
        sites=[
            NamedCount(id=s["site_id"], name=site_names.get(s["site_id"]), count=s["n"])
            for s in sites
        ],
        questions=[] if pick_org_first else _questions(rows),
        organizations=organizations,
    )


# Actor summary (O7)


class SummaryActor(Schema):
    id: UUID
    name: str | None
    role: str
    last_active_at: datetime


class ModuleActionCount(Schema):
    module: str
    action: str
    count: int


class DayCount(Schema):
    day: date
    count: int


class SiteCount(Schema):
    site_id: UUID
    name: str | None
    count: int


class ActorSummary(Schema):
    actor: SummaryActor
    totals: list[ModuleActionCount]
    by_day: list[DayCount]
    top_sites: list[SiteCount]


def actor_summary(rows: QuerySet[AuditLog], actor_id: UUID) -> ActorSummary | None:
    latest = rows.order_by("-action_at", "-id").first()
    if latest is None:
        return None
    name = latest.actor_name or None
    if name is None:
        person = _people([actor_id]).get(actor_id)
        name = person.name if person and person.name else None
    totals = rows.values("module", "action").annotate(n=Count("id")).order_by("-n")
    days = (
        rows.annotate(day=TruncDate("action_at", tzinfo=KOLKATA))
        .values("day")
        .annotate(n=Count("id"))
        .order_by("day")
    )
    top = _sites(rows, limit=5)
    site_names = _site_names(s["site_id"] for s in top)
    return ActorSummary(
        actor=SummaryActor(
            id=actor_id, name=name, role=latest.actor_role, last_active_at=latest.action_at
        ),
        totals=[
            ModuleActionCount(module=t["module"], action=t["action"], count=t["n"]) for t in totals
        ],
        by_day=[DayCount(day=d["day"], count=d["n"]) for d in days],
        top_sites=[
            SiteCount(site_id=s["site_id"], name=site_names.get(s["site_id"]), count=s["n"])
            for s in top
        ],
    )
