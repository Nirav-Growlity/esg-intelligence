"""Agent access tokens on the REST API: which routes take them, who they act for, and that no
token reaches a save."""

from collections.abc import Callable
from typing import Any

import pytest
from django.core.exceptions import PermissionDenied
from django.test import Client

from accounts.models import User
from accounts.principal import Principal
from agents.auth import AgentTokenAuth
from config.api import api
from operations.core import Actor, Context, run_operation
from operations.registry import registered_operations
from orgs.models import Organization
from tenancy.scope import Scope, scoped
from tests.agent_factories import MCP, agent_token, allow_agents, bearer
from tests.factories import make_org, make_site, make_user
from tests.test_entries_operations import YEAR

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]

# The only routes an agent token opens. Anything else (signed file links, reports, uploads,
# exports) stays session-only.
AGENT_ROUTES = {
    "sites_list",
    "ghg_scope_questions",
    "ghg_entries",
    "ghg_form_config",
    "ghg_form_validate",
}


@pytest.fixture
def org() -> Organization:
    org = make_org()
    allow_agents(org)
    return org


@pytest.fixture
def admin(org: Organization) -> User:
    return make_user(org, role="org_admin")


def get(path: str, token: str, **extra: Any) -> Any:
    return Client(enforce_csrf_checks=True).get(path, **bearer(token), **extra)


def _operations(router: Any) -> Any:
    for path_view in router.path_operations.values():
        yield from path_view.operations
    for child in router._routers:
        yield from _operations(child[1])


def test_only_the_listed_routes_take_agent_tokens() -> None:
    taking = {
        operation.operation_id
        for _prefix, router in api._routers
        for operation in _operations(router)
        if any(isinstance(a, AgentTokenAuth) for a in operation.auth_callbacks)
    }

    assert taking == AGENT_ROUTES


def test_only_the_proposal_saves_for_an_agent() -> None:
    assert {op.name for op in registered_operations() if op.agent_may_save} == {"agents.propose"}


def test_proposable_operations_are_plain_entry_writes() -> None:
    proposable = [op for op in registered_operations() if op.agent_proposable]

    assert {op.name for op in proposable} == {
        "ghg.create_entry",
        "ghg.update_entry",
        "ghg.delete_entry",
        "ghg.skip_entry",
    }
    for op in proposable:
        assert op.auth == "session"
        assert not op.changes_session()
        assert not op.may_hold
        assert op.form_file is None
        assert not getattr(op, "upload", False)


def test_a_token_reads_the_persons_sites(org: Organization, admin: User) -> None:
    make_site(org)

    response = get("/api/v1/sites/list", agent_token(admin))

    assert response.status_code == 200, response.content
    assert len(response.json()["items"]) == 1


def test_a_token_validates_a_form_without_csrf(org: Organization, admin: User) -> None:
    from tests.test_forms_api import publish

    publish("Q2", YEAR, {"petrol": {"litres": ("litres", {"defra": ("DEFRA", "2.1")})}})

    response = Client(enforce_csrf_checks=True).post(
        "/api/v1/ghg/forms/defra/Q2/validate",
        {"year": YEAR, "values": {"type": "petrol", "unit": "litres", "consumption": 4}},
        content_type="application/json",
        **bearer(agent_token(admin)),
    )

    assert response.status_code == 200, response.content


@pytest.mark.parametrize(
    "case",
    ["mcp_only", "expired", "no_read_scope", "unknown"],
)
def test_bad_tokens_are_refused(org: Organization, admin: User, case: str) -> None:
    from datetime import timedelta

    makers: dict[str, Callable[[], str]] = {
        "mcp_only": lambda: agent_token(admin, resources=[MCP]),
        "expired": lambda: agent_token(admin, expires_in=timedelta(seconds=-1)),
        "no_read_scope": lambda: agent_token(admin, scopes=["ghg:propose"]),
        "unknown": lambda: "not-a-token",
    }
    token = makers[case]()

    response = get("/api/v1/sites/list", token)

    assert response.status_code in (401, 403)


def test_switched_off_org_refuses_tokens(org: Organization, admin: User) -> None:
    token = agent_token(admin)
    allow_agents(org, enabled=False)

    response = get("/api/v1/sites/list", token)

    assert response.status_code == 403
    assert response.json()["type"] == "agents_off"


def test_a_staff_token_is_refused() -> None:
    staff = make_user(None, role="", platform_role="super_admin")

    response = get("/api/v1/sites/list", agent_token(staff))

    assert response.status_code == 403


def test_a_deleted_person_token_is_refused(org: Organization, admin: User) -> None:
    token = agent_token(admin)
    with scoped(Scope(kind="auth")):
        User.objects.filter(pk=admin.pk).update(is_deleted=True)

    assert get("/api/v1/sites/list", token).status_code == 401


def test_a_password_change_ends_the_token(org: Organization, admin: User) -> None:
    token = agent_token(admin)
    with scoped(Scope(kind="auth")):
        admin.set_password("An0ther-secret!")
        admin.save(update_fields=["password"])

    assert get("/api/v1/sites/list", token).status_code == 401


def test_a_bad_token_never_falls_back_to_the_session(
    org: Organization, admin: User, signed_in: SignIn
) -> None:
    client = signed_in(admin)

    response = client.get("/api/v1/sites/list", **bearer("not-a-token"))

    assert response.status_code == 401


def test_no_operation_route_saves_for_a_token(org: Organization, admin: User) -> None:
    token = agent_token(admin)
    client = Client(enforce_csrf_checks=True)
    for op in registered_operations():
        module, action = op.name.split(".", 1)
        response = client.post(
            f"/api/v1/{module}/{action}", {}, content_type="application/json", **bearer(token)
        )
        assert response.status_code in (401, 403, 405, 411, 422), op.name


def test_the_runner_refuses_every_save_in_an_agent_scope(org: Organization, admin: User) -> None:
    """The guard the routes rely on: whatever the entry point, a save under a token's scope
    is refused before the operation's own permission check, except storing a proposal."""
    scope = Scope(
        kind="org",
        org_id=org.pk,
        user_id=admin.pk,
        actor_kind="agent",
        agent_client_id="https://agent.example/client.json",
    )
    principal = Principal(user=admin, staff=None)
    for op in registered_operations():
        if op.name == "agents.propose":
            continue
        ctx = Context(
            actor=Actor(kind="user", user_id=admin.pk), dry_run=False, principal=principal
        )
        with scoped(scope), pytest.raises(PermissionDenied, match="Agents can only preview"):
            run_operation(op(), ctx, op.input.model_construct())
