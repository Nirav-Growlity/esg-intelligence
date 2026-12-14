import pytest
from django.test import Client
from pytest_django import Settings

from operations.http import build_api

# Every request runs in a transaction (ATOMIC_REQUESTS), so each one touches the database.
pytestmark = pytest.mark.django_db


def test_health_reports_database_ok(api: Client) -> None:
    response = api.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_health_reports_database_down(api: Client, monkeypatch: pytest.MonkeyPatch) -> None:
    from django.db import connection
    from django.db.utils import OperationalError

    def broken_cursor() -> None:
        raise OperationalError("connection refused")

    monkeypatch.setattr(connection, "cursor", broken_cursor)

    response = api.get("/api/v1/health")

    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "unreachable"}


def test_unknown_api_path_is_problem_json(api: Client) -> None:
    response = api.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    assert response["Content-Type"] == "application/problem+json"
    assert response.json()["status"] == 404


def test_api_docs_page_renders_in_development(api: Client) -> None:
    response = api.get("/api/v1/docs")

    assert response.status_code == 200


def test_api_schema_and_docs_are_off_in_production(settings: Settings) -> None:
    settings.DEV_ENDPOINTS = False

    assert build_api([], namespace="production-check").openapi_url is None


def test_csrf_endpoint_sets_the_cookie(api: Client) -> None:
    response = api.get("/api/v1/csrf")

    assert response.status_code == 204
    assert response.cookies["csrftoken"].value
