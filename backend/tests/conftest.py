import json
import os
from collections.abc import Callable, Iterator
from typing import Any

import psycopg
import pytest
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import connections
from django.test import Client
from testcontainers.community.postgres import PostgresContainer

from accounts.principal import IMPERSONATOR_ID
from files.storage import MemoryStorage, use
from tenancy.scope import Scope, scoped
from tests.reused_postgres import reused_postgres

# Same image as docker-compose.yml, so tests run on the Postgres that serves.
POSTGRES_IMAGE = os.environ.get("TEST_POSTGRES_IMAGE", "postgres:18.7")
# The same two roles as scripts/db/init-roles.sh: migrations as the owner, everything else as
# the app role, so every test runs under row-level security.
OWNER = ("esg_owner", "owner-test-only")
APP = ("esg_app", "app-test-only")


def use_role(role: tuple[str, str]) -> None:
    for alias in ("default",):
        connections[alias].close()
        for target in (settings.DATABASES[alias], connections[alias].settings_dict):
            target["USER"], target["PASSWORD"] = role


def migrate_as_owner(host: str, port: int, database: str) -> None:
    settings.DATABASES["default"].update(HOST=host, PORT=str(port), NAME=database)
    use_role(OWNER)
    call_command("migrate", verbosity=0)
    connections["default"].close()


@pytest.fixture(scope="session")
def django_db_modify_db_settings(django_db_blocker: Any) -> Iterator[None]:
    """A Postgres 18 with both roles, before pytest-django creates the test database: a
    throwaway one in CI or with TEST_POSTGRES_FRESH=1, else the one kept between local runs."""
    if not (os.environ.get("CI") or os.environ.get("TEST_POSTGRES_FRESH")):
        with (
            django_db_blocker.unblock(),
            reused_postgres(POSTGRES_IMAGE, OWNER, APP, migrate_as_owner) as (host, port, test),
        ):
            settings.DATABASES["default"].update(HOST=host, PORT=str(port), NAME="postgres")
            use_role(OWNER)
            connections["default"].settings_dict["TEST"].update(test)
        yield
        return
    with PostgresContainer(POSTGRES_IMAGE, driver=None) as pg:
        host, port = pg.get_container_host_ip(), pg.get_exposed_port(5432)
        dsn = (
            f"host={host} port={port} dbname={pg.dbname} user={pg.username} password={pg.password}"
        )
        with psycopg.connect(dsn, autocommit=True) as admin:
            admin.execute(
                f"CREATE ROLE {OWNER[0]} LOGIN CREATEDB NOSUPERUSER NOBYPASSRLS"
                f" PASSWORD '{OWNER[1]}'"
            )
            admin.execute(f"CREATE ROLE {APP[0]} LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD '{APP[1]}'")
        settings.DATABASES["default"].update(HOST=host, PORT=str(port), NAME=pg.dbname)
        use_role(OWNER)
        yield


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup: Any, django_db_blocker: Any) -> Iterator[None]:
    """Migrated as the owner; every test then runs as the app role."""
    with django_db_blocker.unblock():
        use_role(APP)
    yield
    with django_db_blocker.unblock():
        use_role(OWNER)


@pytest.fixture
def as_owner(django_db_setup: Any, django_db_blocker: Any) -> Iterator[None]:
    """For the few tests that change the schema itself (migrations).

    pytest-django creates the test database only if some collected test is marked django_db,
    so run these together with at least one such test (their module has one).
    """
    with django_db_blocker.unblock():
        use_role(OWNER)
        try:
            yield
        finally:
            use_role(APP)


@pytest.fixture
def owner_transaction(as_owner: None) -> Iterator[None]:
    """Runs a test as the schema owner inside one transaction that is rolled back. Not a
    django_db test: its teardown would TRUNCATE audit_log, which the trigger refuses."""
    from django.db import transaction

    with transaction.atomic():
        yield
        transaction.set_rollback(True)


@pytest.fixture(autouse=True)
def memory_storage() -> Iterator[MemoryStorage]:
    """Every test gets its own empty object store; nothing reaches R2 or RustFS."""
    store = MemoryStorage()
    use(store)
    yield store
    use(None)


@pytest.fixture
def api() -> Client:
    return Client(enforce_csrf_checks=True)


@pytest.fixture
def signed_in(api: Client) -> Callable[..., Client]:
    """Signs `user` in on the CSRF-enforcing client; `as_staff` makes it a login-as session."""

    def sign_in(user: Any, *, as_staff: Any = None) -> Client:
        # Signing in updates last_login, which only the auth scope may write.
        with scoped(Scope(kind="auth")):
            api.force_login(user)
        if as_staff is not None:
            session = api.session
            session[IMPERSONATOR_ID] = str(as_staff.pk)
            session.save()
        api.get("/api/v1/csrf")
        return api

    return sign_in


def post_json(client: Client, path: str, body: dict[str, Any], **headers: Any) -> Any:
    """POST with the CSRF header the SPA sends."""
    token = client.cookies["csrftoken"].value if "csrftoken" in client.cookies else ""
    return client.post(
        path, body, content_type="application/json", HTTP_X_CSRFTOKEN=token, **headers
    )


def post_form(
    client: Client,
    path: str,
    body: dict[str, Any],
    file: tuple[str, bytes, str] | None = None,
    **headers: Any,
) -> Any:
    """POST to an operation with an optional file (`Operation.form_file`): the fields as JSON
    text in `payload`, the file as (name, bytes, type) in `file`."""
    token = client.cookies["csrftoken"].value if "csrftoken" in client.cookies else ""
    data: dict[str, Any] = {"payload": json.dumps(body)}
    if file is not None:
        data["file"] = SimpleUploadedFile(file[0], file[1], content_type=file[2])
    return client.post(path, data, HTTP_X_CSRFTOKEN=token, **headers)


# Operations mounted as multipart (`Operation.form_file`).
FORM_ROUTES = ("/api/v1/orgs/create", "/api/v1/orgs/update")


def post_op(client: Client, path: str, body: dict[str, Any], **headers: Any) -> Any:
    """POST to any operation the way the SPA does: multipart for form routes, else JSON."""
    if path.split("?")[0] in FORM_ROUTES:
        return post_form(client, path, body, **headers)
    return post_json(client, path, body, **headers)
