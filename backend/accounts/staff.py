"""Platform staff permissions (auth-and-permissions.md, "Platform staff matrix")."""

from typing import Any

from accounts.models import AccountStatus, PlatformRole, PlatformRoleSetting, User

STAFF_PERMISSIONS: tuple[str, ...] = (
    "dashboard.view",
    "organizations.view",
    "organizations.create",
    "organizations.update",
    "organizations.delete",
    "organizations.context_switch",
    "users.view",
    "users.create",
    "users.update",
    "users.delete",
    "attachments.view",
    "resources.view",
    "audit_logs.view",
    "admin_logs.view",
    "materiality_assessment.view",
    "materiality_assessment.manage",
    "supplier_assessment.view",
    "supplier_assessment.manage",
    "emission_factors.view",
    "emission_factors.manage",
    "emission_factors.approve",
    "question_builder.view",
    "ai_settings.view",
    "duckdb_analytics.view",
    "role_management.view",
    "role_management.manage",
)
KNOWN = frozenset(STAFF_PERMISSIONS)

# The grants a new Admin or Admin User starts with; Super Admin holds every key, computed.
DEFAULT_GRANTS: dict[str, tuple[str, ...]] = {
    PlatformRole.ADMIN: (
        "dashboard.view",
        "organizations.view",
        "organizations.create",
        "organizations.update",
        "organizations.context_switch",
        "users.view",
        "users.create",
        "users.update",
        "audit_logs.view",
        "emission_factors.view",
        "emission_factors.manage",
        "emission_factors.approve",
        "question_builder.view",
    ),
    PlatformRole.ADMIN_USER: (
        "dashboard.view",
        "organizations.view",
        "organizations.update",
        "organizations.context_switch",
        "users.view",
    ),
}


def clean(stored: Any) -> frozenset[str]:
    """Only known keys count; a malformed list counts as empty."""
    if not isinstance(stored, list) or not all(isinstance(key, str) for key in stored):
        return frozenset()
    return frozenset(stored) & KNOWN


def grants_of(user: User) -> frozenset[str]:
    if user.platform_role == PlatformRole.SUPER_ADMIN:
        return KNOWN
    return clean(user.staff_permissions)


def holds_staff_context(user: User | None) -> bool:
    """Active, undeleted, with a recognised platform role that is switched on."""
    if user is None or not user.platform_role or user.platform_role not in PlatformRole.values:
        return False
    if user.is_deleted or not user.is_active or user.status != AccountStatus.ACTIVE:
        return False
    return PlatformRoleSetting.objects.filter(key=user.platform_role, is_active=True).exists()
