"""Row-level security SQL for migrations. Each app keeps these in their own migration (ADR 0008)."""

from django.db import connection, migrations


def runs_as_owner() -> bool:
    """The connection's role owns the schema. The import and archive scopes do anything only
    for the owner (ADR 0026); as the app role their commands would fail or, for the import,
    stamp every history row as the command."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT current_user = pg_get_userbyid(relowner)"
            " FROM pg_class WHERE oid = 'audit_log'::regclass"
        )
        row = cursor.fetchone()
    return bool(row and row[0])


def _enable(table: str) -> str:
    return (
        f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;\n"
        f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY;\n"
    )


def _disable(table: str, policies: list[str]) -> str:
    drops = "".join(f"DROP POLICY IF EXISTS {name} ON {table};\n" for name in policies)
    return (
        drops
        + f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY;\n"
        + (f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY;\n")
    )


def policies(table: str, statements: dict[str, str]) -> migrations.RunSQL:
    """Enables and forces RLS on `table` with the named `CREATE POLICY` bodies."""
    sql = _enable(table) + "".join(
        f"CREATE POLICY {name} ON {table} {body};\n" for name, body in statements.items()
    )
    return migrations.RunSQL(sql, reverse_sql=_disable(table, list(statements)))


def platform_policies(table: str, *, auth_reads_own: str | None = None) -> migrations.RunSQL:
    """Staff-only rows: read and written in platform scope, which code enters only after a
    staff permission check. No org scope sees them, not even the org a row names.
    `auth_reads_own` names the column the sign-in path may read its own rows by."""
    statements = {
        "platform_all": (
            "FOR ALL USING (app_scope() = 'platform') WITH CHECK (app_scope() = 'platform')"
        ),
    }
    if auth_reads_own is not None:
        statements["auth_read_own"] = (
            f"FOR SELECT USING (app_scope() = 'auth' AND {auth_reads_own} = app_user_id())"
        )
    return policies(table, statements)


def org_policies(table: str, column: str = "org_id") -> migrations.RunSQL:
    """Rows belong to one org. Staff read every org in platform scope; a write names one org."""
    mine = f"{column} = app_org_id()"
    return policies(
        table,
        {
            "tenant_read": f"FOR SELECT USING ({mine} OR app_scope() = 'platform')",
            "tenant_insert": f"FOR INSERT WITH CHECK ({mine})",
            "tenant_update": f"FOR UPDATE USING ({mine}) WITH CHECK ({mine})",
            "tenant_delete": f"FOR DELETE USING ({mine})",
        },
    )


def person_policies(table: str) -> migrations.RunSQL:
    """Rows belong to one person: no colleague, org admin or staff scope reaches them, and
    neither does a staff member logged in as that person."""
    mine = (
        "app_scope() = 'org' AND org_id = app_org_id() AND user_id = app_user_id()"
        " AND app_impersonator_id() IS NULL"
    )
    return policies(table, {"person_all": f"FOR ALL USING ({mine}) WITH CHECK ({mine})"})
