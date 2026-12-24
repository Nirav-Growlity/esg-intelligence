"""Tenant isolation, run as the app role (AGENTS.md non-negotiable; build-plan M1 "done when").

Every isolated table gets a row in org A; from org B, and from no scope at all, that row can't
be read or changed. `_base_manager` skips the org-scoped managers, so these checks prove the
row-level security policies on their own.
"""

import json
from dataclasses import replace
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.apps import apps
from django.db import DatabaseError, IntegrityError, connection, models, transaction

from assistant.models import Conversation, Message
from orgs.models import Organization
from tenancy.kinds import all_models, kind_of
from tenancy.scope import Scope, scoped
from tests.approvals_requests_factories import ROW_ON_PLATFORM
from tests.factories import (
    OWNER_WRITTEN,
    ROW_IN_ORG,
    ROW_OF_PERSON,
    make_org,
    make_user,
    org_scope,
)

pytestmark = pytest.mark.django_db

ISOLATED_KINDS = {"org", "identity"}
# Platform rows may name an org (a change request, an access grant), but no org reads them.
ORG_KINDS = {"org", "identity", "person", "tenant", "platform"}


def _row_visible(model: type[models.Model], pk: object) -> bool:
    return model._base_manager.filter(pk=pk).exists()


def _touch(model: type[models.Model], pk: Any) -> int:
    """UPDATE the row in place through raw SQL; returns how many rows Postgres let it reach."""
    table = connection.ops.quote_name(model._meta.db_table)
    pk_column = model._meta.pk.column if model._meta.pk else None
    assert pk_column is not None
    column = connection.ops.quote_name(pk_column)
    with transaction.atomic(), connection.cursor() as cursor:
        sql = f"UPDATE {table} SET {column} = {column} WHERE {column} = %s"  # noqa: S608
        cursor.execute(sql, [pk])
        return int(cursor.rowcount)


def _quoted(model: type[models.Model]) -> tuple[str, str]:
    pk_column = model._meta.pk.column if model._meta.pk else None
    assert pk_column is not None
    return connection.ops.quote_name(model._meta.db_table), connection.ops.quote_name(pk_column)


def _as_json(model: type[models.Model], pk: Any) -> str:
    table, column = _quoted(model)
    with connection.cursor() as cursor:
        cursor.execute(f"SELECT row_to_json(t)::text FROM {table} t WHERE {column} = %s", [pk])  # noqa: S608
        return str(cursor.fetchone()[0])


def _reinsert(model: type[models.Model], row: str) -> None:
    """INSERT an exact copy. Postgres checks the RLS policy before the primary key, so a refused
    insert fails on the policy and an allowed one on the duplicate key."""
    table, _ = _quoted(model)
    with transaction.atomic(), connection.cursor() as cursor:
        sql = f"INSERT INTO {table} SELECT (json_populate_record(NULL::{table}, %s::json)).*"
        cursor.execute(sql, [row])


def _delete(model: type[models.Model], pk: Any) -> int:
    table, column = _quoted(model)
    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute(f"DELETE FROM {table} WHERE {column} = %s", [pk])  # noqa: S608
        return int(cursor.rowcount)


def test_tests_run_as_the_app_role_which_cannot_bypass_row_security() -> None:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT current_user, rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user"
        )
        assert cursor.fetchone() == ("esg_app", False, False)


def test_every_model_with_an_org_column_is_isolated() -> None:
    def has_org(model: type[models.Model]) -> bool:
        return any(
            field.column == "org_id"
            or getattr(field.related_model, "__name__", "") == "Organization"
            for field in model._meta.concrete_fields
        )

    loose = sorted(
        m._meta.label_lower for m in all_models() if has_org(m) and kind_of(m) not in ORG_KINDS
    )

    assert loose == []


def test_every_model_declares_its_tenancy() -> None:
    undeclared = sorted(m._meta.label_lower for m in all_models() if kind_of(m) is None)

    assert undeclared == []


def test_every_isolated_model_has_a_row_maker() -> None:
    isolated = {m._meta.label_lower for m in all_models() if kind_of(m) in ISOLATED_KINDS}

    assert isolated == set(ROW_IN_ORG) | OWNER_WRITTEN


@pytest.mark.parametrize("label", sorted(ROW_IN_ORG))
def test_another_org_cannot_read_the_row(label: str) -> None:
    model = apps.get_model(label)
    mine, theirs = make_org(), make_org()
    with scoped(org_scope(mine)):
        row = ROW_IN_ORG[label](mine)
        assert _row_visible(model, row.pk)

    with scoped(org_scope(theirs)):
        assert not _row_visible(model, row.pk)
        assert not model._default_manager.filter(pk=row.pk).exists()
    with scoped(Scope()):
        assert not _row_visible(model, row.pk)


@pytest.mark.parametrize("label", sorted(ROW_IN_ORG))
def test_another_org_cannot_change_the_row(label: str) -> None:
    model = apps.get_model(label)
    mine, theirs = make_org(), make_org()
    with scoped(org_scope(mine)):
        row = ROW_IN_ORG[label](mine)

    with scoped(org_scope(theirs)):
        if getattr(model, "append_only", False):
            with pytest.raises(DatabaseError, match="permission denied"):
                _touch(model, row.pk)
        else:
            assert _touch(model, row.pk) == 0


@pytest.mark.parametrize("label", sorted(ROW_IN_ORG))
def test_another_org_cannot_insert_a_row_into_it(label: str) -> None:
    model = apps.get_model(label)
    mine, theirs = make_org(), make_org()
    with scoped(org_scope(mine)):
        row = _as_json(model, ROW_IN_ORG[label](mine).pk)
        # The control: in its own org the copy passes the policy and stops at the key.
        with pytest.raises(IntegrityError):
            _reinsert(model, row)

    # A fresh key, so only the policy (or an org-pinning trigger) decides what happens.
    copy = json.loads(row)
    pk_name = model._meta.pk.column if model._meta.pk else ""
    fresh = uuid4() if isinstance(copy[pk_name], str) else copy[pk_name] + 10**9
    copy[pk_name] = str(fresh) if isinstance(fresh, UUID) else fresh
    refusal = ""
    with scoped(org_scope(theirs)):
        try:
            _reinsert(model, json.dumps(copy))
        except IntegrityError:
            pytest.fail("the copy reached a constraint, so the policy let it through")
        except DatabaseError as refused:
            refusal = str(refused)
    assert not refusal or "row-level security" in refusal or "permission denied" in refusal
    # Where a trigger pins the row to the writer's org, the copy landed in theirs, not mine.
    with scoped(org_scope(mine)):
        assert not _row_visible(model, fresh)


@pytest.mark.parametrize("label", sorted(ROW_IN_ORG))
def test_another_org_cannot_delete_the_row(label: str) -> None:
    model = apps.get_model(label)
    mine, theirs = make_org(), make_org()
    with scoped(org_scope(mine)):
        row = ROW_IN_ORG[label](mine)

    with scoped(org_scope(theirs)):
        if getattr(model, "append_only", False):
            with pytest.raises(DatabaseError, match="permission denied"):
                _delete(model, row.pk)
        else:
            assert _delete(model, row.pk) == 0
    with scoped(org_scope(mine)):
        assert _row_visible(model, row.pk)


def test_another_org_cannot_read_or_change_the_organization() -> None:
    mine, theirs = make_org(), make_org()

    with scoped(org_scope(theirs)):
        assert not _row_visible(Organization, mine.pk)
        assert not Organization.objects.filter(pk=mine.pk).exists()
        assert _touch(Organization, mine.pk) == 0
    with scoped(Scope()):
        assert not _row_visible(Organization, mine.pk)


def test_platform_scope_reads_every_org_but_writes_none() -> None:
    mine = make_org()

    with scoped(Scope(kind="platform")):
        assert _row_visible(Organization, mine.pk)
        assert _touch(Organization, mine.pk) == 0


def test_no_scope_cannot_insert_into_an_org() -> None:
    org = make_org()

    with scoped(Scope()), pytest.raises(DatabaseError), transaction.atomic():
        ROW_IN_ORG["orgs.featureaccess"](org)


# Platform rows: staff-only. Not even the org a row names may read or change it, and only the
# auth scope's own rows are readable there (the edit-access grant check, accounts.principal).


def test_every_platform_model_has_a_row_maker() -> None:
    platform = {m._meta.label_lower for m in all_models() if kind_of(m) == "platform"}

    assert platform == set(ROW_ON_PLATFORM)


def _platform_row(label: str) -> tuple[type[models.Model], Organization, models.Model]:
    org = make_org()
    return apps.get_model(label), org, ROW_ON_PLATFORM[label](org)


@pytest.mark.parametrize("label", sorted(ROW_ON_PLATFORM))
def test_platform_rows_are_hidden_from_every_org_and_from_no_scope(label: str) -> None:
    model, org, row = _platform_row(label)

    with scoped(Scope(kind="platform")):
        assert _row_visible(model, row.pk)
    for scope in (org_scope(org), org_scope(make_org()), Scope()):
        with scoped(scope):
            assert not _row_visible(model, row.pk)
            assert not model._default_manager.filter(pk=row.pk).exists()


@pytest.mark.parametrize("label", sorted(ROW_ON_PLATFORM))
def test_no_org_scope_can_change_delete_or_insert_a_platform_row(label: str) -> None:
    model, org, row = _platform_row(label)
    with scoped(Scope(kind="platform")):
        copy = json.loads(_as_json(model, row.pk))
    copy[model._meta.pk.column if model._meta.pk else "id"] = str(uuid4())

    for scope in (org_scope(org), Scope(), Scope(kind="auth")):
        with scoped(scope):
            assert _touch(model, row.pk) == 0
            assert _delete(model, row.pk) == 0
            with pytest.raises(DatabaseError, match="row-level security"):
                _reinsert(model, json.dumps(copy))
    with scoped(Scope(kind="platform")):
        assert _row_visible(model, row.pk)


@pytest.mark.parametrize("label", sorted(ROW_ON_PLATFORM))
def test_the_auth_scope_reads_only_its_own_access_requests(label: str) -> None:
    model, _, row = _platform_row(label)
    requester = getattr(row, "requester_id", None)

    with scoped(Scope(kind="auth", user_id=uuid4())):
        assert not _row_visible(model, row.pk)
    with scoped(Scope(kind="auth", user_id=requester)):
        # Only the grant check needs its own rows; change requests stay platform-only.
        assert _row_visible(model, row.pk) == (label == "approvals.accessrequest")


# Person rows: one person's own. Colleagues, the org admin, staff, and staff logged in as that
# person all see nothing.


def test_every_person_model_has_a_row_maker() -> None:
    personal = {m._meta.label_lower for m in all_models() if kind_of(m) == "person"}

    assert personal == set(ROW_OF_PERSON)


@pytest.mark.parametrize("label", sorted(ROW_OF_PERSON))
def test_only_the_person_reaches_their_own_rows(label: str) -> None:
    model = apps.get_model(label)
    org = make_org()
    person, colleague = make_user(org), make_user(org, role="org_admin")
    stranger_org = make_org()
    mine = org_scope(org, person)
    with scoped(mine):
        row = ROW_OF_PERSON[label](person)
        copy = json.loads(_as_json(model, row.pk))
    copy["id"] = str(uuid4())

    others = [
        org_scope(org),
        org_scope(org, colleague),
        org_scope(stranger_org, make_user(stranger_org)),
        # The person's own id in another org, and staff acting as them.
        org_scope(stranger_org, person),
        replace(mine, impersonator_id=uuid4()),
        replace(mine, kind="platform"),
        replace(mine, kind="auth"),
        Scope(),
    ]
    for scope in others:
        with scoped(scope):
            assert not _row_visible(model, row.pk)
            assert not model._default_manager.filter(pk=row.pk).exists()
            assert _touch(model, row.pk) == 0
            assert _delete(model, row.pk) == 0
            with pytest.raises(DatabaseError, match="row-level security"):
                _reinsert(model, json.dumps(copy))
    with scoped(mine):
        assert model._default_manager.filter(pk=row.pk).exists()


def test_a_message_cannot_join_another_persons_conversation() -> None:
    """Row security checks the message's own columns, not what it points at."""
    org = make_org()
    person, colleague = make_user(org), make_user(org)
    with scoped(org_scope(org, person)):
        theirs = Conversation.objects.create(org=org, user=person, title="Mine")

    with (
        scoped(org_scope(org, colleague)),
        pytest.raises(IntegrityError, match="assistant_message_same_owner"),
        transaction.atomic(),
    ):
        Message.objects.create(org=org, user=colleague, conversation_id=theirs.pk, role="user")
