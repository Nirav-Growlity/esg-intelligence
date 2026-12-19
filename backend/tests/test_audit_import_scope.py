"""Imported audit rows keep their actor, org and time only when the table's owner inserts them in
the import scope (ADR 0026). The app role gets today's rule: the trigger fills those columns from
the scope, whatever the writer sends."""

import uuid
from datetime import UTC, datetime
from typing import Any

import pytest
from django.db import connection

from tenancy.scope import Scope, scoped
from tests.factories import make_org

OLD = datetime(2024, 5, 6, 7, 8, 9, tzinfo=UTC)


def insert(org_id: uuid.UUID | None) -> uuid.UUID:
    row_id, actor = uuid.uuid7(), uuid.uuid7()
    with scoped(Scope(kind="import", org_id=org_id)), connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO audit_log (id, action, action_at, actor_id, actor_kind, org_id,"
            " request_id, actor_role, actor_name, actor_email, ip_address, user_agent, module,"
            " object_type, ques_code, summary, source)"
            " VALUES (%s, 'update', %s, %s, 'user', %s, 'req-1', 'org_admin', '', '', '', '',"
            " 'ghg', 'entries', '', '', 'legacy')",
            [row_id, OLD, actor, org_id],
        )
    return row_id


def read(row_id: uuid.UUID) -> dict[str, Any]:
    with scoped(Scope(kind="platform")), connection.cursor() as cursor:
        cursor.execute(
            "SELECT action_at, actor_id, actor_kind, request_id FROM audit_log WHERE id = %s",
            [row_id],
        )
        action_at, actor_id, actor_kind, request_id = cursor.fetchone()
    return {"action_at": action_at, "actor": actor_id, "kind": actor_kind, "request": request_id}


@pytest.mark.usefixtures("owner_transaction")
@pytest.mark.parametrize("platform_row", [False, True], ids=["org row", "platform row"])
def test_the_owner_keeps_an_imported_rows_own_actor_org_and_time(platform_row: bool) -> None:
    org_id = None if platform_row else make_org().id

    row = read(insert(org_id))

    assert row["action_at"] == OLD
    assert row["actor"] is not None
    assert (row["kind"], row["request"]) == ("user", "req-1")


@pytest.mark.django_db
def test_the_app_role_in_the_import_scope_still_gets_the_scope_s_values() -> None:
    org = make_org()

    row = read(insert(org.id))

    assert row["action_at"] != OLD
    assert row["actor"] is None
    assert (row["kind"], row["request"]) == ("anonymous", "")
