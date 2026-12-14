"""Row-level security SQL for migrations. Each app keeps these in their own migration (ADR 0008)."""

from django.db import migrations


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
