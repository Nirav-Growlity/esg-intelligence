"""Today's data into the new tables, one organization at a time (build plan M11, ADR 0026).

Three phases, each in its own transaction:

1. Platform head: platform role switches and staff accounts with no org.
2. Each org: the org and its features, users, sites and assignments, GHG entries (Q4 to Q17
   links in a second pass), calorific values, intensity figures, inbox rows, audit rows. Any
   value that can't be carried over unchanged refuses the whole org; the report lists why, and
   nothing of that org is written.
3. Platform tail: change and access requests, the Super Admin inbox, the sign-in log and the
   audit rows with no org, which point at rows of every org.

Runs as the schema owner (like `migrate`): the audit trigger keeps imported rows' own actor and
time only for the owner, in the import scope. Rows go in with `ON CONFLICT (id) DO NOTHING` and
ids made from the old rows, so running an export again adds nothing twice. Audit rows can never be
removed, so a rehearsal starts from a fresh database.
"""

import json
import tempfile
from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import ExitStack
from dataclasses import dataclass, field
from decimal import Decimal
from functools import partial
from pathlib import Path
from typing import IO, Any, Final
from uuid import UUID

from django.db import DataError, IntegrityError, transaction

from accounts.hashers import legacy_password
from accounts.models import AccountStatus, PlatformRole, PlatformRoleSetting, User
from accounts.staff import KNOWN
from approvals.models import (
    ACCESS_HOURS,
    AccessRequest,
    AccessStatus,
    ChangeRequest,
    ChangeStatus,
)
from audit import years
from audit.models import ArchivedAuditLog, AuditArchive, AuditLog, LoginLog
from ghg.models import Entry
from ghg.questions import CATEGORIES, PROTOCOL_SCOPE, QUESTIONS
from intensity.models import OrgIntensityMetric, SiteOperationalMetric
from legacy import convert
from legacy.convert import Refused
from legacy.export import Export, Row
from legacy.ids import Ids
from legacy.sql import insert
from notifications.models import ADMIN_TYPES, Notification
from orgs.features import KEYS
from orgs.models import FeatureAccess, Organization
from sites.models import Site, SiteAssignment, SiteFuelCvOverride, SiteStatus
from tenancy.scope import Scope, scoped

PLATFORM: Final = "platform"
SYSTEM: Final = {"actor_kind": "system", "actor_role": "system", "actor_name": "import_legacy"}
SITE_STATUS: Final = {0: SiteStatus.LIVE, 2: SiteStatus.LOCKED, 1: SiteStatus.DELETED}
WAITING_CHANGES: Final = (ChangeStatus.PENDING, ChangeStatus.APPLYING)
# ADR 0026: staff who could change factors with `.view` keep that ability.
FACTOR_WRITES: Final = ("emission_factors.manage", "emission_factors.approve")
# Audit object types that name rows of another table than their own name.
OBJECT_TABLES: Final = {"organization": "organizations", "user": "users", "site": "sites"}
NOT_STAFF: Final = ("supplier", "user")


@dataclass
class Names:
    """The owner's answers for country and state names no list holds (ADR 0012)."""

    countries: dict[str, str] = field(default_factory=dict)
    states: dict[str, dict[str, str]] = field(default_factory=dict)

    @classmethod
    def read(cls, path: Path | None) -> Names:
        if path is None:
            return cls()
        raw = json.loads(path.read_text(encoding="utf-8"))
        return cls(raw.get("countries", {}), raw.get("states", {}))


@dataclass
class Report:
    imported: list[str] = field(default_factory=list)
    refused: dict[str, list[str]] = field(default_factory=dict)
    counts: Counter[str] = field(default_factory=Counter)
    notes: list[str] = field(default_factory=list)

    def note(self, text: str) -> None:
        self.notes.append(text)

    def text(self) -> str:
        lines = ["# Legacy import", "", "## Imported", ""]
        lines += [f"- {name}" for name in self.imported] or ["- none"]
        lines += ["", "## Rows written", ""]
        lines += [f"- {table}: {n}" for table, n in sorted(self.counts.items())]
        lines += ["", "## Refused (nothing of these was written)", ""]
        for org, reasons in sorted(self.refused.items()):
            lines.append(f"- {org}")
            lines += [f"  - {r}" for r in reasons[:50]]
            if len(reasons) > 50:
                lines.append(f"  - … and {len(reasons) - 50} more")
        if not self.refused:
            lines.append("- none")
        lines += ["", "## Notes", ""] + ([f"- {n}" for n in self.notes] or ["- none"])
        return "\n".join(lines) + "\n"


class OrgRefused(Exception):
    def __init__(self, reasons: list[str]) -> None:
        super().__init__("; ".join(reasons))
        self.reasons = reasons


def _org_key(value: Any) -> str:
    """Today's org column as the key of its org: text in users, sites and notifications."""
    found = convert.legacy_id(value)
    return PLATFORM if found is None else str(found)


class _Partition:
    """One pass over a large table, each org's rows spooled to its own file."""

    def __init__(
        self, stack: ExitStack, export: Export, tables: tuple[str, ...], key: Callable[[Row], str]
    ):
        folder = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="legacy-")))
        files: dict[str, IO[str]] = {}
        lines = (line for table in tables for line in export.lines(table))
        with ExitStack() as writing:
            for line in lines:
                k = key(json.loads(line, parse_float=Decimal))
                if k not in files:
                    files[k] = writing.enter_context(
                        (folder / f"{k}.jsonl").open("w", encoding="utf-8")
                    )
                files[k].write(line)
        self.folder = folder
        self.keys = frozenset(files)

    def rows(self, org: str) -> Iterator[Row]:
        path = self.folder / f"{org}.jsonl"
        if path.is_file():
            with path.open(encoding="utf-8") as f:
                for line in f:
                    yield json.loads(line, parse_float=Decimal)


class Importer:
    def __init__(self, export: Export, names: Names | None = None) -> None:
        self.x = export
        self.zone = export.zone
        self.names = names or Names()
        self.report = Report()
        self.ids = Ids()
        self.orgs = {str(r["id"]): r for r in export.rows("organizations")}
        users = {str(r["id"]): r for r in export.rows("users")}
        # Owner's decision 2026-12-18 (ADR 0026): supplier logins (supplier module, not in v1)
        # and self sign-ups that never joined an org are not staff; they stay behind, listed.
        self.left_out = sorted((k for k, u in users.items() if _outside(u)), key=int)
        self.users = {k: u for k, u in users.items() if k not in self.left_out}
        # Owner's decision 2026-12-18 (ADR 0026): one email in one org is one person here, the
        # row today's sign-in finds (the first, auth.ts:39); the others' history points at it.
        self.merged = _same_email(self.users)
        for key in self.merged:
            del self.users[key]
        self.sites = {str(r["id"]): r for r in export.rows("sites")}
        self.roles = {str(r["id"]): r for r in export.rows("growlity_admin_role")}
        self.grants = {str(r["user_id"]): r for r in export.rows("growlity_admin_user_permission")}
        self.credentials = {
            str(r["userId"]): r
            for r in export.rows("account")
            if r.get("providerId") == "credential"
        }
        self._reseed()

    # --- helpers

    def _when(self, value: Any) -> Any:
        try:
            return convert.when(value, self.zone)
        except Refused:
            return None

    def _user(self, value: Any) -> UUID | None:
        """For a plain id column: the person's id even if their org was refused."""
        return self.ids.find("users", convert.legacy_id(value))

    def _refresh_present(self) -> None:
        """Foreign keys need rows that exist: an org refused this run, or never imported, has
        none. Read in platform scope, so earlier runs count too."""
        with scoped(self._scope(None, "platform")):
            self.present_users = set(User.objects.values_list("id", flat=True))
            self.present_orgs = set(Organization.objects.values_list("id", flat=True))

    def _person(self, value: Any) -> UUID | None:
        found = self._user(value)
        return found if found in self.present_users else None

    def _org_ref(self, value: Any) -> UUID | None:
        found = self.ids.find("organizations", convert.legacy_id(value))
        return found if found in self.present_orgs else None

    def _scope(self, org_id: UUID | None, kind: str = "org") -> Scope:
        return Scope(kind=kind, org_id=org_id, **SYSTEM)  # type: ignore[arg-type]

    # --- entry point

    def run(self, only: list[str] | None = None, *, platform: bool = True) -> Report:
        """Every org, or the ones in `only` (today's ids); `platform` adds the head and tail."""
        self.x.verify()
        self._orphans()
        if platform:
            try:
                with transaction.atomic():
                    self._platform_head()
                    self.ids.save()
            except OrgRefused as refused:
                # Staff are every org's actors and deciders; nothing goes on without them.
                self.report.refused["platform staff"] = refused.reasons
                return self.report
            except (IntegrityError, DataError) as clash:
                first = f"database refused a row: {clash}".splitlines()[0]
                self.report.refused["platform staff"] = [first]
                return self.report
        wanted = [k for k in sorted(self.orgs, key=int) if only is None or k in only]
        with ExitStack() as stack:
            by_org = lambda r: _org_key(r["org_id"])  # noqa: E731
            entries = _Partition(stack, self.x, ("entries",), by_org)
            protocol = _Partition(stack, self.x, ("ghg_protocol_entries",), by_org)
            # Today's archived years come back as history, to be archived again here.
            audit = _Partition(stack, self.x, ("audit_logs", "audit_logs_archived"), by_org)
            for key in wanted:
                self._one_org(key, entries, protocol, audit)
            for part, name in (
                (entries, "entries"),
                (protocol, "ghg_protocol_entries"),
                (audit, "audit_logs"),
            ):
                stray = sorted(part.keys - self.orgs.keys() - {PLATFORM})
                if stray:
                    self.report.note(f"{name}: rows of orgs not in the export, left out: {stray}")
            if platform:
                with transaction.atomic():
                    self._platform_tail(audit)
                    self.ids.save()
        self._archived_years()
        return self.report

    def _archived_years(self) -> None:
        """Today's archived years, for the owner to archive again once the import is done."""
        found: set[tuple[str, int]] = set()
        for r in self.x.rows("audit_logs_archived"):
            when = self._when(r.get("action_at"))
            if when is not None:
                found.add((_org_key(r.get("org_id")), years.year_of(when)))
        for key, year in sorted(found, key=lambda k: (k[0] != PLATFORM, k[0], k[1])):
            org = "platform" if key == PLATFORM else self.ids.find("organizations", key)
            if org is None:
                continue
            self.report.note(
                f"archived today: org {key} {years.label(year)};"
                f" run archive_audit_log --fy {year} --org {org}"
            )

    def _one_org(self, key: str, *parts: _Partition) -> None:
        label = f"org {key} {self.orgs[key].get('company_name', '')}".strip()
        counted = self.report.counts.copy(), len(self.report.notes)
        try:
            with transaction.atomic():
                self._org(key, *parts)
                self.ids.save()
        except OrgRefused as refused:
            self.report.refused[label] = refused.reasons
            self._forget(counted)
        except Refused as bad:
            # A value checked outside a step's own guard still refuses only its org.
            self.report.refused[label] = [str(bad)]
            self._forget(counted)
        # A row the database won't take refuses its org; a lost connection stops the run.
        except (IntegrityError, DataError) as clash:
            self.report.refused[label] = [f"database refused a row: {clash}".splitlines()[0]]
            self._forget(counted)
        else:
            self.report.imported.append(label)

    def _forget(self, counted: tuple[Counter[str], int]) -> None:
        """A rolled-back org: its ids, its rows written and its notes are gone."""
        self.report.counts, notes = counted
        del self.report.notes[notes:]
        self.ids = Ids()
        self._reseed()

    def _reseed(self) -> None:
        """Every row others point at gets its id now, from its own creation time."""
        for table, rows in (
            ("organizations", self.orgs),
            ("users", self.users),
            ("sites", self.sites),
        ):
            for key, row in rows.items():
                self.ids.of(table, key, self._when(row.get("created_at") or row.get("createdAt")))
        for key, kept in self.merged.items():
            self.ids.alias("users", key, kept)

    # --- platform

    def _platform_head(self) -> None:
        with scoped(self._scope(None, "platform")):
            for role in self.roles.values():
                key = role["role_key"]
                if key in PlatformRole.values:
                    PlatformRoleSetting.objects.update_or_create(
                        key=key, defaults={"is_active": convert.flag(role["is_active"])}
                    )
            staff = [u for k, u in self.users.items() if _org_key(u.get("org_id")) == PLATFORM]
            reasons: list[str] = []
            rows = []
            for u in staff:
                try:
                    rows.append(self._user_row(u, None))
                except Refused as bad:
                    reasons.append(f"user {u['id']}: {bad}")
            if reasons:
                raise OrgRefused(reasons)
            self.report.counts["users"] += insert(User, rows)

    def _orphans(self) -> None:
        if self.left_out:
            self.report.note(
                "users with no organization who are not staff, left out:"
                f" [{', '.join(self.left_out)}]"
            )
        for table, rows in (("users", self.users), ("sites", self.sites)):
            stray = sorted(
                (
                    k
                    for k, r in rows.items()
                    if _org_key(r.get("org_id")) not in (*self.orgs, PLATFORM)
                ),
                key=int,
            )
            if stray:
                self.report.note(f"{table} of orgs not in the export, left out: {stray}")

    def _platform_tail(self, audit: _Partition) -> None:
        self._refresh_present()
        with scoped(self._scope(None, "platform")):
            self._change_requests()
            self._access_requests()
            self._admin_inbox()
            self._login_logs()
        self._audit(None, audit.rows(PLATFORM))

    # --- one org

    def _org(self, key: str, entries: _Partition, protocol: _Partition, audit: _Partition) -> None:
        reasons: list[str] = []
        org_id = self.ids.of("organizations", key)
        with scoped(self._scope(org_id)):
            org = self._guard(reasons, f"organization {key}", lambda: self._org_row(key))
            if org is None:
                raise OrgRefused(reasons)
            self.report.counts["organizations"] += insert(Organization, [org])
            self._features(key, org_id)
            self._org_users(key, org_id, reasons)
            sites = self._org_sites(key, org_id, reasons)
            if reasons:
                raise OrgRefused(reasons)
            self._assignments(key, org_id, sites)
            self._entries(key, org_id, entries.rows(key), protocol.rows(key), reasons)
            self._site_rows(key, org_id, sites, reasons)
            self._org_metrics(key, org_id, reasons)
            self._user_inbox(key, org_id, reasons)
            if reasons:
                raise OrgRefused(reasons)
        self._audit(org_id, audit.rows(key))

    def _guard[T](self, reasons: list[str], what: str, make: Callable[[], T]) -> T | None:
        try:
            return make()
        except Refused as bad:
            reasons.append(f"{what}: {bad}")
            return None

    def _org_row(self, key: str) -> dict[str, Any]:
        r = self.orgs[key]
        country = convert.country_code(r.get("country"), self.names.countries)
        logo = self._logo(key, r.get("company_image"))
        expiry = self._when(r.get("expiry_date"))
        if expiry is None:
            raise Refused("no expiry date")
        plan = str(r.get("subscription") or "").strip().lower()
        # No plan is a state today ("Not Set" in the staff list, organizations.md).
        if plan not in ("", "basic", "pro", "premium", "enterprise", "custom"):
            raise Refused(f"subscription {r.get('subscription')!r}")
        deleted = convert.flag(r.get("is_deleted") or 0)
        return {
            "id": self.ids.of("organizations", key),
            "org_code": convert.text(r.get("org_code"), 25, "org code"),
            "company_name": convert.text(r.get("company_name"), 50, "company name"),
            "address": convert.text(r.get("address"), 100, "address"),
            "country": country,
            "state": convert.state_code(r.get("state"), country, self.names.states),
            "city": convert.text(r.get("city"), 50, "city"),
            "zip_code": convert.text(r.get("zip_code"), 20, "zip code"),
            "website": convert.text(r.get("website"), 255, "website"),
            "sector": convert.text(r.get("sector"), 255, "sector"),
            "sub_sector": convert.text(r.get("sub_sector"), 255, "sub-sector"),
            "industry": convert.text(r.get("industry"), 255, "industry"),
            "employee": convert.text(r.get("employee"), 50, "employee"),
            "about": r.get("about") or "",
            "company_image": logo,
            "subscription": plan,
            "site_limit": r.get("site_limit"),
            "user_limit": r.get("user_limit"),
            "expiry_date": expiry,
            "measurement_year": r.get("measurement_year"),
            "scope_3_selection": r.get("scope_3_selection") or "both",
            "maker_checker_enabled": convert.flag(r.get("maker_checker_enabled") or 0),
            "access": r.get("access") or "all",
            "is_deleted": deleted,
            "deleted_at": self._when(r.get("deleted_at")),
            "deleted_by": self._user(r.get("deleted_by")),
            "created_at": self._when(r.get("created_at")),
            "updated_at": self._when(r.get("updated_at")),
        }

    def _logo(self, org: str, value: Any) -> str | None:
        """Imported keys keep today's environment prefix, and it must be exactly this export's
        environment: a key of another environment names an object in another bucket."""
        key = (value or "").strip() or None
        if key is None or key.lower().startswith("https://"):
            return key
        if key.startswith("organizations/"):
            # Owner, 2026-12-19: a logo never holds back an org; staff upload it again.
            self.report.note(f"org {org}: logo key {key!r} has no environment prefix; left out")
            return None
        prefix, _, rest = key.partition("/")
        if not rest.startswith("organizations/"):
            raise Refused(f"logo key {key!r} is outside every organization folder")
        if prefix != self.x.environment:
            raise Refused(f"logo key prefix {prefix!r}, expected {self.x.environment!r}")
        return key

    def _features(self, key: str, org_id: UUID) -> None:
        rows, unknown = [], []
        for r in self.x.rows("organization_feature_access"):
            if str(r["org_id"]) != key:
                continue
            if r["feature_key"] not in KEYS:
                unknown.append(r["feature_key"])
                continue
            rows.append(
                {
                    "id": self.ids.of(
                        "organization_feature_access",
                        f"{key}:{r['feature_key']}",
                        self._when(r.get("updated_at")),
                    ),
                    "org_id": org_id,
                    "feature_key": r["feature_key"],
                    "state": r["state"],
                    "updated_by": self._user(r.get("updated_by")),
                }
            )
        if unknown:
            self.report.note(
                f"org {key}: feature keys not in the catalog, left out: {sorted(unknown)}"
            )
        self.report.counts["feature access"] += insert(FeatureAccess, rows)

    # --- users

    def _org_users(self, key: str, org_id: UUID, reasons: list[str]) -> None:
        for merged, kept in self.merged.items():
            if _org_key(self.users[kept].get("org_id")) == key:
                self.report.note(
                    f"org {key}: user {merged} has the email of user {kept};"
                    f" merged into user {kept}"
                )
        rows = []
        for u in self.users.values():
            if _org_key(u.get("org_id")) != key:
                continue
            made = self._guard(reasons, f"user {u['id']}", partial(self._user_row, u, org_id))
            if made is not None:
                rows.append(made)
        if not reasons:
            self.report.counts["users"] += insert(User, rows)

    def _user_row(self, u: Row, org_id: UUID | None) -> dict[str, Any]:
        key = str(u["id"])
        role = convert.client_role(u.get("role"))
        if org_id is None and role:
            raise Refused(f"client role {role} with no organization")
        if org_id is not None and not role and convert.legacy_id(u.get("admin_role_id")) is None:
            raise Refused("no client role")
        spelled = str(u.get("role") or "").strip()
        if spelled in convert.RESPELLED:
            self.report.note(
                f"org {_org_key(u.get('org_id'))}: user {key} role {spelled!r} imported as {role}"
            )
        platform_role = self._platform_role(u)
        grants: list[str] = []
        if platform_role in (PlatformRole.ADMIN, PlatformRole.ADMIN_USER):
            grants = self._grants(key)
        credential = self.credentials.get(key, {}).get("password") or u.get("password")
        deleted = convert.flag(u.get("is_deleted") or 0)
        email = str(u.get("email") or "").strip().lower()
        if not email:
            raise Refused("no email")
        return {
            "id": self.ids.of("users", key),
            "email": convert.text(email, 254, "email"),
            "name": convert.text(u.get("name"), 50, "name"),
            "mobile": convert.text(u.get("mobile"), 20, "mobile"),
            "designation": convert.text(u.get("designation"), 50, "designation"),
            "org_id": org_id,
            "role": role,
            "platform_role": platform_role,
            "staff_permissions": grants,
            "staff_permissions_updated_by": self._user(self.grants.get(key, {}).get("updated_by")),
            "status": AccountStatus.ACTIVE,
            "is_active": convert.flag(u.get("active") or 0),
            "is_deleted": deleted,
            "deleted_at": self._when(u.get("deleted_at")),
            "deleted_by": self._user(u.get("deleted_by")),
            "password": legacy_password(credential),
            "last_login": None,
            "created_at": self._when(u.get("created_at")),
            "updated_at": self._when(u.get("updated_at")),
        }

    def _platform_role(self, u: Row) -> str:
        if str(u.get("is_super_admin") or 0) == "1":
            return PlatformRole.SUPER_ADMIN
        role_id = convert.legacy_id(u.get("admin_role_id"))
        if role_id is None:
            return ""
        role = self.roles.get(str(role_id))
        if role is None:
            raise Refused(f"admin role {role_id} does not exist")
        key = role["role_key"]
        if key not in PlatformRole.values:
            raise Refused(f"admin role key {key!r}")
        return str(key)

    def _grants(self, user_key: str) -> list[str]:
        """Today's reader keeps the known strings of an array and treats anything else as none
        (AdminAccess.ts:14-20)."""
        stored = convert.json_value(self.grants.get(user_key, {}).get("permissions_json"))
        keys = (
            [k for k in stored if isinstance(k, str) and k in KNOWN]
            if isinstance(stored, list)
            else []
        )
        if "emission_factors.view" in keys:
            keys += [k for k in FACTOR_WRITES if k not in keys]
        return sorted(set(keys))

    # --- sites

    def _org_sites(self, key: str, org_id: UUID, reasons: list[str]) -> dict[str, UUID]:
        rows, out = [], {}
        for s in self.sites.values():
            if _org_key(s.get("org_id")) != key:
                continue
            made = self._guard(reasons, f"site {s['id']}", partial(self._site_row, s, org_id))
            if made is not None:
                rows.append(made)
                out[str(s["id"])] = made["id"]
        if not reasons:
            self.report.counts["sites"] += insert(Site, rows)
        return out

    def _site_row(self, s: Row, org_id: UUID) -> dict[str, Any]:
        status = SITE_STATUS.get(int(s.get("is_deleted") or 0))
        if status is None:
            raise Refused(f"is_deleted {s.get('is_deleted')!r}")
        country = convert.country_code(s.get("country"), self.names.countries)
        area = convert.number(s.get("facility_area_sqm"))
        return {
            "id": self.ids.of("sites", s["id"]),
            "org_id": org_id,
            "site_code": convert.text(s.get("site_code"), 25, "site code"),
            "name": convert.text(s.get("name"), 50, "name"),
            "address": convert.text(s.get("address"), 100, "address"),
            "landmark": convert.text(s.get("landmark"), 100, "landmark"),
            "country": country,
            "state": convert.state_code(s.get("state"), country, self.names.states),
            "city": convert.text(s.get("city"), 50, "city"),
            "zip_code": "" if s.get("zip_code") is None else str(s["zip_code"]),
            "type": s.get("type") or "",
            "about": s.get("about") or "",
            "facility_area_sqm": area,
            "status": status,
            "deleted_at": self._when(s.get("deleted_at")),
            "deleted_by": self._user(s.get("deleted_by")),
            "created_at": self._when(s.get("created_at")),
            "updated_at": self._when(s.get("updated_at")),
        }

    def _assignments(self, key: str, org_id: UUID, sites: dict[str, UUID]) -> None:
        """`users.site_ids` is comma text; only positive ids count, and `-1` means none
        (org-users/insert/route.tsx:113). An id of another org's site is dropped and listed."""
        rows = []
        for u in self.users.values():
            if _org_key(u.get("org_id")) != key or u.get("role") == "org_admin":
                continue
            user_id = self.ids.of("users", u["id"])
            for part in str(u.get("site_ids") or "").split(","):
                part = part.strip()
                if not part.isdigit() or int(part) <= 0:
                    continue
                site_id = sites.get(str(int(part)))
                if site_id is None:
                    self.report.note(
                        f"org {key}: user {u['id']} names site {part}, not of this org; dropped"
                    )
                    continue
                rows.append(
                    {
                        "id": self.ids.of("site_assignment", f"{u['id']}:{int(part)}"),
                        "org_id": org_id,
                        "user_id": user_id,
                        "site_id": site_id,
                        "created_at": self._when(u.get("created_at")),
                    }
                )
        self.report.counts["site assignments"] += insert(SiteAssignment, rows)

    # --- entries

    def _entries(
        self,
        key: str,
        org_id: UUID,
        defra: Iterator[Row],
        protocol: Iterator[Row],
        reasons: list[str],
    ) -> None:
        rows: list[dict[str, Any]] = []
        parents: list[tuple[UUID, int]] = []
        # A parent is looked up among this org's own rows: the export links some
        # children to another org's entry, and the parent link can't cross orgs.
        mine: dict[str, UUID] = {}
        for table, source in (("entries", defra), ("ghg_protocol_entries", protocol)):
            for r in source:
                code = str(r.get("ques_code") or "")
                if table == "entries" and code.startswith("C"):
                    self.report.note(
                        f"org {key}: entries row {r['id']} carries {code}; left out"
                        " (golden: emission 0, no scope)"
                    )
                    continue
                if convert.no_month(r.get("entry_month")):
                    self.report.note(
                        f"org {key}: {table} {r['id']} has entry month"
                        f" {r.get('entry_month')!r}; left out"
                    )
                    continue
                made = self._guard(
                    reasons,
                    f"{table} {r['id']}",
                    partial(self._entry_row, table, r, org_id),
                )
                if made is None:
                    continue
                rows.append(made)
                if table != "entries":
                    continue
                mine[str(r["id"])] = made["id"]
                parent = convert.legacy_id(r.get("entries_parent_id"))
                if parent is not None:
                    parents.append((made["id"], parent))
        if reasons:
            return
        self.report.counts["entries"] += insert(Entry, rows)
        for child, parent in parents:
            parent_id = mine.get(str(parent))
            if parent_id is None:
                self.report.note(
                    f"org {key}: entry parent {parent} is not among this org's imported entries;"
                    " link dropped"
                )
                continue
            Entry.objects.filter(pk=child).update(parent_id=parent_id)

    def _entry_row(self, table: str, r: Row, org_id: UUID) -> dict[str, Any]:
        protocol = table == "ghg_protocol_entries"
        code = str(r.get("ques_code") or "")
        if code not in (CATEGORIES if protocol else QUESTIONS):
            raise Refused(f"question {code!r}")
        site_key = convert.legacy_id(r.get("site_id"))
        site = self.sites.get(str(site_key))
        if site is None or _org_key(site.get("org_id")) != str(convert.legacy_id(r.get("org_id"))):
            raise Refused(f"site {site_key} is not of this org")
        info = convert.json_value(r.get("info"))
        if info is None:
            raise Refused("info is empty")
        emission = (
            convert.number(r.get("emission")) if protocol else convert.emission(r.get("emission"))
        )
        deleted = convert.flag(r.get("is_deleted") or 0)
        deleted_at = self._when(r.get("deleted_at"))
        if deleted and deleted_at is None:
            # Deleted without a time; the row still has to read as deleted.
            deleted_at = self._when(r.get("updated_at")) or self._when(r.get("created_at"))
            self.report.note(f"{table} {r['id']}: deleted with no deleted_at; took updated_at")
        factor = info.get("emissionFactor") if isinstance(info, dict) else None
        return {
            "id": self.ids.of(table, r["id"], self._when(r.get("created_at"))),
            "org_id": org_id,
            "site_id": self.ids.of("sites", site_key),
            "question_code": code,
            "scope": PROTOCOL_SCOPE if protocol else str(r.get("scope") or ""),
            "month": convert.month(r.get("entry_month")),
            "year": convert.year(r.get("entry_year")),
            "info": info,
            "emission": emission,
            "remark": r.get("remark"),
            "factor_value": factor
            if isinstance(factor, (int, Decimal)) and not isinstance(factor, bool)
            else None,
            "factor_source_key": _text_or_none(info, "emissionSource"),
            "factor_source_name": _text_or_none(info, "emissionSourceLabel"),
            "approval_status": r.get("approval_status") or "review",
            "approved_by": self._user(r.get("approved_by")),
            "approved_at": self._when(r.get("approved_at")),
            "approval_comment": r.get("approval_comment"),
            "file_key": r.get("file_url") or None,
            "created_by": self._user(r.get("created_by")),
            "updated_by": self._user(r.get("updated_by")),
            "created_at": self._when(r.get("created_at")),
            "updated_at": self._when(r.get("updated_at")),
            "deleted_by": self._user(r.get("deleted_by")),
            "deleted_at": deleted_at if deleted else None,
        }

    # --- site and org figures

    def _site_rows(
        self, key: str, org_id: UUID, sites: dict[str, UUID], reasons: list[str]
    ) -> None:
        overrides, metrics = [], []
        for r in self.x.rows("site_fuel_cv_overrides"):
            site = sites.get(str(r["site_id"]))
            if site is None:
                continue
            overrides.append(
                {
                    "id": self.ids.of(
                        "site_fuel_cv_overrides", r["id"], self._when(r.get("created_at"))
                    ),
                    "org_id": org_id,
                    "site_id": site,
                    "fuel_type_key": r["fuel_type_key"],
                    "unit": r["unit"],
                    "net_cv_value": convert.number(r["net_cv_value"]),
                    "gross_cv_value": convert.number(r.get("gross_cv_value")),
                    "created_by": self._user(r.get("created_by")),
                    "updated_by": self._user(r.get("updated_by")),
                    "created_at": self._when(r.get("created_at")),
                    "updated_at": self._when(r.get("updated_at")),
                }
            )
        for r in self.x.rows("site_operational_metrics"):
            site = sites.get(str(r["site_id"]))
            if site is None:
                continue
            deleted = convert.flag(r.get("is_deleted") or 0)
            metrics.append(
                {
                    "id": self.ids.of(
                        "site_operational_metrics", r["id"], self._when(r.get("created_at"))
                    ),
                    "org_id": org_id,
                    "site_id": site,
                    "reporting_year": r["reporting_year"],
                    "reporting_month": r["reporting_month"],
                    **{
                        k: convert.number(r.get(k))
                        for k in (
                            "revenue",
                            "turnover",
                            "ppp_adjusted_revenue",
                            "production_output",
                        )
                    },
                    "revenue_currency": r.get("revenue_currency"),
                    "employee_count": r.get("employee_count"),
                    "production_unit": r.get("production_unit"),
                    "verified": convert.flag(r.get("verified") or 0),
                    "verified_by": self._user(r.get("verified_by")),
                    "verified_at": self._when(r.get("verified_at")),
                    "created_by": self._user(r.get("created_by")),
                    "updated_by": self._user(r.get("updated_by")),
                    "created_at": self._when(r.get("created_at")),
                    "updated_at": self._when(r.get("updated_at")),
                    "deleted_at": (
                        self._when(r.get("deleted_at")) or self._when(r.get("updated_at"))
                    )
                    if deleted
                    else None,
                    "deleted_by": self._user(r.get("deleted_by")),
                }
            )
        self.report.counts["calorific values"] += insert(SiteFuelCvOverride, overrides)
        self.report.counts["site metrics"] += insert(SiteOperationalMetric, metrics)

    def _org_metrics(self, key: str, org_id: UUID, reasons: list[str]) -> None:
        rows = []
        for r in self.x.rows("org_intensity_metrics"):
            if str(r["org_id"]) != key:
                continue
            rows.append(
                {
                    "id": self.ids.of(
                        "org_intensity_metrics", r["id"], self._when(r.get("created_at"))
                    ),
                    "org_id": org_id,
                    "reporting_year": r["reporting_year"],
                    "reporting_month": r["reporting_month"],
                    **{
                        k: convert.number(r.get(k))
                        for k in (
                            "revenue",
                            "turnover",
                            "ppp_adjusted_revenue",
                            "facility_area_sqm",
                            "production_output",
                        )
                    },
                    "revenue_currency": r.get("revenue_currency"),
                    "employee_count": r.get("employee_count"),
                    "production_unit": r.get("production_unit"),
                    "created_at": self._when(r.get("created_at")),
                    "updated_at": self._when(r.get("updated_at")),
                }
            )
        self.report.counts["org metrics"] += insert(OrgIntensityMetric, rows)

    # --- inboxes

    def _user_inbox(self, key: str, org_id: UUID, reasons: list[str]) -> None:
        self._refresh_present()
        rows = []
        for r in self.x.rows("notifications"):
            if r["type"] in ADMIN_TYPES or _org_key(r.get("org_id")) != key:
                continue
            user = self._person(r.get("user_id"))
            if user is None:
                self.report.note(
                    f"notification {r['id']}: recipient {r.get('user_id')} unknown; left out"
                )
                continue
            rows.append(self._notification(r, user, org_id, None))
        self.report.counts["notifications"] += insert(Notification, rows)

    def _admin_inbox(self) -> None:
        rows = []
        for r in self.x.rows("notifications"):
            if r["type"] not in ADMIN_TYPES:
                continue
            user = self._person(r.get("user_id"))
            if user is None:
                self.report.note(
                    f"notification {r['id']}: recipient {r.get('user_id')} unknown; left out"
                )
                continue
            about = self._org_ref(r.get("org_id"))
            rows.append(self._notification(r, user, None, about))
        self.report.counts["notifications"] += insert(Notification, rows)

    def _notification(
        self, r: Row, user: UUID, org: UUID | None, about: UUID | None
    ) -> dict[str, Any]:
        data = convert.json_value(r.get("data_json"))
        return {
            "id": self.ids.of("notifications", r["id"], self._when(r.get("created_at"))),
            "user_id": user,
            "org_id": org,
            "about_org_id": about,
            "type": r["type"],
            "title": r["title"],
            "message": r["message"],
            # A bad value reads back as {} today (notificationRepository.ts:37-43).
            "data": data if isinstance(data, dict) else {},
            "dedupe_key": r.get("dedupe_key"),
            "read_at": self._when(r.get("read_at")),
            "created_at": self._when(r.get("created_at")),
        }

    # --- staff requests

    def _change_requests(self) -> None:
        """Decided requests are history. A waiting one holds today's ids in its payload, which an
        approve here would replay against new ids, so it must be decided before the freeze."""
        rows = []
        for r in self.x.rows("admin_change_requests"):
            if r["status"] in WAITING_CHANGES:
                self.report.note(
                    f"change request {r['id']} is still {r['status']};"
                    " decide it in the old app first"
                )
                continue
            requester = self._person(r.get("requester_id"))
            if requester is None:
                self.report.note(f"change request {r['id']}: requester unknown; left out")
                continue
            # Today's target types are the table names: organizations, sites, users.
            target_table = str(r.get("target_type") or "")
            rows.append(
                {
                    "id": self.ids.of(
                        "admin_change_requests", r["id"], self._when(r.get("created_at"))
                    ),
                    "requester_id": requester,
                    "change_type": r["change_type"],
                    "target_type": r.get("target_type") or "",
                    "target_id": self.ids.find(target_table, convert.legacy_id(r.get("target_id"))),
                    "org_id": self._org_ref(r.get("org_id")),
                    "summary": r["summary"],
                    "payload": convert.json_value(r.get("payload_json")),
                    "before": convert.json_value(r.get("before_json")),
                    "file": convert.json_value(r.get("file_json")),
                    "status": r["status"],
                    "decided_by_id": self._person(r.get("decided_by")),
                    "decided_at": self._when(r.get("decided_at")),
                    "decision_note": r.get("decision_note") or "",
                    "last_error": r.get("last_error") or "",
                    "created_at": self._when(r.get("created_at")),
                    "updated_at": self._when(r.get("updated_at")),
                }
            )
        self.report.counts["change requests"] += insert(ChangeRequest, rows)

    def _access_requests(self) -> None:
        rows = []
        for r in self.x.rows("admin_org_access_requests"):
            requester = self._person(r.get("requester_id"))
            org = self._org_ref(r.get("org_id"))
            if requester is None or org is None:
                self.report.note(f"access request {r['id']}: requester or org unknown; left out")
                continue
            if r["status"] not in AccessStatus.values or r["requested_hours"] not in ACCESS_HOURS:
                self.report.note(
                    f"access request {r['id']}: status {r['status']!r},"
                    f" {r['requested_hours']} hours; left out"
                )
                continue
            rows.append(
                {
                    "id": self.ids.of(
                        "admin_org_access_requests", r["id"], self._when(r.get("created_at"))
                    ),
                    "requester_id": requester,
                    "org_id": org,
                    "reason": r.get("reason") or "",
                    "requested_hours": r["requested_hours"],
                    "granted_hours": r.get("granted_hours"),
                    "expires_at": self._when(r.get("expires_at")),
                    "status": r["status"],
                    "decided_by_id": self._person(r.get("decided_by")),
                    "decided_at": self._when(r.get("decided_at")),
                    "decision_note": r.get("decision_note") or "",
                    "created_at": self._when(r.get("created_at")),
                    "updated_at": self._when(r.get("updated_at")),
                }
            )
        self.report.counts["access requests"] += insert(AccessRequest, rows)

    def _login_logs(self) -> None:
        def rows() -> Iterator[dict[str, Any]]:
            for r in self.x.rows("login_logs"):
                user = self._person(r.get("user_id"))
                if user is None:
                    continue
                check = convert.json_value(r.get("ip_check"))
                yield {
                    "id": self.ids.of("login_logs", r["id"], self._when(r.get("created_at"))),
                    "user_id": user,
                    "device": (r.get("device") or "")[:100],
                    "browser": (r.get("browser") or "")[:100],
                    "ip_address": (r.get("ip_address") or "")[:45],
                    "ip_check": check if check not in ("", None) else None,
                    "created_at": self._when(r.get("created_at")),
                }

        self.report.counts["sign-in log"] += insert(LoginLog, rows())

    # --- audit

    def _audit(self, org_id: UUID | None, source: Iterator[Row]) -> None:
        with scoped(self._scope(None, "platform")):
            windows = list(
                AuditArchive.objects.filter(org_id=org_id).values_list("window_start", "window_end")
            )
            # Rows already moved to a year archived here, checked once, not per row.
            moved = (
                set(ArchivedAuditLog.objects.filter(org_id=org_id).values_list("id", flat=True))
                if windows
                else set()
            )
        held, timeless, seen = 0, [], set()

        def rows() -> Iterator[dict[str, Any]]:
            nonlocal held
            for r in source:
                try:
                    row = self._audit_row(r, org_id)
                except Refused:
                    row = None
                if row is None or row["action_at"] is None:
                    timeless.append(r["id"])
                    continue
                # A stopped archive run today leaves a row both live and in its file.
                if row["id"] in seen:
                    continue
                seen.add(row["id"])
                # A year archived here holds its rows; one arriving now would be hidden by the
                # cutoff and kept by neither the file nor the archive table.
                when = row["action_at"]
                if any(s <= when < e for s, e in windows):
                    held += int(row["id"] not in moved)
                    continue
                yield row

        def existing(ids: list[Any]) -> set[Any]:
            with scoped(self._scope(None, "platform")):
                live = AuditLog.objects.filter(id__in=ids).values_list("id", flat=True)
                archived = ArchivedAuditLog.objects.filter(id__in=ids).values_list("id", flat=True)
                return set(live) | set(archived)

        with scoped(self._scope(org_id, "import")):
            self.report.counts["audit rows"] += insert(AuditLog, rows(), existing)
        who = f"org {org_id or 'platform'}"
        if held:
            self.report.note(
                f"{who}: {held} audit rows dated in a year already archived here, left out"
            )
        if timeless:
            self.report.note(f"{who}: audit rows with no readable time, left out: {timeless[:50]}")

    def _audit_row(self, r: Row, org_id: UUID | None) -> dict[str, Any]:
        object_type = str(r.get("object_type") or "")
        table = OBJECT_TABLES.get(object_type, object_type)
        object_key = convert.legacy_id(r.get("object_id"))
        actor = self._user(r.get("action_by"))
        changed = convert.json_value(r.get("changed_fields"))
        return {
            "id": self.ids.of("audit_logs", r["id"], self._when(r.get("action_at"))),
            "action": str(r.get("action") or "")[:60],
            "action_at": self._when(r.get("action_at")),
            "actor_id": actor,
            "actor_kind": "user" if actor else "system",
            "impersonated_by": self._user(r.get("impersonated_by")),
            "org_id": org_id,
            "request_id": str(r.get("request_id") or "")[:64],
            "actor_role": str(r.get("action_role") or "unknown")[:20],
            "actor_name": str(r.get("actor_name") or "")[:100],
            "actor_email": str(r.get("actor_email") or "")[:254],
            "ip_address": str(r.get("ip_address") or "")[:45],
            "user_agent": str(r.get("user_agent") or "")[:255],
            "module": str(r.get("module") or "")[:40],
            "object_type": object_type[:60],
            # A row of a table not imported yet is reserved here, so its module reuses the id.
            "object_id": None if object_key is None else self.ids.of(table, object_key),
            "site_id": self.ids.find("sites", convert.legacy_id(r.get("site_id"))),
            "ques_code": str(r.get("ques_code") or "")[:20],
            "period_start": convert.day(r.get("period_start")),
            "summary": str(r.get("summary") or "")[:500],
            "changed_fields": changed if isinstance(changed, list) else None,
            "old_data": convert.json_value(r.get("old_data")),
            "new_data": convert.json_value(r.get("new_data")),
            "source": str(r.get("source") or "web")[:20],
        }


def _same_email(users: dict[str, Row]) -> dict[str, str]:
    """Each client user whose org already has a lower id with the same email, to that lower id.
    Staff sharing an email still refuse the staff step."""
    first: dict[tuple[str, str], str] = {}
    merged: dict[str, str] = {}
    for key in sorted(users, key=int):
        org = _org_key(users[key].get("org_id"))
        email = str(users[key].get("email") or "").strip().lower()
        if not email or org == PLATFORM:
            continue
        owner = first.setdefault((org, email), key)
        if owner != key:
            merged[key] = owner
    return merged


def _outside(u: Row) -> bool:
    """A login with no org, no staff role and a role that only reaches the supplier portal or
    nothing at all (better-auth's default `user` from sign-up)."""
    return (
        _org_key(u.get("org_id")) == PLATFORM
        and str(u.get("role") or "").strip() in NOT_STAFF
        and str(u.get("is_super_admin") or 0) != "1"
        and convert.legacy_id(u.get("admin_role_id")) is None
    )


def _text_or_none(info: Any, key: str) -> str | None:
    value = info.get(key) if isinstance(info, dict) else None
    return value if isinstance(value, str) else None
