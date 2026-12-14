import os
from collections.abc import Iterator

import pytest
from django.test import Client
from testcontainers.community.postgres import PostgresContainer

# Same image as docker-compose.yml, so tests run on the Postgres that serves.
POSTGRES_IMAGE = os.environ.get("TEST_POSTGRES_IMAGE", "postgres:18.7")


@pytest.fixture(scope="session")
def django_db_modify_db_settings() -> Iterator[None]:
    """Point Django at a throwaway Postgres 18 before pytest-django creates the test database."""
    from django.conf import settings

    with PostgresContainer(POSTGRES_IMAGE, driver=None) as pg:
        settings.DATABASES["default"].update(
            HOST=pg.get_container_host_ip(),
            PORT=str(pg.get_exposed_port(5432)),
            NAME=pg.dbname,
            USER=pg.username,
            PASSWORD=pg.password,
        )
        yield


@pytest.fixture
def api() -> Client:
    return Client(enforce_csrf_checks=True)
