from typing import Any

from django.apps import AppConfig, apps
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.db import connections
from django.db.models.signals import post_migrate
from psycopg import sql


def grant_app_role(using: str = "default", **kwargs: Any) -> None:
    """The app role reads and writes rows, never owns or alters tables (ADR README, M1).

    Runs after every migrate, as the owner role, so new tables are covered. Append-only
    models (`append_only = True`) lose UPDATE and DELETE; their trigger also refuses them.
    """
    role = settings.DATABASE_APP_ROLE
    connection = connections[using]
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [role])
        if cursor.fetchone() is None:
            raise ImproperlyConfigured(
                f"Database role {role!r} is missing; see scripts/db/init-roles.sh."
            )
    call_command("createcachetable", database=using, verbosity=0)
    name = sql.Identifier(role)
    statements = [
        sql.SQL("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {}"),
        sql.SQL("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {}"),
    ]
    # After `migrate <app> zero` some tables are gone; revoke only on those that exist.
    existing = set(connection.introspection.table_names())
    revokes = [
        sql.SQL("REVOKE UPDATE, DELETE, TRUNCATE ON {} FROM {}").format(
            sql.Identifier(model._meta.db_table), name
        )
        for model in apps.get_models()
        if getattr(model, "append_only", False) and model._meta.db_table in existing
    ]
    with connection.cursor() as cursor:
        for statement in statements:
            cursor.execute(statement.format(name).as_string(cursor.connection))
        for revoke in revokes:
            cursor.execute(revoke.as_string(cursor.connection))


class TenancyConfig(AppConfig):
    name = "tenancy"

    def ready(self) -> None:
        post_migrate.connect(grant_app_role, sender=self)
