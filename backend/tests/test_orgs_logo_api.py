"""The organization logo through the HTTP routes (organizations.md, "Org admin replaces logo",
"Update organization", "Check logo before saving", "Serve logo"; approvals.md held changes).
Storage is the in-memory adapter; after-commit writes run at the end of each `saving()` block."""

import io
from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Any

import pytest
from django.test import Client
from PIL import Image, ImageDraw

from audit.models import AuditLog
from files.storage import MemoryStorage
from orgs import logo
from orgs.models import Organization
from tenancy.scope import scoped
from tests.approvals_requests_factories import change_request, client_for, decide_change
from tests.conftest import post_form, post_json
from tests.factories import make_user, org_scope
from tests.test_orgs_operations import create_body, make_org, platform, reload, staff, super_admin
from tests.test_orgs_operations import update_body as profile

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
CREATE = "/api/v1/orgs/create"
UPDATE = "/api/v1/orgs/update"
REPLACE = "/api/v1/orgs/replace_logo"
CHECK = "/api/v1/orgs/check_logo"


def _png(size: tuple[int, int] = (1000, 300)) -> bytes:
    image = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(image).rectangle((50, 10, size[0] - 51, size[1] - 11), fill=(20, 60, 200, 255))
    ImageDraw.Draw(image).rectangle((50, 10, 300, size[1] - 11), fill=(220, 30, 30, 255))
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


LOGO = _png()
SVG = (
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 50">'
    b'<rect x="20" y="5" width="160" height="40" fill="#123"/></svg>'
)


@pytest.fixture
def saving(django_capture_on_commit_callbacks: Any) -> Callable[[], AbstractContextManager[Any]]:
    return lambda: django_capture_on_commit_callbacks(execute=True)


@pytest.fixture(autouse=True)
def drawn_svg(monkeypatch: pytest.MonkeyPatch) -> None:
    def draw(svg: bytes, width: int, height: int) -> bytes:
        return _png((width, height))

    monkeypatch.setattr(logo, "draw_svg", draw)


def _keys(storage: MemoryStorage, folder: str) -> list[str]:
    return sorted(k for k in storage.objects if f"/{folder}/" in k)


def _put_logo(storage: MemoryStorage, org: Organization, name: str = "old.png") -> str:
    key = f"organizations/{org.org_code}/images/1_old_{name}"
    storage.put(key, LOGO, "image/png")
    with scoped(org_scope(org)):
        Organization.objects.filter(pk=org.pk).update(company_image=key)
    return key


# Staff update


def test_super_admin_replaces_the_logo_and_the_old_file_goes(
    signed_in: SignIn, memory_storage: MemoryStorage, saving: Any
) -> None:
    org = make_org()
    old = _put_logo(memory_storage, org)
    client = signed_in(super_admin())

    with saving():
        response = post_form(client, UPDATE, profile(org), ("Brand Mark.png", LOGO, "image/png"))

    assert response.status_code == 200, response.json()
    key = reload(org).company_image
    assert key is not None
    assert key.startswith(f"organizations/{org.org_code}/images/")
    assert key.endswith("_Brand_Mark.png")
    assert memory_storage.get(key) == LOGO
    assert old not in memory_storage.objects
    with platform():
        row = AuditLog.objects.filter(object_id=org.pk, action="update").latest("action_at")
    assert row.old_data is not None
    assert row.new_data is not None
    assert (row.old_data["company_image"], row.new_data["company_image"]) == (old, key)
    assert "Company image" in row.summary


def test_an_svg_logo_is_stored_as_png(
    signed_in: SignIn, memory_storage: MemoryStorage, saving: Any
) -> None:
    org = make_org()
    client = signed_in(super_admin())

    with saving():
        response = post_form(client, UPDATE, profile(org), ("mark.svg", SVG, "image/svg+xml"))

    assert response.status_code == 200, response.json()
    key = reload(org).company_image
    assert key is not None
    assert key.endswith("_mark.png")
    stored = memory_storage.objects[key]
    assert stored[1] == "image/png"
    with Image.open(io.BytesIO(stored[0])) as image:
        assert image.format == "PNG"


def test_staff_remove_the_logo(
    signed_in: SignIn, memory_storage: MemoryStorage, saving: Any
) -> None:
    org = make_org()
    old = _put_logo(memory_storage, org)

    with saving():
        response = post_form(
            signed_in(super_admin()), UPDATE, profile(org, removeCompanyImage=True)
        )

    assert response.status_code == 200, response.json()
    assert reload(org).company_image is None
    assert old not in memory_storage.objects


def test_a_new_logo_and_removal_together_are_refused(
    signed_in: SignIn, memory_storage: MemoryStorage
) -> None:
    org = make_org()

    response = post_form(
        signed_in(super_admin()),
        UPDATE,
        profile(org, removeCompanyImage=True),
        ("logo.png", LOGO, "image/png"),
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Choose either a replacement logo or removal, not both."
    assert response.json()["errors"] == [
        {"field": "logo", "message": "Choose either a replacement logo or removal, not both."}
    ]


def test_a_refused_logo_saves_nothing(signed_in: SignIn, memory_storage: MemoryStorage) -> None:
    org = make_org()

    response = post_form(
        signed_in(super_admin()),
        UPDATE,
        profile(org, companyName="Renamed"),
        ("tiny.png", _png((200, 100)), "image/png"),
    )

    assert response.status_code == 400
    body = response.json()
    assert body["type"] == "too_small"
    assert body["errors"][0]["field"] == "logo"
    assert body["detail"].startswith("The visible logo is")
    assert reload(org).company_name != "Renamed"
    assert memory_storage.objects == {}


def test_a_logo_saved_outside_the_orgs_folder_is_not_replaced(
    signed_in: SignIn, memory_storage: MemoryStorage
) -> None:
    org = make_org()
    with scoped(org_scope(org)):
        Organization.objects.filter(pk=org.pk).update(
            company_image="organizations/OTHER/images/x.png"
        )

    response = post_form(
        signed_in(super_admin()), UPDATE, profile(org), ("l.png", LOGO, "image/png")
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "The saved logo does not belong to this organization's storage scope. "
        "Please contact support."
    )


def test_an_imported_key_with_todays_environment_prefix_counts_as_the_orgs_own(
    signed_in: SignIn, memory_storage: MemoryStorage, saving: Any
) -> None:
    org = make_org()
    old = f"production/organizations/{org.org_code}/images/1_old.png"
    memory_storage.put(old, LOGO, "image/png")
    with scoped(org_scope(org)):
        Organization.objects.filter(pk=org.pk).update(company_image=old)

    with saving():
        response = post_form(
            signed_in(super_admin()), UPDATE, profile(org), ("l.png", LOGO, "image/png")
        )

    assert response.status_code == 200, response.json()
    assert old not in memory_storage.objects


def test_a_dry_run_with_a_logo_stores_nothing(
    signed_in: SignIn, memory_storage: MemoryStorage, saving: Any
) -> None:
    org = make_org()

    with saving():
        response = post_form(
            signed_in(super_admin()), f"{UPDATE}?dryRun=true", profile(org), ("l.png", LOGO, "")
        )

    assert response.status_code == 200, response.json()
    assert reload(org).company_image is None
    assert memory_storage.objects == {}


def test_org_users_cannot_send_a_logo_with_the_profile(
    signed_in: SignIn, memory_storage: MemoryStorage
) -> None:
    org = make_org()
    client = signed_in(make_user(org, role="org_admin"))

    response = post_form(client, UPDATE, profile(org), ("l.png", LOGO, "image/png"))

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "You are not authorized to update organization administration settings."
    )


def test_the_payload_cannot_name_a_storage_key(
    signed_in: SignIn, memory_storage: MemoryStorage, saving: Any
) -> None:
    org = make_org()

    with saving():
        response = post_form(
            signed_in(super_admin()),
            UPDATE,
            profile(org, companyImage="organizations/x/images/y.png", logo={"content": "eA=="}),
        )

    assert response.status_code == 200, response.json()
    assert reload(org).company_image is None


def test_create_with_a_logo(signed_in: SignIn, memory_storage: MemoryStorage, saving: Any) -> None:
    client = signed_in(staff("organizations.create"))

    with saving():
        response = post_form(client, CREATE, create_body(), ("logo.webp", _webp(), "image/webp"))

    assert response.status_code == 200, response.json()
    with platform():
        org = Organization.objects.get(org_code="GRW001")
    assert org.company_image is not None
    assert org.company_image.startswith("organizations/GRW001/images/")
    assert org.company_image.endswith("_logo.png")
    assert memory_storage.objects[org.company_image][1] == "image/png"


def _failing_put(monkeypatch: pytest.MonkeyPatch, storage: MemoryStorage) -> None:
    def put(key: str, body: bytes, content_type: str) -> None:
        raise OSError("storage unavailable")

    monkeypatch.setattr(storage, "put", put)


def test_a_created_org_whose_logo_could_not_be_stored_has_no_logo(
    signed_in: SignIn, memory_storage: MemoryStorage, saving: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = signed_in(staff("organizations.create"))
    _failing_put(monkeypatch, memory_storage)

    with saving():
        response = post_form(client, CREATE, create_body(), ("logo.png", LOGO, "image/png"))

    assert response.status_code == 200, response.json()
    with platform():
        assert Organization.objects.get(org_code="GRW001").company_image is None


def test_a_replacement_that_could_not_be_stored_keeps_the_old_logo(
    signed_in: SignIn, memory_storage: MemoryStorage, saving: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    org = make_org()
    old = _put_logo(memory_storage, org)
    client = signed_in(make_user(org, role="org_admin"))
    _failing_put(monkeypatch, memory_storage)

    with pytest.raises(OSError, match="storage unavailable"), saving():
        _replace(client, ("mine.png", LOGO, "image/png"))

    assert reload(org).company_image == old
    assert old in memory_storage.objects
    with scoped(org_scope(org)):
        reverted = AuditLog.objects.get(object_id=org.pk, new_data={"company_image": old})
    assert reverted.old_data is not None
    assert reverted.old_data["company_image"].endswith("_mine.png")


def _webp() -> bytes:
    out = io.BytesIO()
    with Image.open(io.BytesIO(LOGO)) as image:
        image.save(out, "WEBP", lossless=True)
    return out.getvalue()


# Held for Super Admin


def test_an_admins_logo_waits_in_the_pending_folder_until_approved(
    signed_in: SignIn, memory_storage: MemoryStorage, saving: Any
) -> None:
    org = make_org()
    old = _put_logo(memory_storage, org)
    admin = client_for(staff("organizations.update"))

    with saving():
        held = post_form(admin, UPDATE, profile(org), ("new logo.png", LOGO, "image/png"))

    assert held.status_code == 202, held.json()
    assert reload(org).company_image == old
    request = change_request(held.json()["changeRequestId"])
    pending = _keys(memory_storage, "pending")
    assert len(pending) == 1
    assert pending[0].startswith(f"organizations/{org.org_code}/pending/")
    assert pending[0].endswith("_new_logo.png")
    assert request.file == {"key": pending[0], "name": "new logo.png", "type": "image/png"}
    assert memory_storage.get(pending[0]) == LOGO

    with saving():
        approved = decide_change(client_for(super_admin()), request.pk)

    assert approved.status_code == 200, approved.json()
    key = reload(org).company_image
    assert key is not None
    assert key.startswith(f"organizations/{org.org_code}/images/")
    assert memory_storage.get(key) == LOGO
    assert _keys(memory_storage, "pending") == []
    assert old not in memory_storage.objects


def test_a_rejected_logo_is_deleted(
    signed_in: SignIn, memory_storage: MemoryStorage, saving: Any
) -> None:
    org = make_org()
    admin = client_for(staff("organizations.update"))
    with saving():
        held = post_form(admin, UPDATE, profile(org), ("l.png", LOGO, "image/png")).json()

    with saving():
        rejected = decide_change(
            client_for(super_admin()), held["changeRequestId"], "reject", note="Wrong mark"
        )

    assert rejected.status_code == 200, rejected.json()
    assert memory_storage.objects == {}
    assert reload(org).company_image is None


def test_a_held_removal_alone_is_a_change(
    signed_in: SignIn, memory_storage: MemoryStorage, saving: Any
) -> None:
    org = make_org()
    old = _put_logo(memory_storage, org)
    admin = client_for(staff("organizations.update"))

    held = post_form(admin, UPDATE, profile(org, removeCompanyImage=True))

    assert held.status_code == 202, held.json()
    request = change_request(held.json()["changeRequestId"])
    assert request.payload == {"id": str(org.pk), "remove_company_image": True}
    detail = client_for(super_admin()).get(f"/api/v1/approvals/changes/{request.pk}").json()
    assert (detail["removesLogo"], detail["logoUrl"]) == (True, None)

    with saving():
        decide_change(client_for(super_admin()), request.pk)

    assert reload(org).company_image is None
    assert old not in memory_storage.objects


def test_the_super_admin_sees_the_held_logo(
    signed_in: SignIn, memory_storage: MemoryStorage, saving: Any
) -> None:
    org = make_org()
    with saving():
        held = post_form(
            client_for(staff("organizations.update")),
            UPDATE,
            profile(org),
            ("l.png", LOGO, "image/png"),
        ).json()
    reviewer = client_for(super_admin())

    detail = reviewer.get(f"/api/v1/approvals/changes/{held['changeRequestId']}").json()
    shown = reviewer.get(detail["logoUrl"])

    assert detail["removesLogo"] is False
    assert shown.status_code == 302
    assert shown["Location"].startswith("https://memory.invalid/get/organizations")
    assert client_for(staff("organizations.update")).get(detail["logoUrl"]).status_code == 403


def test_a_held_logo_missing_from_storage_keeps_the_request_pending(
    signed_in: SignIn, memory_storage: MemoryStorage, saving: Any
) -> None:
    org = make_org()
    with saving():
        held = post_form(
            client_for(staff("organizations.update")),
            UPDATE,
            profile(org),
            ("l.png", LOGO, "image/png"),
        ).json()
    memory_storage.objects.clear()

    response = decide_change(client_for(super_admin()), held["changeRequestId"])

    assert response.status_code == 409
    assert change_request(held["changeRequestId"]).status == "pending"


def test_a_held_logo_whose_put_fails_cancels_the_request(
    signed_in: SignIn, memory_storage: MemoryStorage, saving: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    org = make_org()
    _failing_put(monkeypatch, memory_storage)

    with pytest.raises(OSError, match="storage unavailable"), saving():
        held = post_form(
            client_for(staff("organizations.update")),
            UPDATE,
            profile(org),
            ("l.png", LOGO, "image/png"),
        )

    assert change_request(held.json()["changeRequestId"]).status == "cancelled"


def test_a_held_logo_unreadable_in_storage_keeps_the_request_pending(
    signed_in: SignIn, memory_storage: MemoryStorage, saving: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    org = make_org()
    with saving():
        held = post_form(
            client_for(staff("organizations.update")),
            UPDATE,
            profile(org),
            ("l.png", LOGO, "image/png"),
        ).json()

    def get(key: str) -> bytes | None:
        raise OSError("storage unavailable")

    monkeypatch.setattr(memory_storage, "get", get)

    response = decide_change(client_for(super_admin()), held["changeRequestId"])

    assert response.status_code == 409
    assert change_request(held["changeRequestId"]).status == "pending"


def test_an_approved_logo_whose_put_fails_goes_back_to_pending(
    signed_in: SignIn, memory_storage: MemoryStorage, saving: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    org = make_org()
    old = _put_logo(memory_storage, org)
    with saving():
        held = post_form(
            client_for(staff("organizations.update")),
            UPDATE,
            profile(org),
            ("l.png", LOGO, "image/png"),
        ).json()
    pending = _keys(memory_storage, "pending")
    _failing_put(monkeypatch, memory_storage)

    with pytest.raises(OSError, match="storage unavailable"), saving():
        decide_change(client_for(super_admin()), held["changeRequestId"])

    request = change_request(held["changeRequestId"])
    assert (request.status, request.last_error) == ("pending", "The change could not be applied")
    assert reload(org).company_image == old
    assert _keys(memory_storage, "pending") == pending


# Org admin replaces their own


def test_an_org_admin_replaces_their_logo_at_once(
    signed_in: SignIn, memory_storage: MemoryStorage, saving: Any
) -> None:
    org = make_org()
    old = _put_logo(memory_storage, org)
    client = signed_in(make_user(org, role="org_admin"))

    with saving():
        response = _replace(client, ("mine.png", LOGO, "image/png"))

    assert response.status_code == 200, response.json()
    key = reload(org).company_image
    assert key is not None
    assert key.endswith("_mine.png")
    assert memory_storage.get(key) == LOGO
    assert old not in memory_storage.objects
    with scoped(org_scope(org)):
        row = AuditLog.objects.get(object_id=org.pk, summary__endswith="· Logo")
    assert row.summary == f"Updated organization {org.company_name} · Logo"
    assert row.old_data == {"company_image": old}
    assert row.new_data == {"company_image": key}


def _replace(client: Client, file: tuple[str, bytes, str], path: str = REPLACE) -> Any:
    from django.core.files.uploadedfile import SimpleUploadedFile

    token = client.cookies["csrftoken"].value
    upload = SimpleUploadedFile(file[0], file[1], content_type=file[2])
    return client.post(path, {"file": upload}, HTTP_X_CSRFTOKEN=token)


@pytest.mark.parametrize("role", ["owner", "manager", "user"])
def test_only_the_org_admin_replaces_the_logo(
    signed_in: SignIn, memory_storage: MemoryStorage, role: str
) -> None:
    org = make_org()

    response = _replace(signed_in(make_user(org, role=role)), ("l.png", LOGO, "image/png"))

    assert response.status_code == 403
    assert response.json()["detail"] == "Only an org admin can change the organization logo"


def test_login_as_cannot_replace_the_logo(signed_in: SignIn, memory_storage: MemoryStorage) -> None:
    org = make_org()
    client = signed_in(make_user(org, role="org_admin"), as_staff=super_admin())

    response = _replace(client, ("l.png", LOGO, "image/png"))

    assert response.status_code == 403
    assert response.json()["detail"] == "Only an org admin can change the organization logo"


def test_a_refused_replacement_names_the_reason(
    signed_in: SignIn, memory_storage: MemoryStorage
) -> None:
    org = make_org()
    client = signed_in(make_user(org, role="org_admin"))

    response = _replace(client, ("logo.png", LOGO, "image/jpeg"))

    assert response.status_code == 400
    assert response.json()["type"] == "unsupported_format"
    assert memory_storage.objects == {}


# Reads


def test_the_logo_link_redirects_for_people_who_may_read_the_org(
    signed_in: SignIn, memory_storage: MemoryStorage
) -> None:
    org = make_org()
    key = _put_logo(memory_storage, org)
    own = client_for(make_user(org, role="user"))
    detail = own.get(f"/api/v1/orgs/{org.pk}").json()

    assert detail["logoUrl"] == f"/api/v1/orgs/{org.pk}/logo?v={logo.version(key)}"
    assert detail["canReplaceLogo"] is False
    shown = own.get(detail["logoUrl"])
    assert shown.status_code == 302
    assert "memory.invalid/get/organizations" in shown["Location"]
    assert shown["Cache-Control"].startswith("private")

    stranger = client_for(make_user(make_org(), role="org_admin"))
    assert stranger.get(detail["logoUrl"]).status_code == 404
    viewer = client_for(staff("organizations.view"))
    assert viewer.get(detail["logoUrl"]).status_code == 302


def test_no_logo_or_a_missing_file_is_404(signed_in: SignIn, memory_storage: MemoryStorage) -> None:
    org = make_org()
    client = signed_in(make_user(org, role="org_admin"))
    assert client.get(f"/api/v1/orgs/{org.pk}").json()["logoUrl"] is None
    assert client.get(f"/api/v1/orgs/{org.pk}").json()["canReplaceLogo"] is True
    assert client.get(f"/api/v1/orgs/{org.pk}/logo").status_code == 404

    key = _put_logo(memory_storage, org)
    memory_storage.delete([key])
    assert client.get(f"/api/v1/orgs/{org.pk}/logo").status_code == 404


def test_a_logo_outside_the_orgs_folder_is_never_linked(
    signed_in: SignIn, memory_storage: MemoryStorage
) -> None:
    org = make_org()
    other = "organizations/OTHER/images/1_theirs.png"
    memory_storage.put(other, LOGO, "image/png")
    with scoped(org_scope(org)):
        Organization.objects.filter(pk=org.pk).update(company_image=other)
    client = signed_in(make_user(org, role="org_admin"))

    assert client.get(f"/api/v1/orgs/{org.pk}").json()["logoUrl"] is None
    assert client.get(f"/api/v1/orgs/{org.pk}/logo").status_code == 404


def test_the_staff_list_carries_each_logo_link(
    signed_in: SignIn, memory_storage: MemoryStorage
) -> None:
    org = make_org()
    key = _put_logo(memory_storage, org)
    rows = signed_in(staff("organizations.view")).get("/api/v1/orgs/list?pageSize=all").json()

    row = next(r for r in rows["items"] if r["id"] == str(org.pk))
    assert row["logoUrl"] == f"/api/v1/orgs/{org.pk}/logo?v={logo.version(key)}"


def test_check_logo_measures_without_storing(
    signed_in: SignIn, memory_storage: MemoryStorage
) -> None:
    org = make_org()
    client = signed_in(make_user(org, role="org_admin"))

    response = _replace(client, ("logo.png", LOGO, "image/png"), path=CHECK)

    assert response.status_code == 200, response.json()
    assert response.json() == {
        "width": 1000,
        "height": 300,
        "usableWidth": 900,
        "usableHeight": 280,
    }
    assert response["Cache-Control"] == "no-store"
    assert memory_storage.objects == {}


def test_check_logo_reports_the_refusal(signed_in: SignIn, memory_storage: MemoryStorage) -> None:
    client = signed_in(staff())

    response = _replace(client, ("logo.png", b"", "image/png"), path=CHECK)

    assert response.status_code == 400
    assert response.json()["type"] == "empty"
    assert response["Cache-Control"] == "no-store"


def test_check_logo_is_for_administrators(signed_in: SignIn, memory_storage: MemoryStorage) -> None:
    org = make_org()

    response = _replace(signed_in(make_user(org, role="manager")), ("l.png", LOGO, ""), path=CHECK)

    assert response.status_code == 403
    assert response.json()["detail"] == "Administrator access required"


def test_form_routes_refuse_a_payload_that_is_not_an_object(
    signed_in: SignIn, memory_storage: MemoryStorage
) -> None:
    client = signed_in(super_admin())
    token = client.cookies["csrftoken"].value

    response = client.post(UPDATE, {"payload": "[1]"}, HTTP_X_CSRFTOKEN=token)

    assert response.status_code == 422
    assert post_json(client, UPDATE, {"id": "x"}).status_code in (400, 422)
