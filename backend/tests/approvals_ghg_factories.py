"""Helpers the GHG approval and switch tests share."""

from typing import Any

from audit.models import AuditLog
from ghg.models import Entry
from orgs.models import Organization
from sites.models import Site
from tenancy.scope import scoped
from tests.factories import make_entry, org_scope


def protocol_entry(org: Organization, site: Site, **fields: Any) -> Entry:
    """A saved C1 row: GHG Protocol rows share the entry table with scope 3-ghg (ADR 0019)."""
    values: dict[str, Any] = {
        "question_code": "C1",
        "scope": "3-ghg",
        "info": {"methodology": "spend_based_method", "emissions": "1.5"},
        **fields,
    }
    return make_entry(org, site, **values)


def reload(org: Organization, entry: Entry) -> Entry:
    with scoped(org_scope(org)):
        return Entry.objects.get(pk=entry.pk)


def flag(org: Organization) -> bool:
    with scoped(org_scope(org)):
        return Organization.objects.get(pk=org.pk).maker_checker_enabled


def audit_rows(org: Organization, **filters: Any) -> list[AuditLog]:
    with scoped(org_scope(org)):
        return list(AuditLog.objects.filter(org_id=org.pk, **filters).order_by("action_at", "id"))
