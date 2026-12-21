"""Which audit rows each screen shows (audit.md D2).

No org ever sees what staff did, in their own name or while logged in as one of its people.
Growlity Audit Logs is the clients' activity; Admin Logs is the staff's, and work done while
logged in as a client is for Super Admin only. Each function runs in the scope its screen
uses, after that screen's permission check: the staff list it reads is the scope's.
"""

from dataclasses import dataclass
from typing import Final, Literal
from uuid import UUID

from django.db.models import Q, QuerySet

from accounts.models import PlatformRole, User
from audit.models import ArchivedAuditLog, AuditLog, AuditRecord

ScreenKind = Literal["org", "growlity", "admin"]
# Rows today's org log never had: bookkeeping the rebuild audits because every save is audited,
# as ADR 0024 decides for inbox writes and upload bookkeeping. Growlity's screens show them.
HIDDEN_FROM_ORG: Final = Q(module="files", object_type="uploads") | Q(module="notifications")


@dataclass(frozen=True)
class Screen:
    kind: ScreenKind
    viewer_id: UUID
    # The org screen's own org; the platform screens' org comes from the filters.
    org_id: UUID | None = None
    super_admin: bool = False

    @property
    def platform(self) -> bool:
        return self.kind != "org"

    @property
    def not_found(self) -> str:
        return "Admin log not found" if self.kind == "admin" else "Audit log not found"


def _staff() -> QuerySet[User, UUID]:
    return User.objects.exclude(platform_role="").values_list("pk", flat=True)


def visible(screen: Screen) -> QuerySet[AuditLog]:
    return _visible(AuditLog.objects.all(), screen)


def visible_archived(screen: Screen) -> QuerySet[ArchivedAuditLog]:
    """Archived rows follow the same rules (audit.md, "Archive cutoff and paging")."""
    return _visible(ArchivedAuditLog.objects.all(), screen)


def _visible[M: AuditRecord](rows: QuerySet[M], screen: Screen) -> QuerySet[M]:
    if screen.kind == "org":
        # The role check catches staff rows even where the staff account isn't readable from
        # the org's scope, or no longer exists.
        return (
            rows.filter(org_id=screen.org_id, impersonated_by__isnull=True)
            .exclude(actor_role__in=PlatformRole.values)
            .exclude(actor_id__in=_staff())
            .exclude(HIDDEN_FROM_ORG)
        )
    if screen.kind == "growlity":
        return rows.exclude(actor_id__in=_staff()).exclude(impersonated_by__in=_staff())
    rows = rows.filter(Q(actor_id__in=_staff()) | Q(impersonated_by__in=_staff()))
    return rows if screen.super_admin else rows.filter(impersonated_by__isnull=True)
