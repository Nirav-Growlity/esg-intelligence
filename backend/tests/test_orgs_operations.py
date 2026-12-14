"""Organization writes (organizations.md: create, update, delete, change measurement year)."""

from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import timedelta
from typing import Any

import pytest
from django.core import mail
from django.test import Client
from django.utils import timezone

from accounts.models import AccountStatus, User
from audit.models import AuditLog
from orgs import features
from orgs.models import FeatureAccess, Organization
from tenancy.scope import Scope, scoped
from tests.conftest import post_json
from tests.factories import make_org as factory_org
from tests.factories import make_user, org_scope

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
CREATE = "/api/v1/orgs/create"
UPDATE = "/api/v1/orgs/update"
DELETE = "/api/v1/orgs/delete"
MEASUREMENT = "/api/v1/orgs/change_measurement_year"
M6 = "Changes by staff other than Super Admin need approval, which arrives in M6."
ADMIN_GRANTS = [
    "organizations.view",
    "organizations.create",
    "organizations.update",
    "organizations.context_switch",
]


def make_org(**fields: Any) -> Organization:
    # Industry is required on save, so the orgs here start with one.
    return factory_org(**{"industry": "1010", **fields})


def super_admin() -> User:
    return make_user(None, role="", platform_role="super_admin")


def staff(*grants: str, role: str = "admin") -> User:
    return make_user(None, role="", platform_role=role, staff_permissions=list(grants))


def platform() -> AbstractContextManager[Scope]:
    return scoped(Scope(kind="platform"))


def errors(response: Any) -> dict[str, str]:
    return {e["field"]: e["message"] for e in response.json()["errors"]}


def create_body(**over: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "orgCode": "GRW001",
        "companyName": "Green Works",
        "address": "12 Riverside Road, Pune",
        "country": "IN",
        "state": "IN-MH",
        "city": "Pune",
        "zipCode": "411001",
        "website": "https://green.example",
        "sector": "C",
        "subSector": "10",
        "industry": "1010",
        "employee": "51-200",
        "about": "Packaging",
        "subscription": "premium",
        "expiryDate": "2027-12-31T00:00:00Z",
        "measurementYear": "Financial Year",
        "scope3Selection": "both",
        "adminName": "Asha Rao",
        "adminEmail": "Asha@Green.example",
        "adminMobile": "9876543210",
        "adminDesignation": "CFO",
    }
    return {**body, **over}


def update_body(org: Organization, **over: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "id": str(org.id),
        "orgCode": org.org_code,
        "companyName": org.company_name,
        "address": org.address,
        "country": org.country,
        "state": org.state,
        "city": org.city,
        "zipCode": org.zip_code,
        "website": org.website,
        "sector": org.sector,
        "subSector": org.sub_sector,
        "industry": org.industry,
        "employee": org.employee,
        "about": org.about,
        "expiryDate": org.expiry_date.isoformat(),
        "measurementYear": org.measurement_year,
        "scope3Selection": org.scope_3_selection,
    }
    return {**body, **over}


def reload(org: Organization) -> Organization:
    with platform():
        return Organization.objects.get(pk=org.pk)


@pytest.fixture
def sending(django_capture_on_commit_callbacks: Any) -> Callable[[], AbstractContextManager[Any]]:
    """Runs after-commit callbacks at the end of the block, so its mails reach the outbox."""
    return lambda: django_capture_on_commit_callbacks(execute=True)


# Create


def test_super_admin_creates_org_with_invited_admin(signed_in: SignIn, sending: Any) -> None:
    client = signed_in(super_admin())

    with sending():
        response = post_json(client, CREATE, create_body())

    assert response.status_code == 200, response.json()
    org_id = response.json()["result"]["id"]
    with platform():
        org = Organization.objects.get(pk=org_id)
        admin = User.objects.get(org_id=org_id)
        entry = AuditLog.objects.get(action="insert")
        rows = dict(FeatureAccess.objects.filter(org=org).values_list("feature_key", "state"))
    assert org.company_name == "Green Works"
    assert org.access == "all"
    assert (org.site_limit, org.user_limit) == (20, 20)
    assert org.scope_3_selection == "both"
    assert rows == features.plan_presets("premium", "both")
    assert admin.email == "asha@green.example"
    assert (admin.role, admin.status) == ("org_admin", AccountStatus.INVITED)
    assert (admin.name, admin.mobile, admin.designation) == ("Asha Rao", "9876543210", "CFO")
    assert not admin.has_usable_password()
    assert mail.outbox[-1].to == ["asha@green.example"]
    assert "/invitation/" in mail.outbox[-1].body
    assert entry.org_id == org.id
    assert entry.module == "organization"
    assert entry.object_type == "organizations"
    assert entry.summary == "Created organization Green Works"
    # The snapshot shows the limits that were saved, not the empty ones submitted (FIX).
    assert entry.new_data is not None
    assert (entry.new_data["site_limit"], entry.new_data["user_limit"]) == (20, 20)


@pytest.mark.parametrize(
    ("plan", "limit"), [("premium", 20), ("pro", 10), ("basic", 5), ("enterprise", None)]
)
def test_default_limits_follow_the_plan(signed_in: SignIn, plan: str, limit: int | None) -> None:
    client = signed_in(super_admin())

    response = post_json(client, CREATE, create_body(subscription=plan))

    org = reload(Organization(pk=response.json()["result"]["id"]))
    assert (org.site_limit, org.user_limit) == (limit, limit)


def test_given_limits_are_kept(signed_in: SignIn) -> None:
    client = signed_in(super_admin())

    response = post_json(client, CREATE, create_body(siteLimit=3, userLimit=7))

    org = reload(Organization(pk=response.json()["result"]["id"]))
    assert (org.site_limit, org.user_limit) == (3, 7)


def test_admin_with_create_grant_creates_directly(signed_in: SignIn) -> None:
    client = signed_in(staff(*ADMIN_GRANTS))

    response = post_json(client, CREATE, create_body())

    assert response.status_code == 200
    with platform():
        assert Organization.objects.filter(pk=response.json()["result"]["id"]).exists()


def test_custom_plan_takes_the_submitted_matrix(signed_in: SignIn) -> None:
    matrix = {**dict.fromkeys(features.KEYS, "enabled"), "ghg.scope3.protocol": "hidden"}
    client = signed_in(super_admin())

    response = post_json(client, CREATE, create_body(subscription="custom", featureAccess=matrix))

    assert response.status_code == 200, response.json()
    org = reload(Organization(pk=response.json()["result"]["id"]))
    with platform():
        rows = dict(FeatureAccess.objects.filter(org=org).values_list("feature_key", "state"))
    # Scope 3 follows the matrix, whatever was submitted.
    assert org.scope_3_selection == "defra"
    assert rows["ghg.scope3.protocol"] == "hidden"
    assert rows["supplier_assessment.text_translation"] == "enabled"


def test_other_plans_ignore_a_submitted_matrix(signed_in: SignIn) -> None:
    matrix = dict.fromkeys(features.KEYS, "hidden")
    client = signed_in(super_admin())

    response = post_json(client, CREATE, create_body(subscription="pro", featureAccess=matrix))

    org = reload(Organization(pk=response.json()["result"]["id"]))
    with platform():
        rows = dict(FeatureAccess.objects.filter(org=org).values_list("feature_key", "state"))
    assert rows == features.plan_presets("pro", "both")


@pytest.mark.parametrize(
    ("matrix", "message"),
    [
        (None, "Feature access must be configured"),
        ({"ghg": "enabled"}, "Feature access contains missing or invalid settings"),
        ("not a matrix", "Feature access must be an object"),
    ],
)
def test_custom_plan_needs_a_valid_matrix(signed_in: SignIn, matrix: Any, message: str) -> None:
    client = signed_in(super_admin())
    body = create_body(subscription="custom")
    if matrix is not None:
        body["featureAccess"] = matrix

    response = post_json(client, CREATE, body)

    assert response.status_code == 422
    assert response.json()["detail"] == message
    with platform():
        assert not Organization.objects.exists()


def test_admin_email_used_by_any_user_is_refused(signed_in: SignIn) -> None:
    make_user(make_org(), email="asha@green.example")
    client = signed_in(super_admin())

    response = post_json(client, CREATE, create_body(adminEmail="ASHA@green.example"))

    assert response.status_code == 409
    assert response.json()["detail"] == "A user with this email address already exists."
    with platform():
        assert not Organization.objects.filter(company_name="Green Works").exists()


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("orgCode", "", "Organization code is required"),
        ("orgCode", "ABCD", "Organization code must be at least 5 characters"),
        ("orgCode", "A" * 26, "Organization code must not exceed 25 characters"),
        ("companyName", "", "Company name is required"),
        ("companyName", "AB", "Company name must be at least 3 characters"),
        ("companyName", "A" * 51, "Company name must not exceed 50 characters"),
        ("address", "", "Address is required"),
        ("address", "Short", "Address must be at least 10 characters"),
        ("address", "A" * 101, "Address must not exceed 100 characters"),
        ("country", "", "Country is required"),
        ("country", "India", "Select a valid country"),
        ("state", "DE-BY", "Select a valid state"),
        ("city", "", "City is required"),
        ("city", "AB", "City must be at least 3 characters"),
        ("city", "A" * 51, "City must not exceed 50 characters"),
        ("zipCode", "", "Zip Code is required"),
        ("website", "", "Website is required"),
        ("website", "not a url", "Invalid website URL"),
        ("sector", "", "Sector is required"),
        ("subSector", "", "Sub Sector is required"),
        ("industry", "", "Industry is required"),
        ("employee", "", "Employees is required"),
        ("subscription", "", "Subscription is required"),
        ("siteLimit", 0, "Site limit must be at least 1"),
        ("userLimit", 0, "User limit must be at least 1"),
        ("expiryDate", "", "Expiry date is required"),
        ("expiryDate", "someday", "Invalid expiry date"),
        ("measurementYear", "", "Measurement year is required"),
        ("measurementYear", "Lunar Year", "Choose Calendar Year or Financial Year"),
        ("scope3Selection", "", "Scope 3 selection is required"),
        ("scope3Selection", "iso", "Please select a valid Scope 3 option"),
        ("adminName", "", "Admin name is required"),
        ("adminName", "AB", "Name must be at least 3 characters"),
        ("adminName", "A" * 51, "Name must not exceed 50 characters"),
        ("adminEmail", "", "Admin email is required"),
        ("adminEmail", "asha", "Invalid email address"),
        ("adminMobile", "", "Admin mobile is required"),
        ("adminMobile", "12345", "Mobile number must be 10 digits"),
        ("adminMobile", "12345678901", "Mobile number must be 10 digits"),
        ("adminDesignation", "", "Admin designation is required"),
        ("adminDesignation", "AB", "Designation must be at least 3 characters"),
        ("adminDesignation", "A" * 26, "Designation must not exceed 25 characters"),
    ],
)
def test_create_field_rules(signed_in: SignIn, field: str, value: Any, message: str) -> None:
    client = signed_in(super_admin())

    response = post_json(client, CREATE, create_body(**{field: value}))

    assert response.status_code == 422
    assert errors(response)[field] == message


def test_empty_limits_mean_the_plan_default(signed_in: SignIn) -> None:
    client = signed_in(super_admin())

    response = post_json(client, CREATE, create_body(subscription="pro", siteLimit=""))

    org = reload(Organization(pk=response.json()["result"]["id"]))
    assert org.site_limit == 10


def test_create_dry_run_saves_nothing(signed_in: SignIn) -> None:
    client = signed_in(super_admin())

    response = post_json(client, f"{CREATE}?dryRun=true", create_body())

    assert response.status_code == 200
    assert response.json()["result"] == {"id": None}
    with platform():
        assert not Organization.objects.exists()
        assert not User.objects.filter(email="asha@green.example").exists()


# Update


def test_super_admin_updates_profile_and_plan(signed_in: SignIn) -> None:
    org = make_org(company_name="Old Name", subscription="enterprise")
    client = signed_in(super_admin())

    response = post_json(
        client,
        UPDATE,
        update_body(org, companyName="New Name", subscription="basic", siteLimit=4, userLimit=""),
    )

    assert response.status_code == 200, response.json()
    org = reload(org)
    assert org.company_name == "New Name"
    assert org.subscription == "basic"
    assert (org.site_limit, org.user_limit) == (4, None)
    with platform():
        rows = dict(FeatureAccess.objects.filter(org=org).values_list("feature_key", "state"))
        entry = AuditLog.objects.get(action="update", object_type="organizations")
    assert rows == features.plan_presets("basic", "both")
    assert entry.org_id == org.id
    assert entry.summary == "Updated organization New Name · Company name, Subscription, Site limit"
    assert entry.old_data is not None
    assert entry.new_data is not None
    assert entry.old_data["company_name"] == "Old Name"
    assert entry.new_data["company_name"] == "New Name"


def test_staff_custom_update_saves_the_matrix_and_derives_scope3(signed_in: SignIn) -> None:
    org = make_org(subscription="custom")
    matrix = {**dict.fromkeys(features.KEYS, "enabled"), "ghg.scope3.defra": "hidden"}
    client = signed_in(super_admin())

    response = post_json(
        client, UPDATE, update_body(org, subscription="custom", featureAccess=matrix)
    )

    assert response.status_code == 200, response.json()
    assert reload(org).scope_3_selection == "ghg_protocol"
    with platform():
        assert FeatureAccess.objects.get(org=org, feature_key="ghg.scope3.defra").state == "hidden"


def test_a_feature_access_only_change_is_audited(signed_in: SignIn) -> None:
    org = make_org(subscription="custom")
    matrix = dict.fromkeys(features.KEYS, "enabled")
    client = signed_in(super_admin())
    post_json(client, UPDATE, update_body(org, subscription="custom", featureAccess=matrix))

    locked = {**matrix, "ghg.intensity": "locked"}
    response = post_json(
        client, UPDATE, update_body(org, subscription="custom", featureAccess=locked)
    )

    assert response.status_code == 200, response.json()
    with platform():
        entry = AuditLog.objects.get(
            object_type="feature_access", new_data__has_key="ghg.intensity"
        )
    assert entry.object_id == org.id
    assert entry.org_id == org.id
    assert entry.summary == f"Updated organization {org.company_name} · Feature access"
    assert entry.old_data == {"ghg.intensity": "enabled"}
    assert entry.new_data == {"ghg.intensity": "locked"}


def test_an_unchanged_feature_matrix_writes_no_feature_access_row(signed_in: SignIn) -> None:
    org = make_org(subscription="custom")
    matrix = dict.fromkeys(features.KEYS, "enabled")
    client = signed_in(super_admin())
    post_json(client, UPDATE, update_body(org, subscription="custom", featureAccess=matrix))
    with platform():
        first = AuditLog.objects.filter(object_type="feature_access").count()

    post_json(client, UPDATE, update_body(org, subscription="custom", featureAccess=matrix))

    with platform():
        assert AuditLog.objects.filter(object_type="feature_access").count() == first


@pytest.mark.parametrize(
    ("matrix", "message"),
    [
        (None, "Feature access must be configured."),
        ("{not json", "Feature access settings are invalid."),
        ({"ghg": "enabled"}, "Feature access contains missing or invalid settings"),
    ],
)
def test_staff_custom_update_needs_a_matrix(signed_in: SignIn, matrix: Any, message: str) -> None:
    org = make_org(subscription="custom")
    client = signed_in(super_admin())
    body = update_body(org, subscription="custom")
    if matrix is not None:
        body["featureAccess"] = matrix

    response = post_json(client, UPDATE, body)

    assert response.status_code == 422
    assert response.json()["detail"] == message


def test_matrix_given_as_json_text_is_accepted(signed_in: SignIn) -> None:
    import json

    org = make_org(subscription="custom")
    matrix = dict.fromkeys(features.KEYS, "enabled")
    client = signed_in(super_admin())

    response = post_json(
        client, UPDATE, update_body(org, subscription="custom", featureAccess=json.dumps(matrix))
    )

    assert response.status_code == 200, response.json()


def test_org_admin_updates_own_profile(signed_in: SignIn) -> None:
    org = make_org(company_name="Old Name")
    client = signed_in(make_user(org, role="org_admin"))

    response = post_json(client, UPDATE, update_body(org, companyName="Renamed Co"))

    assert response.status_code == 200, response.json()
    assert reload(org).company_name == "Renamed Co"
    with scoped(org_scope(org)):
        assert AuditLog.objects.get(action="update").summary == (
            "Updated organization Renamed Co · Company name"
        )


@pytest.mark.parametrize("role", ["owner", "manager"])
def test_owner_or_manager_updates_only_without_an_org_admin(signed_in: SignIn, role: str) -> None:
    alone = make_org()
    client = signed_in(make_user(alone, role=role))
    assert post_json(client, UPDATE, update_body(alone, about="Steel")).status_code == 200

    guarded = make_org()
    make_user(guarded, role="org_admin")
    client = signed_in(make_user(guarded, role=role))
    response = post_json(client, UPDATE, update_body(guarded, about="Steel"))
    assert response.status_code == 403
    assert response.json()["detail"] == "You are not authorized to update this organization."


def test_deleted_org_admin_does_not_count(signed_in: SignIn) -> None:
    org = make_org()
    make_user(org, role="org_admin", is_deleted=True)
    client = signed_in(make_user(org, role="owner"))

    assert post_json(client, UPDATE, update_body(org, about="Steel")).status_code == 200


def test_plain_user_cannot_update(signed_in: SignIn) -> None:
    org = make_org()
    client = signed_in(make_user(org, role="user"))

    response = post_json(client, UPDATE, update_body(org))

    assert response.status_code == 403
    assert response.json()["detail"] == "You are not authorized to update this organization."


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        ({"featureAccess": {}}, "You are not authorized to update organization feature access."),
        (
            {"subscription": "basic"},
            "You are not authorized to update organization administration settings.",
        ),
        (
            {"siteLimit": 9},
            "You are not authorized to update organization administration settings.",
        ),
        (
            {"userLimit": 9},
            "You are not authorized to update organization administration settings.",
        ),
        (
            {"makerCheckerEnabled": True},
            "You are not authorized to update organization administration settings.",
        ),
        (
            {"expiryDate": "2030-01-01T00:00:00Z"},
            "You are not authorized to change the organization expiry date.",
        ),
        (
            {"scope3Selection": "defra"},
            "You are not authorized to change the organization's Scope 3 selection.",
        ),
    ],
)
def test_org_users_cannot_change_staff_fields(
    signed_in: SignIn, extra: dict[str, Any], message: str
) -> None:
    org = make_org()
    client = signed_in(make_user(org, role="org_admin"))

    response = post_json(client, UPDATE, update_body(org, **extra))

    assert response.status_code == 403
    assert response.json()["detail"] == message


def test_org_user_admin_fields_are_staff_only(signed_in: SignIn) -> None:
    org = make_org()
    client = signed_in(make_user(org, role="org_admin"))
    body = update_body(
        org,
        adminName="Asha Rao",
        adminEmail="a@b.example",
        adminMobile="9876543210",
        adminDesignation="CFO",
        subscription="pro",
    )

    response = post_json(client, UPDATE, body)

    assert response.json()["detail"] == (
        "You are not authorized to update organization administration settings."
    )


def test_org_user_cannot_target_another_org(signed_in: SignIn) -> None:
    org, other = make_org(), make_org()
    client = signed_in(make_user(org, role="org_admin"))

    response = post_json(client, UPDATE, update_body(org, id=str(other.id)))

    assert response.status_code == 403
    assert response.json()["detail"] == "You are not authorized to update this organization."
    assert reload(other).company_name == other.company_name


def test_staff_need_an_org_id(signed_in: SignIn) -> None:
    org = make_org()
    client = signed_in(super_admin())
    body = update_body(org)
    del body["id"]

    response = post_json(client, UPDATE, body)

    assert response.status_code == 422
    assert response.json()["detail"] == "A valid organization ID is required."


def test_staff_org_id_must_match_the_target(signed_in: SignIn) -> None:
    org, other = make_org(), make_org()
    client = signed_in(super_admin())

    response = post_json(client, UPDATE, update_body(org, orgId=str(other.id)))

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "The organization context does not match the selected organization."
    )


def test_org_code_cannot_change(signed_in: SignIn) -> None:
    org = make_org()
    client = signed_in(super_admin())

    response = post_json(client, UPDATE, update_body(org, orgCode="OTHER1"))

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "The organization code does not match the selected organization."
    )


def test_update_of_deleted_org_is_not_found(signed_in: SignIn) -> None:
    org = make_org(is_deleted=True)
    client = signed_in(super_admin())

    response = post_json(client, UPDATE, update_body(org))

    assert response.status_code == 404
    assert response.json()["detail"] == "Organization not found."


def test_impersonated_session_cannot_update_even_for_super_admin(signed_in: SignIn) -> None:
    org = make_org()
    client = signed_in(make_user(org, role="org_admin"), as_staff=super_admin())

    response = post_json(client, UPDATE, update_body(org, about="Changed"))

    assert response.status_code == 403
    assert response.json()["detail"] == "You are not authorized to update this organization."


def test_maker_checker_needs_an_org_admin(signed_in: SignIn) -> None:
    org = make_org()
    client = signed_in(super_admin())

    response = post_json(client, UPDATE, update_body(org, makerCheckerEnabled=True))

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Add an org admin before turning on Maker-Checker: only an org admin can approve entries."
    )

    make_user(org, role="org_admin")
    response = post_json(client, UPDATE, update_body(org, makerCheckerEnabled=True))
    assert response.status_code == 200
    assert reload(org).maker_checker_enabled is True


def test_admin_details_create_an_invited_org_admin(signed_in: SignIn, sending: Any) -> None:
    org = make_org()
    client = signed_in(super_admin())
    body = update_body(
        org,
        adminName="Asha Rao",
        adminEmail="asha@green.example",
        adminMobile="9876543210",
        adminDesignation="CFO",
        subscription="enterprise",
        makerCheckerEnabled=True,
    )

    with sending():
        response = post_json(client, UPDATE, body)

    assert response.status_code == 200, response.json()
    with platform():
        admin = User.objects.get(email="asha@green.example")
    assert (admin.org_id, admin.role, admin.status) == (org.id, "org_admin", AccountStatus.INVITED)
    assert mail.outbox[-1].to == ["asha@green.example"]


def test_admin_details_update_the_existing_org_admin(signed_in: SignIn) -> None:
    org = make_org()
    existing = make_user(org, role="org_admin", name="Old Admin")
    client = signed_in(super_admin())
    body = update_body(
        org,
        adminName="New Admin",
        adminEmail="new@green.example",
        adminMobile="9876543210",
        adminDesignation="CEO",
        subscription="enterprise",
    )

    assert post_json(client, UPDATE, body).status_code == 200

    with platform():
        admin = User.objects.get(pk=existing.pk)
        assert User.objects.filter(org=org, role="org_admin").count() == 1
    assert (admin.name, admin.email, admin.designation) == ("New Admin", "new@green.example", "CEO")


def test_admin_details_with_a_taken_email_are_refused(signed_in: SignIn) -> None:
    org = make_org()
    make_user(make_org(), email="taken@green.example")
    client = signed_in(super_admin())
    body = update_body(
        org,
        adminName="Asha Rao",
        adminEmail="Taken@green.example",
        adminMobile="9876543210",
        adminDesignation="CFO",
        subscription="enterprise",
    )

    response = post_json(client, UPDATE, body)

    assert response.status_code == 409
    assert response.json()["detail"] == "A user with this email address already exists."


def test_admin_details_need_every_admin_field(signed_in: SignIn) -> None:
    org = make_org()
    client = signed_in(super_admin())

    response = post_json(client, UPDATE, update_body(org, adminName="Asha Rao"))

    assert response.status_code == 422
    assert errors(response) == {
        "adminEmail": "Admin email is required",
        "adminMobile": "Admin mobile is required",
        "adminDesignation": "Admin designation is required",
        "subscription": "Subscription is required",
    }


def test_non_super_admin_staff_update_waits_for_m6(signed_in: SignIn) -> None:
    org = make_org(company_name="Old Name")
    client = signed_in(staff(*ADMIN_GRANTS))

    response = post_json(client, UPDATE, update_body(org, companyName="New Name"))

    assert response.status_code == 403
    assert response.json()["detail"] == M6
    assert reload(org).company_name == "Old Name"


def test_unchanged_update_writes_no_audit_row(signed_in: SignIn) -> None:
    org = make_org()
    client = signed_in(make_user(org, role="org_admin"))

    response = post_json(client, UPDATE, update_body(org))

    assert response.status_code == 200
    with scoped(org_scope(org)):
        assert not AuditLog.objects.filter(action="update").exists()


# Delete


def test_super_admin_deletes_org_and_its_users(signed_in: SignIn) -> None:
    org = make_org(company_name="Doomed Co")
    member = make_user(org, email="member@doomed.example")
    member_client = Client(enforce_csrf_checks=True)
    with scoped(Scope(kind="auth")):
        member_client.force_login(member)
    actor = super_admin()
    client = signed_in(actor)

    response = post_json(client, DELETE, {"id": str(org.id), "orgCode": org.org_code})

    assert response.status_code == 200, response.json()
    org = reload(org)
    assert org.is_deleted is True
    assert org.deleted_by == actor.id
    assert org.deleted_at is not None
    with platform():
        gone = User.objects.get(pk=member.pk)
        entry = AuditLog.objects.get(action="delete")
    assert gone.email.endswith("member@doomed.example")
    assert len(gone.email) == len("member@doomed.example") + 5
    assert (gone.is_deleted, gone.is_active, gone.deleted_by) == (True, False, actor.id)
    # Their sessions end on their next request (accounts.principal.resolve).
    ended = member_client.get("/api/v1/accounts/session")
    assert (ended.status_code, ended.json()["reason"]) == (401, "user_deleted")
    assert entry.org_id == org.id
    assert entry.summary == "Deleted organization Doomed Co"
    assert entry.new_data is None
    assert entry.old_data is not None
    assert entry.old_data["company_name"] == "Doomed Co"


@pytest.mark.parametrize("mismatch", ["code", "deleted", "id"])
def test_delete_needs_matching_id_code_and_live_org(signed_in: SignIn, mismatch: str) -> None:
    org = make_org(is_deleted=mismatch == "deleted")
    member = make_user(org)
    client = signed_in(super_admin())
    body = {"id": str(org.id), "orgCode": org.org_code}
    if mismatch == "code":
        body["orgCode"] = "WRONG1"
    if mismatch == "id":
        body["id"] = str(make_org().id)

    response = post_json(client, DELETE, body)

    assert response.status_code == 404
    assert response.json()["detail"] == "Organization not found."
    with platform():
        assert User.objects.get(pk=member.pk).is_deleted is False


def test_staff_without_delete_grant_cannot_delete(signed_in: SignIn) -> None:
    org = make_org()
    client = signed_in(staff(*ADMIN_GRANTS))

    response = post_json(client, DELETE, {"id": str(org.id), "orgCode": org.org_code})

    assert response.status_code == 403
    assert response.json()["detail"] == "You do not have access to this action."


def test_non_super_admin_delete_waits_for_m6(signed_in: SignIn) -> None:
    org = make_org()
    client = signed_in(staff(*ADMIN_GRANTS, "organizations.delete"))

    response = post_json(client, DELETE, {"id": str(org.id), "orgCode": org.org_code})

    assert response.status_code == 403
    assert response.json()["detail"] == M6
    assert reload(org).is_deleted is False


# Measurement year


def test_org_admin_changes_measurement_year(signed_in: SignIn) -> None:
    org = make_org(company_name="Green Works", measurement_year="Financial Year")
    client = signed_in(make_user(org, role="org_admin"))

    response = post_json(client, MEASUREMENT, {"measurementYear": "Calendar Year"})

    assert response.status_code == 200
    assert response.json()["result"] == {"changed": True}
    assert reload(org).measurement_year == "Calendar Year"
    with scoped(org_scope(org)):
        entry = AuditLog.objects.get(action="update")
    assert entry.summary == "Updated organization Green Works · Measurement year"
    assert entry.old_data == {"measurement_year": "Financial Year"}
    assert entry.new_data == {"measurement_year": "Calendar Year"}


def test_same_measurement_year_is_unchanged(signed_in: SignIn) -> None:
    org = make_org(measurement_year="Financial Year")
    client = signed_in(make_user(org, role="org_admin"))

    response = post_json(client, MEASUREMENT, {"measurementYear": "Financial Year"})

    assert response.status_code == 200
    assert response.json()["result"] == {"changed": False}


def test_measurement_year_must_be_a_known_value(signed_in: SignIn) -> None:
    client = signed_in(make_user(make_org(), role="org_admin"))

    response = post_json(client, MEASUREMENT, {"measurementYear": "Lunar Year"})

    assert response.status_code == 422
    assert errors(response) == {"measurementYear": "Choose Calendar Year or Financial Year"}


@pytest.mark.parametrize("role", ["owner", "manager", "user"])
def test_only_org_admin_changes_measurement_year(signed_in: SignIn, role: str) -> None:
    client = signed_in(make_user(make_org(), role=role))

    response = post_json(client, MEASUREMENT, {"measurementYear": "Calendar Year"})

    assert response.status_code == 403
    assert response.json()["detail"] == "Only an org admin can change the measurement year"


def test_measurement_year_needs_an_org_without_ending_the_session(signed_in: SignIn) -> None:
    client = signed_in(super_admin())

    response = post_json(client, MEASUREMENT, {"measurementYear": "Calendar Year"})

    # 403, not the old 401: the app reads every 401 as a session that ended.
    assert response.status_code == 403
    assert client.get("/api/v1/accounts/session").status_code == 200


def test_expired_org_cannot_be_reached(signed_in: SignIn) -> None:
    org = make_org(expiry_date=timezone.now() - timedelta(days=1))
    client = signed_in(make_user(org, role="org_admin"))

    response = post_json(client, MEASUREMENT, {"measurementYear": "Calendar Year"})

    assert response.status_code == 401
