"""One Postgres kept between local test runs, with a migrated database to copy.

Starting a container and running every migration costs more than most test runs do. Each run
still gets its own database and still runs `migrate` on it; the copy only saves replaying
migrations that have not changed. CI starts from nothing (see conftest.py).
"""

import hashlib
import os
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import docker
import psycopg
from docker.errors import APIError, NotFound
from psycopg import sql

BACKEND = Path(__file__).resolve().parent.parent
SUPERUSER = "test"
PORT = "5432/tcp"
COMMAND = [
    "postgres",
    # Nothing here outlives a crash: a stopped container is replaced, never restarted.
    *("-c", "fsync=off", "-c", "full_page_writes=off"),
    # It would see a test's uncommitted rows as an empty table, and plan their foreign key
    # checks for one.
    *("-c", "autovacuum=off"),
]
LOCK = 7_305_118
KEPT_TEMPLATES = 8
LEFTOVER_AFTER_SECONDS = 12 * 3600


def _sources_digest() -> str:
    """Changes with anything a migration's result can depend on."""
    digest = hashlib.sha256(sys.version.encode())
    sources = {
        *BACKEND.glob("*/migrations/*.py"),
        *BACKEND.glob("*/fields.py"),
        *BACKEND.glob("tenancy/*.py"),
        *BACKEND.glob("core/*.py"),
        *BACKEND.glob("config/*.py"),
        BACKEND / "uv.lock",
    }
    for path in sorted(sources):
        digest.update(path.relative_to(BACKEND).as_posix().encode())
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()[:24]


# Taken as the tests load, beside the modules the migrations import: a file edited while a run
# waits for its turn must not end up in a template named after the old one.
SOURCES = _sources_digest()


def _address(image: str) -> tuple[str, int]:
    """The running container's host and port, starting it if needed."""
    client = docker.from_env()
    # The image and options are part of the name, so changing them starts a new server.
    server = hashlib.sha256(" ".join([image, *COMMAND]).encode()).hexdigest()[:8]
    name = f"esg-test-postgres-{server}"
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        try:
            container = client.containers.get(name)
        except NotFound:
            try:
                client.containers.run(
                    image,
                    COMMAND,
                    name=name,
                    detach=True,
                    environment={"POSTGRES_USER": SUPERUSER, "POSTGRES_PASSWORD": SUPERUSER},
                    ports={PORT: ("127.0.0.1", None)},
                )
            except APIError as error:
                if error.status_code != 409:  # another run is starting it
                    raise
            deadline = time.monotonic() + 60  # the first run may have pulled the image
            continue
        if container.status == "created":  # a killed run can leave it so; starting twice is fine
            container.start()
            continue
        if container.status in {"exited", "dead"}:
            try:
                container.remove(v=True)
            except APIError as error:
                if error.status_code not in {404, 409}:  # another run is replacing it
                    raise
            time.sleep(0.1)
            continue
        bound = container.ports.get(PORT)
        if container.status == "running" and bound:
            return "127.0.0.1", int(bound[0]["HostPort"])
        time.sleep(0.1)
    raise TimeoutError(f"{name} did not start")


def _connect(host: str, port: int) -> psycopg.Connection[Any]:
    deadline = time.monotonic() + 60
    while True:
        try:
            return psycopg.connect(
                host=host,
                port=port,
                dbname="postgres",
                user=SUPERUSER,
                password=SUPERUSER,
                autocommit=True,
            )
        except psycopg.OperationalError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.1)


def _databases(admin: psycopg.Connection[Any], prefix: str) -> list[str]:
    rows = admin.execute(
        "SELECT datname FROM pg_database WHERE starts_with(datname, %s) ORDER BY oid", [prefix]
    )
    return [name for (name,) in rows]


def _drop(admin: psycopg.Connection[Any], name: str) -> None:
    admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))


def _drop_leftovers(admin: psycopg.Connection[Any]) -> None:
    """Databases of runs that were killed, and templates of migrations long since changed."""
    for name in _databases(admin, "test_run_"):
        if time.time() - int(name.split("_")[2]) > LEFTOVER_AFTER_SECONDS:
            _drop(admin, name)
    for name in _databases(admin, "template_")[:-KEPT_TEMPLATES]:
        _drop(admin, name)


@contextmanager
def reused_postgres(
    image: str,
    owner: tuple[str, str],
    app: tuple[str, str],
    migrate: Callable[[str, int, str], None],
) -> Iterator[tuple[str, int, dict[str, str]]]:
    """Host, port and Django's TEST settings for this run's own copy.

    `migrate(host, port, database)` migrates an empty database as the owner role.
    """
    host, port = _address(image)
    template = f"template_{SOURCES}"
    with _connect(host, port) as admin:
        # Runs that start together build the template once.
        admin.execute("SELECT pg_advisory_lock(%s)", [LOCK])
        for (role, password), options in ((owner, "CREATEDB"), (app, "NOCREATEDB")):
            if not admin.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [role]).fetchone():
                admin.execute(
                    sql.SQL("CREATE ROLE {} LOGIN {} NOSUPERUSER NOBYPASSRLS PASSWORD {}").format(
                        sql.Identifier(role), sql.SQL(options), sql.Literal(password)
                    )
                )
        _drop_leftovers(admin)
        if template not in _databases(admin, "template_"):
            building = "building_template"
            _drop(admin, building)
            admin.execute(
                sql.SQL("CREATE DATABASE {} OWNER {}").format(
                    sql.Identifier(building), sql.Identifier(owner[0])
                )
            )
            migrate(host, port, building)
            if _sources_digest() != SOURCES:
                raise RuntimeError("Migrations changed during the database build. Run again.")
            # Renamed only once complete, so a killed build is never copied.
            admin.execute(
                sql.SQL("ALTER DATABASE {} RENAME TO {}").format(
                    sql.Identifier(building), sql.Identifier(template)
                )
            )
    yield host, port, {"NAME": f"test_run_{int(time.time())}_{os.getpid()}", "TEMPLATE": template}
