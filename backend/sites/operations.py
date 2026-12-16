"""Site writes (sites.md, "Operations"). Reads are in sites/api.py.

Org side: today the routes refuse only four staff role names, so any org member passes
(sites.md DECIDE; the FIX on shared user and site routes in _platform/auth-and-permissions.md).
Here the org admin creates, edits and deletes, or an owner or manager while the org has no
org admin, the same rule as editing the org profile.
Staff need their organizations.* grant and act in the named org; changes by staff other than
Super Admin wait for approval (approvals.holds), each held where today's route holds it.
"""

from dataclasses import dataclass
from typing import Annotated, Any
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.utils import timezone
from pydantic import AfterValidator, ConfigDict

from accounts.fields import invalid
from accounts.models import ClientRole
from approvals.holds import hold
from audit.writer import record
from core.schema import Schema
from geo.fields import CountryCode, StateCode
from ghg.operations import catch_up_unlocked_site, delete_site_entries
from operations.core import Context, Operation, OperationError
from operations.registry import register
from orgs.models import Organization
from orgs.operations import may_edit_own_org
from sites.access import reachable_sites
from sites.fields import (
    Address,
    City,
    FacilityArea,
    Landmark,
    SiteCode,
    SiteName,
    SiteType,
    ZipCode,
)
from sites.limits import live_count, site_limit
from sites.models import Site, SiteStatus
from tenancy.scope import current, scoped

UNAUTHORIZED = "Unauthorized"
SITE_NOT_FOUND = OperationError(404, "not_found", "Site not found")
ORG_NOT_FOUND = OperationError(404, "not_found", "Organization not found.")
# Lock and unlock answer 400 for a missing org, as today.
ORG_GONE = OperationError(400, "not_found", "Organization not found")
AT_LIMIT = OperationError(400, "site_limit", "Please upgrade to add more.")
# The ten fields an edit writes, and the before/after its audit row holds.
EDITED = (
    "name",
    "address",
    "landmark",
    "country",
    "state",
    "city",
    "zip_code",
    "type",
    "about",
    "facility_area_sqm",
)


@dataclass(frozen=True)
class Caller:
    org_id: UUID
    # Staff act in an org they don't belong to.
    staff: bool

    def scope(self) -> Any:
        return scoped(current().acting_in(self.org_id) if self.staff else current())


def site_caller(ctx: Context, grant: str, org_id: UUID | None) -> Caller:
    principal = ctx.signed_in()
    if principal.staff is not None:
        principal.require_staff(grant)
        if org_id is None:
            raise OperationError(400, "invalid_organization", "Invalid organization or site ID")
        return Caller(org_id=org_id, staff=True)
    user = principal.user
    if user.org_id is None or not may_edit_own_org(user):
        raise PermissionDenied(UNAUTHORIZED)
    if org_id is not None and org_id != user.org_id:
        raise PermissionDenied(UNAUTHORIZED)
    return Caller(org_id=user.org_id, staff=False)


def live_org(org_id: UUID, *, missing: OperationError = ORG_NOT_FOUND) -> Organization:
    """The org row, locked until the save ends, so two saves can't both pass the site limit."""
    org = (
        Organization.objects.select_for_update(no_key=True)
        .filter(pk=org_id, is_deleted=False)
        .first()
    )
    if org is None:
        raise missing
    return org


def values(site: Site, fields: tuple[str, ...] = EDITED) -> dict[str, Any]:
    return {field: getattr(site, field) for field in fields}


def audit_site(action: str, site: Site, summary: str, **changes: Any) -> None:
    record(
        action=action,
        module="organization",
        object_type="sites",
        object_id=site.pk,
        site_id=site.pk,
        summary=summary,
        **changes,
    )


class SiteForm(Schema):
    # A field the client leaves out is checked like an empty one, with its own message.
    model_config = ConfigDict(validate_default=True)

    site_code: SiteCode = None
    site_name: SiteName = None
    address: Address = None
    landmark: Landmark = None
    country: CountryCode = ""
    state: StateCode = ""
    city: City = None
    zip_code: ZipCode = None
    type: SiteType = None
    about: str = ""

    def site_fields(self) -> dict[str, str]:
        """The validated form as model fields; validation leaves no None behind."""
        return {
            "name": self.site_name or "",
            "address": self.address or "",
            "landmark": self.landmark or "",
            "country": self.country,
            "state": self.state,
            "city": self.city or "",
            "zip_code": self.zip_code or "",
            "type": self.type or "",
            "about": self.about,
        }


class SiteCreateIn(SiteForm):
    # Staff name the org; org users act in their own.
    org_id: UUID | None = None


class SiteUpdateIn(SiteForm):
    id: UUID
    facility_area_sqm: FacilityArea | None = None


class SiteDeleteIn(Schema):
    site_id: UUID
    # When given, they must match the site and its org, or nothing is deleted.
    site_code: str | None = None
    org_id: UUID | None = None
    org_code: str | None = None


class NewSite(Schema):
    # None for a dry run: the row it would create was rolled back.
    id: UUID | None


class Done(Schema):
    ok: bool = True


@register
class CreateSite(Operation[SiteCreateIn, NewSite]):
    """No site code uniqueness check, as today (sites.md, edge cases)."""

    name = "sites.create"
    input = SiteCreateIn
    output = NewSite
    may_hold = True

    def authorize(self, ctx: Context, data: SiteCreateIn) -> None:
        self.caller = site_caller(ctx, "organizations.create", data.org_id)

    def execute(self, ctx: Context, data: SiteCreateIn) -> NewSite:
        caller = self.caller
        with caller.scope():
            org = live_org(caller.org_id)
            limit = site_limit(org)
            # Checked before the approval hold, so a held request is refused at the limit too.
            if limit is not None and live_count(org.pk) >= limit:
                raise AT_LIMIT
            hold(ctx, "site.insert", data, org_id=org.pk)
            site = Site.objects.create(
                org=org, site_code=data.site_code or "", **data.site_fields()
            )
            audit_site(
                "create",
                site,
                f"Added site {site.name}",
                after=values(site, ("site_code", *EDITED[:-1])),
            )
        return NewSite(id=None if ctx.dry_run else site.pk)


@register
class UpdateSite(Operation[SiteUpdateIn, Done]):
    """The site code is required but never written, as today. The area is written from the
    body, so an edit that leaves it out clears it (sites.md, edge cases)."""

    name = "sites.update"
    input = SiteUpdateIn
    output = Done
    may_hold = True

    def authorize(self, ctx: Context, data: SiteUpdateIn) -> None:
        principal = ctx.signed_in()
        if principal.staff is not None:
            principal.require_staff("organizations.update")
        else:
            self.caller = site_caller(ctx, "organizations.update", None)

    def execute(self, ctx: Context, data: SiteUpdateIn) -> Done:
        if ctx.signed_in().staff is not None:
            # Staff edit a site of any org; the org is the site's.
            with scoped(current().platform()):
                found = Site.objects.filter(pk=data.id, status=SiteStatus.LIVE).first()
            if found is None:
                raise SITE_NOT_FOUND
            self.caller = Caller(org_id=found.org_id, staff=True)
        caller = self.caller
        with caller.scope():
            site = (
                Site.objects.select_for_update(no_key=True)
                .filter(pk=data.id, org_id=caller.org_id, status=SiteStatus.LIVE)
                .first()
            )
            if site is None:
                raise SITE_NOT_FOUND
            hold(ctx, "site.update", data, target_id=site.pk)
            before = values(site)
            for field, value in data.site_fields().items():
                setattr(site, field, value)
            site.facility_area_sqm = data.facility_area_sqm
            site.save(update_fields=[*EDITED, "updated_at"])
            after = values(site)
            audit_site("update", site, f"Updated site {site.name}", before=before, after=after)
        return Done()


@register
class DeleteSite(Operation[SiteDeleteIn, Done]):
    """Soft delete. As today the site need not be live: a locked site can be deleted, and a
    deleted one deleted again, which rewrites when and by whom (sites.md, edge cases).

    The site's undeleted GHG entries are soft-deleted with it. ESG submissions, snapshots and
    their cache are not part of the first release, so their counts stay 0.
    """

    name = "sites.delete"
    input = SiteDeleteIn
    output = Done
    may_hold = True

    def authorize(self, ctx: Context, data: SiteDeleteIn) -> None:
        self.caller = site_caller(ctx, "organizations.delete", data.org_id)

    def execute(self, ctx: Context, data: SiteDeleteIn) -> Done:
        # Before the site lookup, as today (site/delete/route.tsx:43): the hold finds a live or
        # locked site by id, else "Record not found".
        hold(ctx, "site.delete", data, target_id=data.site_id)
        caller = self.caller
        now = timezone.now()
        with caller.scope():
            org = Organization.objects.filter(pk=caller.org_id, is_deleted=False).first()
            if org is None or (data.org_code is not None and data.org_code != org.org_code):
                raise SITE_NOT_FOUND
            sites = Site.objects.select_for_update(no_key=True).filter(
                pk=data.site_id, org_id=org.pk
            )
            if data.site_code is not None:
                sites = sites.filter(site_code=data.site_code)
            site = sites.first()
            if site is None:
                raise SITE_NOT_FOUND
            site.status = SiteStatus.DELETED
            site.deleted_at = now
            site.deleted_by = ctx.signed_in().user.pk
            site.save(update_fields=["status", "deleted_at", "deleted_by", "updated_at"])
            entries = delete_site_entries(org.pk, site, ctx.signed_in().user.pk)
            audit_site(
                "delete",
                site,
                f"Deleted site {site.name} and its data",
                before={
                    **values(site, ("name", "site_code", "type", "city", "country")),
                    "_meta": {
                        "esg_dm_submissions_deleted": 0,
                        "ghg_entries_deleted": entries,
                        "snapshots_deleted": 0,
                    },
                },
            )
        return Done()


def _site_ids(value: list[UUID]) -> list[UUID]:
    if not value:
        raise invalid("Select at least one site to lock")
    # Duplicates are collapsed before any check, as today.
    return list(dict.fromkeys(value))


class LockIn(Schema):
    model_config = ConfigDict(validate_default=True)

    site_ids: Annotated[list[UUID], AfterValidator(_site_ids)] = []  # noqa: RUF012
    # Only the staff site list sends it; an org admin locks in their own org.
    org_id: UUID | None = None


class LockOut(Schema):
    locked: int


@register
class LockSites(Operation[LockIn, LockOut]):
    """Hides sites and their data from the org (sites.md, "Lock sites").

    The org admin may lock only down to the limit, never further, and never unlock; staff lock
    one site at a time, with no limit rule, so a staff lock can take an org below its limit.
    The org path follows today's arithmetic even where it reads oddly: with no limit it asks
    for "exactly 0 sites", and under the limit for a negative number.
    """

    name = "sites.lock"
    input = LockIn
    output = LockOut
    may_hold = True

    def authorize(self, ctx: Context, data: LockIn) -> None:
        principal = ctx.signed_in()
        # org_id means the staff path only for a caller with a staff context.
        self.staff = principal.staff if data.org_id is not None else None
        if self.staff is not None:
            principal.require_staff("organizations.update")
        elif principal.user.role != ClientRole.ORG_ADMIN or principal.user.org_id is None:
            raise PermissionDenied(UNAUTHORIZED)

    def execute(self, ctx: Context, data: LockIn) -> LockOut:
        staff = self.staff
        org_id = data.org_id if staff is not None else ctx.signed_in().user.org_id
        if org_id is None:
            raise OperationError(400, "invalid_organization", "Invalid organization")
        if staff is not None and len(data.site_ids) != 1:
            raise OperationError(400, "one_site", "Lock one site at a time")
        # Only the staff path holds; an org admin who also has a staff role locks their own
        # org's sites without approval (site/lock/route.tsx:32). Before the site lookup, so a
        # held lock of an already locked site is queued, as today.
        if staff is not None:
            hold(ctx, "site.lock", data, target_id=data.site_ids[0])
        scope = current().acting_in(org_id) if staff is not None else current()
        with scoped(scope):
            org = live_org(org_id, missing=ORG_GONE)
            # Row locks, so a delete committing meanwhile drops its site out of `live` instead
            # of the lock writing over it.
            live = list(
                Site.objects.select_for_update(no_key=True)
                .filter(org_id=org.pk, status=SiteStatus.LIVE)
                .order_by("pk")
            )
            chosen = [site for site in live if site.pk in data.site_ids]
            if len(chosen) != len(data.site_ids):
                raise OperationError(400, "not_found", "Site not found")
            if staff is None:
                limit = site_limit(org)
                if limit is None or len(live) - len(chosen) != limit:
                    needed = 0 if limit is None else len(live) - limit
                    plural = "" if needed == 1 else "s"
                    raise OperationError(
                        400, "lock_count", f"Select exactly {needed} site{plural} to lock"
                    )
            for site in chosen:
                site.status = SiteStatus.LOCKED
                site.save(update_fields=["status", "updated_at"])
                audit_site("lock", site, f"Locked site {site.name}")
        return LockOut(locked=len(chosen))


class UnlockIn(Schema):
    site_id: UUID
    org_id: UUID


@register
class UnlockSite(Operation[UnlockIn, Done]):
    """Staff only; the org must be under its limit (sites.md, "Unlock site").

    With maker-checker off, the site catches up as if it had been live when the switch was
    turned off: its rejected entries go and the rest are approved (maker-checker/setting.ts:51).
    """

    name = "sites.unlock"
    input = UnlockIn
    output = Done
    may_hold = True

    def authorize(self, ctx: Context, data: UnlockIn) -> None:
        principal = ctx.signed_in()
        if principal.staff is None:
            raise PermissionDenied(UNAUTHORIZED)
        principal.require_staff("organizations.update")

    def execute(self, ctx: Context, data: UnlockIn) -> Done:
        # Before the org and site lookups, as today (site/unlock/route.tsx:41).
        hold(ctx, "site.unlock", data, target_id=data.site_id)
        with scoped(current().acting_in(data.org_id)):
            org = live_org(data.org_id, missing=ORG_GONE)
            site = (
                Site.objects.select_for_update(no_key=True)
                .filter(pk=data.site_id, org_id=org.pk, status=SiteStatus.LOCKED)
                .first()
            )
            if site is None:
                raise OperationError(400, "not_found", "Locked site not found")
            limit = site_limit(org)
            if limit is not None and live_count(org.pk) >= limit:
                raise OperationError(
                    400,
                    "site_limit",
                    "Site limit reached. Raise the site limit before unlocking.",
                )
            site.status = SiteStatus.LIVE
            site.save(update_fields=["status", "updated_at"])
            audit_site("unlock", site, f"Unlocked site {site.name}")
            catch_up_unlocked_site(org, site, ctx.signed_in().user.pk)
        return Done()


class FacilityAreaIn(Schema):
    id: UUID
    facility_area_sqm: FacilityArea | None = None


@register
class SetFacilityArea(Operation[FacilityAreaIn, Done]):
    """Any user who reaches the live site, as today (sites.md DECIDE). Today's route writes no
    audit row; every write here does (AGENTS.md, "Audit")."""

    name = "sites.set_facility_area"
    input = FacilityAreaIn
    output = Done

    def authorize(self, ctx: Context, data: FacilityAreaIn) -> None:
        ctx.signed_in()

    def execute(self, ctx: Context, data: FacilityAreaIn) -> Done:
        user = ctx.signed_in().user
        site = reachable_sites(user).select_for_update(no_key=True).filter(pk=data.id).first()
        if user.org_id is None or site is None:
            raise SITE_NOT_FOUND
        before = values(site, ("facility_area_sqm",))
        site.facility_area_sqm = data.facility_area_sqm
        site.save(update_fields=["facility_area_sqm", "updated_at"])
        audit_site(
            "update",
            site,
            f"Updated site {site.name}",
            before=before,
            after=values(site, ("facility_area_sqm",)),
        )
        return Done()
