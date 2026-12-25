"""Test data. Each helper writes under the scope the row needs, as the app role would."""

import uuid
from collections.abc import Callable, Mapping
from datetime import timedelta
from decimal import Decimal
from typing import Any

from allauth.account.models import EmailAddress
from django.db import models
from django.utils import timezone

from accounts.links import issue
from accounts.models import AccountStatus, OneTimeLink, OneTimeLinkPurpose, User
from agents.models import AgentAccess, PendingAction
from assistant.models import Conversation, DailyUse, Message, SheetAnswer
from audit.models import LoginLog
from audit.writer import record
from documents.models import Document, DocumentLine
from factors.models import (
    DatasetStatus,
    DatedFactor,
    Factor,
    FactorDataset,
    FactorUnit,
    FactorYearSet,
    Method,
    Publisher,
    ValidityKind,
    YearSetStatus,
)
from files.models import Upload
from ghg.models import Entry
from intensity.models import OrgIntensityMetric, SiteOperationalMetric
from notifications.models import Notification
from orgs.models import FeatureAccess, Organization
from sites.models import Site, SiteAssignment, SiteFuelCvOverride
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
        "sector": "Manufacturing",
        "sub_sector": "Manufacture of food products",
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


def make_entry(org: Organization, site: Site | None = None, **fields: Any) -> Entry:
    """A saved Q2 entry (petrol, 40 litres at 2.1: calculation.md Q2 E1)."""
    site = site or make_site(org)
    values: dict[str, Any] = {
        "question_code": "Q2",
        "scope": "1",
        "month": 1,
        "year": 2025,
        "info": {
            "type": "petrol",
            "unit": "litres",
            "consumption": "40",
            "emissionFactor": Decimal("2.1"),
            "emissionSource": "defra_v_1_0",
            "emissionSourceLabel": "Defra v 1.0",
            "emissions": Decimal("0.084"),
            "unitLabel": "litres",
        },
        "emission": Decimal("0.084"),
        "approval_status": "approved",
        **fields,
    }
    with scoped(org_scope(org)):
        return Entry.objects.create(org=org, site=site, **values)


def _entry(org: Organization) -> models.Model:
    return make_entry(org)


def make_org_metric(org: Organization, **fields: Any) -> OrgIntensityMetric:
    values: dict[str, Any] = {"reporting_year": 2025, "reporting_month": 4, **fields}
    with scoped(org_scope(org)):
        return OrgIntensityMetric.objects.create(org=org, **values)


def make_site_metric(site: Site, **fields: Any) -> SiteOperationalMetric:
    values: dict[str, Any] = {"reporting_year": 2025, "reporting_month": 4, **fields}
    with scoped(Scope(kind="org", org_id=site.org_id)):
        return SiteOperationalMetric.objects.create(org_id=site.org_id, site=site, **values)


def make_cv_override(site: Site, **fields: Any) -> SiteFuelCvOverride:
    values: dict[str, Any] = {
        "fuel_type_key": "gaseous_fuels_natural_gas",
        "unit": "cubic_metres",
        "net_cv_value": Decimal("0.038"),
        **fields,
    }
    with scoped(Scope(kind="org", org_id=site.org_id)):
        return SiteFuelCvOverride.objects.create(org_id=site.org_id, site=site, **values)


def _org_metric(org: Organization) -> models.Model:
    return make_org_metric(org)


def _site_metric(org: Organization) -> models.Model:
    return make_site_metric(make_site(org))


def _cv_override(org: Organization) -> models.Model:
    return make_cv_override(make_site(org))


def _upload(org: Organization) -> models.Model:
    user = make_user(org)
    with scoped(org_scope(org)):
        return Upload.objects.create(
            org=org,
            user=user,
            key=f"attachments/{org.org_code}/S/assessment_2025_1/1_{uuid.uuid4().hex}.pdf",
            file_name="a.pdf",
            size=1,
            content_type="application/pdf",
        )


def _notification(org: Organization) -> models.Model:
    user = make_user(org)
    return Notification.objects.create(
        user=user, org=org, type="report.ready", title="Ready", message="Ready."
    )


def _agent_access(org: Organization) -> models.Model:
    return AgentAccess.objects.create(org=org, enabled=True)


def make_pending_action(
    org: Organization, user: User | None = None, **fields: Any
) -> PendingAction:
    values: dict[str, Any] = {
        "org": org,
        "operation": "ghg.create_entry",
        "input": {},
        "on_behalf_of": user or make_user(org),
        "agent_client_id": "https://agent.example/client.json",
        "agent_name": "Agent",
        "idempotency_key": uuid.uuid4().hex,
        "input_hash": "0" * 64,
        "expires_at": timezone.now() + timedelta(days=7),
        **fields,
    }
    return PendingAction.objects.create(**values)


def _document(org: Organization) -> Document:
    return Document.objects.create(
        org=org,
        user=make_user(org),
        key=f"documents/{org.org_code}/1_{uuid.uuid4().hex}.pdf",
        file_name="a.pdf",
        content_type="application/pdf",
    )


def _document_line(org: Organization) -> models.Model:
    return DocumentLine.objects.create(org=org, document=_document(org), position=0, read={})


def _daily_use(org: Organization) -> models.Model:
    return DailyUse.objects.create(org=org, day=timezone.localdate(), tokens=1)


def _sheet_answer(org: Organization) -> models.Model:
    return SheetAnswer.objects.create(
        org=org, question="Q1", field="type", text="hsd", value="Diesel"
    )


def _conversation(user: User) -> Conversation:
    assert user.org is not None
    return Conversation.objects.create(org=user.org, user=user, title="Electricity")


def _message(user: User) -> models.Model:
    assert user.org is not None
    return Message.objects.create(
        org=user.org, user=user, conversation=_conversation(user), role="user"
    )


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
    "ghg.entry": _entry,
    "intensity.orgintensitymetric": _org_metric,
    "intensity.siteoperationalmetric": _site_metric,
    "sites.sitefuelcvoverride": _cv_override,
    "files.upload": _upload,
    "notifications.notification": _notification,
    "agents.agentaccess": _agent_access,
    "agents.pendingaction": make_pending_action,
    "documents.document": _document,
    "documents.documentline": _document_line,
    "assistant.dailyuse": _daily_use,
    "assistant.sheetanswer": _sheet_answer,
}

# The same for `person` models, run as the person in their org's scope.
ROW_OF_PERSON: dict[str, Callable[[User], models.Model]] = {
    "assistant.conversation": _conversation,
    "assistant.message": _message,
}


# Isolated tables only the schema owner writes, in the archive scope: no app-role scope can make
# their rows, so `tests/test_audit_archiving.py` proves their isolation as the owner (RLS is
# forced on the owner too) instead of the cross-org tests here.
OWNER_WRITTEN: frozenset[str] = frozenset({"audit.auditarchive", "audit.archivedauditlog"})


# Factor year sets and CEA rows: platform-wide tables, so no scope is needed.
def _dataset() -> FactorDataset:
    return FactorDataset.objects.create(
        publisher=Publisher.LEGACY,
        edition="test",
        validity_kind=ValidityKind.OPEN,
        status=DatasetStatus.PUBLISHED,
    )


def make_set(
    question: str,
    year: int,
    factors: Mapping[str, Mapping[str, tuple[str, Mapping[str, tuple[str, str | None]]]]],
    *,
    method: str = Method.DEFRA,
    status: str = YearSetStatus.PUBLISHED,
    revision: int = 1,
) -> FactorYearSet:
    year_set = FactorYearSet.objects.create(
        method=method, question_code=question, year=year, revision=revision, status=status
    )
    dataset = _dataset()
    for c, (ctx, units) in enumerate(factors.items()):
        for u, (unit_key, (label, sources)) in enumerate(units.items()):
            unit = FactorUnit.objects.create(
                year_set=year_set,
                context_key=ctx,
                unit_key=unit_key,
                label=label,
                context_position=c,
                unit_position=u,
            )
            for p, (key, (name, value)) in enumerate(sources.items()):
                Factor.objects.create(
                    unit=unit,
                    source_key=key,
                    name=name,
                    position=p,
                    factor=None if value is None else Decimal(value),
                    dataset=dataset,
                )
    return year_set


def cea(
    period: str,
    value: str,
    start: tuple[int, int],
    end: tuple[int | None, int | None],
    *,
    question: str = "Q4",
    active: bool = True,
) -> DatedFactor:
    return DatedFactor.objects.create(
        dataset=_dataset(),
        question_code=question,
        context_key="country_india",
        unit_key="kwh",
        period_key=period,
        factor=Decimal(value),
        source_name="CEA - Central Electricity Authority",
        source_code="cea",
        from_year=start[0],
        from_month=start[1],
        to_year=end[0],
        to_month=end[1],
        active=active,
    )


def fy(start_year: int, value: str, **kwargs: Any) -> DatedFactor:
    """A financial year, April to March, as the seed rows are."""
    period = f"FY{start_year}-{str(start_year + 1)[2:]}"
    return cea(period, value, (start_year, 4), (start_year + 1, 3), **kwargs)
