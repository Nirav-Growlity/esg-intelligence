from typing import Any

import pytest
from django.test import Client
from ninja.testing import TestClient

from core.schema import Schema
from operations.core import Context, Operation, OperationError
from operations.http import build_api
from sandbox.models import Note

URL = "/api/v1/sandbox/create_note"


def csrf_headers(client: Client) -> dict[str, str]:
    client.get("/api/v1/csrf")
    return {"X-CSRFToken": client.cookies["csrftoken"].value}


def post(client: Client, body: dict[str, Any], query: str = "") -> Any:
    return client.post(
        URL + query, body, content_type="application/json", headers=csrf_headers(client)
    )


@pytest.mark.django_db
def test_save_returns_the_note_in_camel_case(api: Client) -> None:
    response = post(api, {"text": "Boiler serviced"})

    assert response.status_code == 200
    body = response.json()
    assert body["dryRun"] is False
    assert body["result"]["text"] == "Boiler serviced"
    assert body["result"]["noteCount"] == 1
    assert body["result"]["id"] == str(Note.objects.get().id)
    assert set(body["result"]) == {"id", "text", "createdAt", "noteCount"}


@pytest.mark.django_db
def test_dry_run_flag_previews_without_saving(api: Client) -> None:
    response = post(api, {"text": "Boiler serviced"}, "?dryRun=true")

    assert response.status_code == 200
    assert response.json()["dryRun"] is True
    assert response.json()["result"]["id"] is None
    assert Note.objects.count() == 0


@pytest.mark.django_db
def test_write_without_csrf_token_is_refused(api: Client) -> None:
    response = api.post(URL, {"text": "x"}, content_type="application/json")

    assert response.status_code == 403
    assert response["Content-Type"] == "application/problem+json"
    assert Note.objects.count() == 0


@pytest.mark.django_db
def test_invalid_input_is_422_with_field_errors(api: Client) -> None:
    response = post(api, {"text": ""})

    assert response.status_code == 422
    assert response["Content-Type"] == "application/problem+json"
    body = response.json()
    assert body["status"] == 422
    assert [error["field"] for error in body["errors"]] == ["text"]


def test_wrong_method_is_problem_json(api: Client) -> None:
    response = api.get(URL)

    assert response.status_code == 405
    assert response["Content-Type"] == "application/problem+json"


class Empty(Schema):
    pass


class Refused(Operation[Empty, Empty]):
    name = "tests.refused"
    input = Empty
    output = Empty


class Conflicting(Operation[Empty, Empty]):
    name = "tests.conflicting"
    input = Empty
    output = Empty

    def authorize(self, ctx: Context, data: Empty) -> None:
        pass

    def execute(self, ctx: Context, data: Empty) -> Empty:
        raise OperationError(409, "site-locked", "Site is locked.")


class Crashing(Operation[Empty, Empty]):
    name = "tests.crashing"
    input = Empty
    output = Empty

    def authorize(self, ctx: Context, data: Empty) -> None:
        pass

    def execute(self, ctx: Context, data: Empty) -> Empty:
        raise RuntimeError("secret internals")


@pytest.fixture
def test_api() -> TestClient:
    return TestClient(build_api([Refused, Conflicting, Crashing], namespace="tests"))


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("path", "status", "type_", "detail"),
    [
        ("/tests/refused", 403, "about:blank", "This operation declares no permission rule."),
        ("/tests/conflicting", 409, "site-locked", "Site is locked."),
        ("/tests/crashing", 500, "about:blank", None),
    ],
)
def test_refusals_and_crashes_become_problem_json(
    test_api: TestClient, path: str, status: int, type_: str, detail: str | None
) -> None:
    response = test_api.post(path, json={})

    assert response.status_code == status
    assert response["Content-Type"] == "application/problem+json"
    body = response.json()
    assert body["type"] == type_
    assert body.get("detail") == detail
    assert "secret internals" not in response.content.decode()
