"""Test data. Each helper writes under the scope the row needs, as the app role would."""

import uuid
from collections.abc import Callable
from datetime import timedelta
from typing import Any

from allauth.account.models import EmailAddress
from django.db import models
from django.utils import timezone

from accounts.links import issue
from accounts.models import AccountStatus, OneTimeLink, OneTimeLinkPurpose, User
from audit.models import LoginLog
from audit.writer import record
from orgs.models import FeatureAccess, Organization
from sites.models import Site, SiteAssignment
from tenancy.scope import Scope, scoped

PASSWORD = "Sup3r-secret!"


def org_scope(org: Organization, user: User | None = None) -> Scope:
    return Scope(
        kind="org",
        org_id=org.id,
        user_id=user.id if user else None,
        actor_kind="user" if user else "system",
    )


def make_org(**fields: Any) -> Organization:
    org_id = uuid.uuid7()
    values: dict[str, Any] = {
        "id": org_id,
        "org_code": f"ORG{org_id.hex[-6:]}",
        "company_name": "Acme Industries",
        "address": "1 Industrial Estate, Pune",
        "country": "IN",
        "city": "Pune",
        "zip_code": "411001",
        "website": "https://acme.example",
        "sector": "C",
        "sub_sector": "10",
        "employee": "51-200",
        "subscription": "enterprise",
        "expiry_date": timezone.now() + timedelta(days=365),
        "measurement_year": "Financial Year",
        "scope_3_selection": "both",
        **fields,
    }
    with scoped(Scope(kind="org", org_id=org_id)):
        return Organization.objects.create(**values)


def make_user(
    org: Organization | None,
    *,
    role: str = "manager",
    platform_role: str = "",
    password: str | None = PASSWORD,
    status: str = AccountStatus.ACTIVE,
    **fields: Any,
) -> User:
    email = fields.pop("email", f"user-{uuid.uuid4().hex[:10]}@example.com")
    scope = org_scope(org) if org else Scope(kind="platform")
    with scoped(scope):
        user = User(
            email=email,
            org=org,
            role=role if org else "",
            platform_role=platform_role,
            status=status,
            name=fields.pop("name", "Test User"),
            **fields,
        )
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save()
    return user


def make_site(org: Organization, **fields: Any) -> Site:
    values: dict[str, Any] = {
        "site_code": f"S{uuid.uuid4().hex[:8].upper()}",
        "name": "Pune Plant",
        "address": "Plot 4, MIDC Chakan, Pune",
        "landmark": "Near the toll plaza",
        "country": "IN",
        "state": "IN-MH",
        "city": "Pune",
        "zip_code": "410501",
        "type": "Factory",
        **fields,
    }
    with scoped(org_scope(org)):
        return Site.objects.create(org=org, **values)


def assign_sites(user: User, *sites: Site) -> None:
    assert user.org is not None
    with scoped(org_scope(user.org)):
        for site in sites:
            SiteAssignment.objects.create(org=user.org, user=user, site=site)


def _feature(org: Organization) -> models.Model:
    return FeatureAccess.objects.create(org=org, feature_key="ghg", state="enabled")


def _user(org: Organization) -> models.Model:
    return make_user(org)


def _link(org: Organization) -> models.Model:
    user = make_user(org)
    issue(user, OneTimeLinkPurpose.INVITE)
    return OneTimeLink.objects.get(user=user)


def _email(org: Organization) -> models.Model:
    user = make_user(org)
    address: models.Model = EmailAddress.objects.create(
        user=user, email=user.email, verified=True, primary=True
    )
    return address


def _audit(org: Organization) -> models.Model:
    row = record(
        action="update",
        module="organization",
        object_type="organizations",
        object_id=org.id,
        summary="test",
        before={"a": 1},
        after={"a": 2},
    )
    assert row is not None
    return row


def _login_log(org: Organization) -> models.Model:
    return LoginLog.objects.create(user=make_user(org), browser="Chrome")


def _site(org: Organization) -> models.Model:
    return make_site(org)


def _assignment(org: Organization) -> models.Model:
    user, site = make_user(org), make_site(org)
    return SiteAssignment.objects.create(org=org, user=user, site=site)


# One row-maker per isolated model, run in the owning org's scope. The cross-org test fails on
# any isolated model missing here, so a new table can't skip the check.
ROW_IN_ORG: dict[str, Callable[[Organization], models.Model]] = {
    "orgs.featureaccess": _feature,
    "accounts.user": _user,
    "accounts.onetimelink": _link,
    "account.emailaddress": _email,
    "audit.auditlog": _audit,
    "audit.loginlog": _login_log,
    "sites.site": _site,
    "sites.siteassignment": _assignment,
}
