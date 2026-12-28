"""Who may call each factor operation and read (factors.md; ADR 0013).

A = allowed (200 on a dry run against the state set up here), D = denied (403), U = not signed
in (401). Staff need `emission_factors.view` for reads, `.manage` to start, edit, discard and
change CEA rows, and `.approve` to approve or publish a draft. Writes run as dry runs: the
check is the same and nothing is saved. A client org user and a login as session are never
staff, whatever the person's own role.
"""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.utils import timezone

from accounts.models import User
from accounts.staff import DEFAULT_GRANTS
from factors.models import FactorYearSet, YearSetStatus
from tests.conftest import post_json
from tests.factories import fy, make_org, make_set, make_user
from tests.test_desnz import flat, row

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]

CALLERS = (
    "anonymous",
    "super_admin",
    "admin",
    "admin_user",
    "view_only",
    "view_manage",
    "view_approve",
    "org_admin",
    "owner",
    "manager",
    "login_as_by_admin",
    "login_as_by_super_admin",
)

READ = "U A A D A A A D D D D D"
MANAGE = "U A A D D A D D D D D D"
APPROVE = "U A A D D D A D D D D D"

# Columns follow CALLERS. Admin and Admin User hold their default grants (Admin holds view,
# manage and approve; Admin User none of the factor keys).
MATRIX = {
    "GET catalog": READ,
    "GET overview": READ,
    "GET sets": READ,
    "GET rows": READ,
    "GET diff": READ,
    "GET cea": READ,
    "factors.start_draft": MANAGE,
    "factors.edit_draft": MANAGE,
    "factors.discard": MANAGE,
    "factors.cea_create": MANAGE,
    "factors.cea_update": MANAGE,
    "factors.cea_deactivate": MANAGE,
    "factors.import_workbook": MANAGE,
    "factors.approve": APPROVE,
    "factors.publish": APPROVE,
}
STATUS = {"A": 200, "D": 403, "U": 401}

YEAR = 2025
BUTANE = {"gaseous_fuels_butane": {"kwh_gross_cv": ("kWh (Gross CV)", {"defra": ("Defra", "0.2")})}}
# A row the mapping profile sends to Q1's butane in kWh (Gross CV).
WORKBOOK = flat([[*row("1_100_1000_6_1", 0.3)[:7], "kWh (Gross CV)", "kg CO2e", 0.3]])


@dataclass
class World:
    published: FactorYearSet
    draft: FactorYearSet
    cea_id: uuid.UUID


def staff(role: str = "admin", *grants: str) -> User:
    chosen = grants or DEFAULT_GRANTS.get(role, ())
    return make_user(None, role="", platform_role=role, staff_permissions=list(chosen))


def make_world(*, approved: bool) -> World:
    """Q1 2025 has a published revision and an open draft made by someone else; Q2 2025 has a
    published set and no draft, so a start has somewhere to begin."""
    maker = staff("admin", "emission_factors.view", "emission_factors.manage")
    published = make_set("Q1", YEAR, BUTANE)
    make_set("Q2", YEAR, BUTANE)
    draft = make_set("Q1", YEAR, BUTANE, status=YearSetStatus.DRAFT, revision=2)
    FactorYearSet.objects.filter(pk=draft.pk).update(
        base_set=published,
        contributors=[str(maker.pk)],
        approved_by=uuid.uuid4() if approved else None,
        approved_at=timezone.now() if approved else None,
    )
    draft.refresh_from_db()
    return World(published=published, draft=draft, cea_id=fy(2030, "0.6").pk)


def caller_client(name: str, api: Client, signed_in: SignIn) -> Client:
    if name == "anonymous":
        api.get("/api/v1/csrf")
        return api
    people: dict[str, Callable[[], User]] = {
        "super_admin": lambda: staff("super_admin"),
        "admin": lambda: staff("admin"),
        "admin_user": lambda: staff("admin_user"),
        "view_only": lambda: staff("admin", "emission_factors.view"),
        "view_manage": lambda: staff("admin", "emission_factors.view", "emission_factors.manage"),
        "view_approve": lambda: staff("admin", "emission_factors.view", "emission_factors.approve"),
    }
    if name in people:
        return signed_in(people[name]())
    org = make_org()
    if name == "org_admin":
        return signed_in(make_user(org, role="org_admin"))
    if name in ("owner", "manager"):
        return signed_in(make_user(org, role=name))
    # Login as lands on a client user; whoever started it, the session acts as the client only.
    impersonator = staff("admin" if name == "login_as_by_admin" else "super_admin")
    return signed_in(make_user(org, role="org_admin"), as_staff=impersonator)


def upload(client: Client, path: str) -> Any:
    token = client.cookies["csrftoken"].value if "csrftoken" in client.cookies else ""
    file = SimpleUploadedFile("desnz-2025.xlsx", WORKBOOK, content_type="application/vnd.ms-excel")
    return client.post(path, {"file": file}, HTTP_X_CSRFTOKEN=token)


def call(action: str, client: Client, world: World) -> Any:
    base = "/api/v1/factors"
    if action.startswith("GET "):
        reads: dict[str, tuple[str, dict[str, Any]]] = {
            "GET catalog": (f"{base}/catalog", {"method": "defra"}),
            "GET overview": (f"{base}/overview", {"method": "defra", "year": YEAR}),
            "GET sets": (
                f"{base}/sets",
                {"method": "defra", "questionCode": "Q1", "year": YEAR},
            ),
            "GET rows": (f"{base}/sets/{world.published.id}/rows", {}),
            "GET diff": (f"{base}/sets/{world.draft.id}/diff", {}),
            "GET cea": (f"{base}/cea", {}),
        }
        path, params = reads[action]
        return client.get(path, params)
    path = f"{base}/{action.removeprefix('factors.')}?dryRun=true"
    if action == "factors.import_workbook":
        return upload(client, path)
    draft = str(world.draft.id)
    bodies: dict[str, dict[str, Any]] = {
        "factors.start_draft": {"method": "defra", "questionCode": "Q2", "year": YEAR},
        "factors.edit_draft": {
            "draftId": draft,
            "changes": [
                {
                    "contextKey": "gaseous_fuels_butane",
                    "unitKey": "kwh_gross_cv",
                    "sourceKey": "defra",
                    "factor": "0.25",
                }
            ],
        },
        "factors.approve": {"draftId": draft},
        "factors.publish": {"draftId": draft},
        "factors.discard": {"draftId": draft},
        "factors.cea_create": {
            "periodKey": "FY2040-41",
            "factor": "0.7",
            "fromMonth": 4,
            "fromYear": 2040,
            "toMonth": 3,
            "toYear": 2041,
        },
        "factors.cea_update": {"id": str(world.cea_id), "factor": "0.7"},
        "factors.cea_deactivate": {"id": str(world.cea_id)},
    }
    return post_json(client, path, bodies[action])


def cases() -> list[Any]:
    return [
        pytest.param(action, caller, code, id=f"{action}-{caller}")
        for action, row_codes in MATRIX.items()
        for caller, code in zip(CALLERS, row_codes.split(), strict=True)
    ]


@pytest.mark.parametrize(("action", "caller", "code"), cases())
def test_matrix(api: Client, signed_in: SignIn, action: str, caller: str, code: str) -> None:
    world = make_world(approved=action == "factors.publish")
    client = caller_client(caller, api, signed_in)

    response = call(action, client, world)

    assert response.status_code == STATUS[code], response.content


# One person alone never publishes a set (ADR 0013), Super Admin included.


@pytest.mark.parametrize("role", ["super_admin", "admin"])
def test_whoever_started_a_draft_cannot_approve_or_publish_it(signed_in: SignIn, role: str) -> None:
    make_set("Q2", YEAR, BUTANE)
    starter, other = staff(role), staff("admin")
    client = signed_in(starter)
    started = post_json(
        client,
        "/api/v1/factors/start_draft",
        {"method": "defra", "questionCode": "Q2", "year": YEAR},
    )
    assert started.status_code == 200, started.content
    body = {"draftId": started.json()["result"]["id"]}

    approve = post_json(client, "/api/v1/factors/approve?dryRun=true", body)
    publish = post_json(client, "/api/v1/factors/publish?dryRun=true", body)

    assert approve.status_code == 403, approve.content
    assert "someone else must approve" in approve.json()["detail"]
    assert publish.status_code == 403, publish.content
    assert "someone else must publish" in publish.json()["detail"]

    # Someone else approves it for real; the starter still can't publish it.
    approved = post_json(signed_in(other), "/api/v1/factors/approve", body)
    assert approved.status_code == 200, approved.content
    again = post_json(signed_in(starter), "/api/v1/factors/publish?dryRun=true", body)
    assert again.status_code == 403, again.content


def test_editing_an_approved_draft_makes_the_editor_a_contributor(signed_in: SignIn) -> None:
    world = make_world(approved=True)
    editor = staff("super_admin")

    edited = post_json(
        signed_in(editor),
        "/api/v1/factors/edit_draft",
        {
            "draftId": str(world.draft.id),
            "changes": [
                {
                    "contextKey": "gaseous_fuels_butane",
                    "unitKey": "kwh_gross_cv",
                    "sourceKey": "defra",
                    "factor": "0.25",
                }
            ],
        },
    )

    assert edited.status_code == 200, edited.content
    blocked = post_json(
        signed_in(editor),
        "/api/v1/factors/approve?dryRun=true",
        {"draftId": str(world.draft.id)},
    )
    assert blocked.status_code == 403, blocked.content
