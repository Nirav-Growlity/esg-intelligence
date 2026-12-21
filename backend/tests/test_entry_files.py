"""Supporting documents on GHG entries (files.md, files-and-storage.md "GHG entry creation" and
"GHG entry update", ADR 0003 B6): the browser uploads to a presigned link that
`ghg.start_upload` hands out, and the entry write claims the upload. Storage is in memory."""

from collections.abc import Callable
from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest
from django.test import Client
from django.utils import timezone

from audit.models import AuditLog
from files.models import Upload
from files.storage import MemoryStorage
from files.tasks import discard_stale_uploads
from ghg.models import Entry
from orgs.models import Organization
from sites.models import Site
from tenancy.scope import scoped
from tests.conftest import post_json
from tests.factories import assign_sites, make_org, make_site, make_user, org_scope
from tests.test_entries_operations import Q2_FACTORS, YEAR, disable, op, q2
from tests.test_forms_api import publish

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
PDF = b"%PDF-1.7\n%evidence\n"


@pytest.fixture
def world() -> tuple[Organization, Site, Any]:
    org = make_org(org_code="ACME")
    site = make_site(org, site_code="PUNE")
    publish("Q2", YEAR, Q2_FACTORS)
    return org, site, make_user(org, role="org_admin")


def start_body(site: Site, **over: Any) -> dict[str, Any]:
    return {
        "siteId": str(site.pk),
        "year": YEAR,
        "month": 1,
        "questionCode": "Q2",
        "fileName": "Fuel bill.pdf",
        "size": len(PDF),
        **over,
    }


def start(client: Client, body: dict[str, Any], *, dry: bool = False) -> Any:
    return post_json(client, f"/api/v1/ghg/start_upload{'?dryRun=true' if dry else ''}", body)


def test_start_upload_hands_out_a_link_to_todays_key_shape(
    signed_in: SignIn, world: Any, memory_storage: MemoryStorage
) -> None:
    org, site, user = world
    response = start(signed_in(user), start_body(site))

    assert response.status_code == 200, response.json()
    out = response.json()["result"]
    # One write of exactly the declared length (storage refuses a second).
    assert out["headers"] == {"Content-Type": "application/pdf", "If-None-Match": "*"}
    assert f"&n={len(PDF)}&" in out["url"]
    assert out["url"].startswith("https://memory.invalid/put/")
    with scoped(org_scope(org)):
        upload = Upload.objects.get(pk=UUID(out["uploadId"]))
    # files-and-storage.md: attachments/org_code/site_code/assessment_year_month/timestamp_name.
    prefix = "attachments/ACME/PUNE/assessment_2025_1/"
    assert upload.key.startswith(prefix)
    stamp, name = upload.key.removeprefix(prefix).split("_", 1)
    assert stamp.isdigit()
    assert len(stamp) == 13
    assert name == "Fuel bill.pdf"
    assert upload.claimed_at is None
    assert memory_storage.objects == {}  # the browser uploads; the server only signs


def test_start_upload_is_audited_and_a_dry_run_saves_nothing(signed_in: SignIn, world: Any) -> None:
    org, site, user = world
    client = signed_in(user)

    preview = start(client, start_body(site), dry=True).json()["result"]
    assert preview["uploadId"] is None
    assert preview["url"] is None
    with scoped(org_scope(org)):
        assert not Upload.objects.exists()

    start(client, start_body(site))
    with scoped(org_scope(org)):
        row = AuditLog.objects.get(module="files")
    assert row.object_type == "uploads"
    assert row.summary == "Started upload Fuel bill.pdf"


@pytest.mark.parametrize(
    ("over", "status", "detail"),
    [
        ({"fileName": ""}, 400, "Missing required fields"),
        ({"questionCode": "Q99"}, 403, "Feature unavailable"),
        ({"fileName": "notes.txt"}, 422, "File type not allowed"),
        ({"fileName": "photo.PNG"}, 200, None),
        ({"size": 0}, 422, "File is empty"),
        ({"size": 5_242_881}, 422, "File size must not exceed 5MB"),
        ({"size": 5_242_880}, 200, None),
        ({"fileName": "a" * 252 + ".pdf"}, 422, "File name is too long"),
    ],
)
def test_start_upload_checks_the_file_on_the_server(
    signed_in: SignIn, world: Any, over: dict[str, Any], status: int, detail: str | None
) -> None:
    _, site, user = world
    response = start(signed_in(user), start_body(site, **over))
    assert response.status_code == status, response.json()
    if detail:
        assert response.json()["detail"] == detail


def test_start_upload_needs_a_reachable_site_of_the_org(signed_in: SignIn, world: Any) -> None:
    org, site, _ = world
    manager = make_user(org, role="manager")
    other_site = make_site(org)
    assign_sites(manager, other_site)
    client = signed_in(manager)
    assert (
        start(client, start_body(site)).json()["detail"] == "You do not have access to this site."
    )
    assert start(client, start_body(site, siteId=str(make_site(make_org()).pk))).status_code == 404


def test_two_uploads_of_one_name_in_one_millisecond_get_their_own_keys(
    signed_in: SignIn, world: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    org, site, user = world
    client = signed_in(user)
    monkeypatch.setattr("files.uploads.time.time_ns", lambda: 1_785_000_000_000 * 1_000_000)

    first = start(client, start_body(site))
    second = start(client, start_body(site))

    assert (first.status_code, second.status_code) == (200, 200)
    with scoped(org_scope(org)):
        keys = sorted(Upload.objects.values_list("key", flat=True))
    assert [k.rsplit("/", 1)[1] for k in keys] == [
        "1785000000000_Fuel bill.pdf",
        "1785000000001_Fuel bill.pdf",
    ]


def test_path_separators_in_the_name_stay_in_the_last_segment(
    signed_in: SignIn, world: Any
) -> None:
    org, site, user = world
    out = start(signed_in(user), start_body(site, fileName="../..\\evil\x07.pdf")).json()["result"]
    with scoped(org_scope(org)):
        key = Upload.objects.get(pk=UUID(out["uploadId"])).key
    assert key.count("/") == 4
    assert key.endswith("_.._.._evil_.pdf")


# Claiming an upload when the entry is saved


def uploaded(
    client: Client, site: Site, store: MemoryStorage, body: bytes = PDF, **over: Any
) -> tuple[str, str]:
    """Starts an upload and does the browser's PUT; returns the upload id and its key."""
    out = start(client, start_body(site, size=len(body), **over)).json()["result"]
    key = out["url"].removeprefix("https://memory.invalid/put/").split("?")[0].replace("%20", " ")
    store.put(key, body, out["headers"]["Content-Type"])
    return out["uploadId"], key


def create(client: Client, site: Site, payload: dict[str, Any], *, dry: bool = False) -> Any:
    body = {"siteId": str(site.pk), "month": 1, "year": YEAR, "questionCode": "Q2"}
    return op(client, "create_entry", {**body, "formPayload": payload}, dry=dry)


def entries(org: Organization) -> list[Entry]:
    with scoped(org_scope(org)):
        return list(Entry.objects.filter(org=org).order_by("created_at", "pk"))


def test_create_entry_keeps_the_claimed_file(
    signed_in: SignIn, world: Any, memory_storage: MemoryStorage
) -> None:
    org, site, user = world
    client = signed_in(user)
    upload_id, key = uploaded(client, site, memory_storage)

    response = create(client, site, q2(supporting_document=upload_id))

    assert response.status_code == 200, response.json()
    (entry,) = entries(org)
    assert entry.file_key == key
    # insert/route.ts:197: the key as supporting_doc; the file field itself never reached it.
    assert entry.info["supporting_doc"] == key
    assert "supporting_document" not in entry.info
    with scoped(org_scope(org)):
        assert Upload.objects.get(pk=UUID(upload_id)).claimed_at is not None


def test_a_dry_run_checks_the_file_and_claims_nothing(
    signed_in: SignIn, world: Any, memory_storage: MemoryStorage
) -> None:
    org, site, user = world
    client = signed_in(user)
    upload_id, key = uploaded(client, site, memory_storage)

    preview = create(client, site, q2(supporting_document=upload_id), dry=True)

    assert preview.status_code == 200, preview.json()
    assert preview.json()["result"]["entries"][0]["info"]["supporting_doc"] == key
    assert entries(org) == []
    with scoped(org_scope(org)):
        assert Upload.objects.get(pk=UUID(upload_id)).claimed_at is None


@pytest.mark.parametrize(
    ("body", "detail"),
    [
        (b"not a pdf at all", "The file's content does not match its type"),
        (None, "Upload not found"),
    ],
)
def test_a_file_that_fails_its_checks_refuses_the_entry(
    signed_in: SignIn, world: Any, memory_storage: MemoryStorage, body: bytes | None, detail: str
) -> None:
    org, site, user = world
    client = signed_in(user)
    upload_id, key = uploaded(client, site, memory_storage, body=body or PDF)
    if body is None:
        memory_storage.delete([key])

    response = create(client, site, q2(supporting_document=upload_id))

    assert response.status_code == 422
    problem = response.json()
    assert problem["detail"] == detail
    assert problem["errors"] == [{"field": "formPayload.supporting_document", "message": detail}]
    assert entries(org) == []


def test_a_stored_object_unlike_its_declaration_is_refused(
    signed_in: SignIn, world: Any, memory_storage: MemoryStorage
) -> None:
    _, site, user = world
    client = signed_in(user)
    upload_id, key = uploaded(client, site, memory_storage)
    memory_storage.put(key, PDF + b"more", "application/pdf")
    detail = create(client, site, q2(supporting_document=upload_id)).json()["detail"]
    assert detail == "The uploaded file does not match its details"


def test_only_the_uploader_claims_an_upload_for_its_own_month(
    signed_in: SignIn, world: Any, memory_storage: MemoryStorage
) -> None:
    org, site, user = world
    upload_id, _ = uploaded(signed_in(user), site, memory_storage, month=2)

    detail = create(signed_in(user), site, q2(supporting_document=upload_id)).json()["detail"]
    assert detail == "The upload belongs to another site or month"

    colleague = make_user(org, role="org_admin")
    other = create(signed_in(colleague), site, q2(supporting_document=upload_id))
    assert other.json()["detail"] == "Upload not found"


def test_an_upload_is_claimed_once(
    signed_in: SignIn, world: Any, memory_storage: MemoryStorage
) -> None:
    _, site, user = world
    client = signed_in(user)
    upload_id, _ = uploaded(client, site, memory_storage)
    assert create(client, site, q2(supporting_document=upload_id)).status_code == 200
    again = create(client, site, q2(supporting_document=upload_id))
    assert again.json()["detail"] == "Upload not found"


def test_a_return_flight_shares_the_file(
    signed_in: SignIn, world: Any, memory_storage: MemoryStorage
) -> None:
    org, site, user = world
    client = signed_in(user)
    upload_id, key = uploaded(client, site, memory_storage)
    payload = q2(
        return_flight="yes",
        origin_airport="BOM",
        destination_airport="LHR",
        supporting_document=upload_id,
    )
    assert create(client, site, payload).status_code == 200

    out, back = entries(org)
    # insert/route.ts:351: the same key on both rows, info and column.
    assert out.file_key == back.file_key == key
    assert back.info["supporting_doc"] == key


# Replacing, keeping and clearing the file on an edit


Update = Callable[..., Any]


@pytest.fixture
def update(django_capture_on_commit_callbacks: Any) -> Update:
    """`update_entry`, running what the save leaves for after its commit (object deletes) as a
    real request does."""

    def call(client: Client, entry: Entry, payload: dict[str, Any], *, dry: bool = False) -> Any:
        body = {
            "entryId": str(entry.pk),
            "questionCode": "Q2",
            "year": YEAR,
            "formPayload": payload,
        }
        with django_capture_on_commit_callbacks(execute=True):
            return op(client, "update_entry", body, dry=dry)

    return call


def saved_with_file(
    client: Client, org: Organization, site: Site, store: MemoryStorage, **payload: Any
) -> tuple[Entry, str]:
    upload_id, key = uploaded(client, site, store)
    assert create(client, site, q2(supporting_document=upload_id, **payload)).status_code == 200
    return entries(org)[0], key


def test_a_new_file_replaces_the_old_and_its_object_goes(
    signed_in: SignIn, world: Any, memory_storage: MemoryStorage, update: Update
) -> None:
    org, site, user = world
    client = signed_in(user)
    entry, old_key = saved_with_file(client, org, site, memory_storage)
    new_id, new_key = uploaded(client, site, memory_storage, fileName="Second.pdf")

    response = update(client, entry, q2(supporting_document=new_id))

    assert response.status_code == 200, response.json()
    (saved,) = entries(org)
    assert saved.file_key == new_key
    # update/route.ts:204: the edit stores the key under the file field, not supporting_doc.
    assert saved.info["supporting_document"] == new_key
    assert "supporting_doc" not in saved.info
    assert old_key not in memory_storage.objects
    assert new_key in memory_storage.objects


def test_an_edit_adds_a_file_to_an_entry_that_had_none(
    signed_in: SignIn, world: Any, memory_storage: MemoryStorage, update: Update
) -> None:
    org, site, user = world
    client = signed_in(user)
    assert create(client, site, q2()).status_code == 200
    (entry,) = entries(org)
    upload_id, key = uploaded(client, site, memory_storage)

    response = update(client, entry, q2(supporting_document=upload_id))

    assert response.status_code == 200, response.json()
    (saved,) = entries(org)
    assert saved.file_key == key
    assert saved.info["supporting_document"] == key


def test_a_new_file_on_an_approved_entry_is_a_change(
    signed_in: SignIn, world: Any, memory_storage: MemoryStorage, update: Update
) -> None:
    org, site, user = world
    client = signed_in(user)
    assert create(client, site, q2()).status_code == 200
    (entry,) = entries(org)
    upload_id, key = uploaded(client, site, memory_storage)

    response = update(client, entry, q2(supporting_document=upload_id))

    assert response.json()["result"]["changed"] is True
    assert entries(org)[0].file_key == key


def test_leaving_the_file_as_it_was_keeps_it(
    signed_in: SignIn, world: Any, memory_storage: MemoryStorage, update: Update
) -> None:
    org, site, user = world
    client = signed_in(user)
    entry, key = saved_with_file(client, org, site, memory_storage)

    response = update(client, entry, q2(consumption=41, supporting_document=key))

    assert response.status_code == 200, response.json()
    assert entries(org)[0].file_key == key
    assert key in memory_storage.objects


def test_clearing_the_file_removes_it(
    signed_in: SignIn, world: Any, memory_storage: MemoryStorage, update: Update
) -> None:
    org, site, user = world
    client = signed_in(user)
    entry, key = saved_with_file(client, org, site, memory_storage)

    preview = update(client, entry, q2(supporting_document=None), dry=True)
    assert preview.status_code == 200
    assert key in memory_storage.objects  # a dry run deletes nothing

    assert update(client, entry, q2(supporting_document=None)).status_code == 200
    (saved,) = entries(org)
    assert saved.file_key is None
    assert "supporting_doc" not in saved.info
    assert key not in memory_storage.objects


def test_an_object_the_way_back_still_uses_stays(
    signed_in: SignIn, world: Any, memory_storage: MemoryStorage, update: Update
) -> None:
    """Today the edit deleted the object the other leg still pointed at, so its download failed
    (a wrong message, fixed): the object goes only when no undeleted entry uses it."""
    org, site, user = world
    client = signed_in(user)
    flight = {"return_flight": "yes", "origin_airport": "BOM", "destination_airport": "LHR"}
    out, key = saved_with_file(client, org, site, memory_storage, **flight)

    assert update(client, out, q2(supporting_document=None, **flight)).status_code == 200

    assert key in memory_storage.objects
    assert entries(org)[1].file_key == key


def test_an_edit_claims_only_an_upload_for_the_entrys_own_month(
    signed_in: SignIn, world: Any, memory_storage: MemoryStorage, update: Update
) -> None:
    org, site, user = world
    client = signed_in(user)
    entry, key = saved_with_file(client, org, site, memory_storage)
    other_month, _ = uploaded(client, site, memory_storage, month=2)

    response = update(client, entry, q2(supporting_document=other_month))

    assert response.json()["detail"] == "The upload belongs to another site or month"
    assert entries(org)[0].file_key == key


# Downloading the file


def document(client: Client, entry: Entry) -> Any:
    return client.get(f"/api/v1/ghg/entries/{entry.pk}/document")


def test_the_document_downloads_through_a_short_link_without_the_timestamps(
    signed_in: SignIn, world: Any, memory_storage: MemoryStorage
) -> None:
    org, site, user = world
    client = signed_in(user)
    entry, _ = saved_with_file(client, org, site, memory_storage)

    response = document(client, entry)

    assert response.status_code == 302
    link = response["Location"]
    assert link.startswith("https://memory.invalid/get/")
    # document/download:57: every leading `digits_` group goes from the name.
    assert "name=Fuel%20bill.pdf" in link
    assert "inline=False" in link
    assert "s=300" in link


def test_a_leading_number_of_the_persons_own_name_goes_too(
    signed_in: SignIn, world: Any, memory_storage: MemoryStorage
) -> None:
    org, site, user = world
    client = signed_in(user)
    upload_id, _ = uploaded(client, site, memory_storage, fileName="2024_invoice.pdf")
    create(client, site, q2(supporting_document=upload_id))
    assert "name=invoice.pdf" in document(client, entries(org)[0])["Location"]


def test_the_document_needs_the_feature_the_site_and_a_file(
    signed_in: SignIn, world: Any, memory_storage: MemoryStorage
) -> None:
    org, site, user = world
    entry, key = saved_with_file(signed_in(user), org, site, memory_storage)

    manager = make_user(org, role="manager")
    assign_sites(manager, make_site(org))
    assert document(signed_in(manager), entry).status_code == 403

    stranger = make_user(make_org(), role="org_admin")
    assert document(signed_in(stranger), entry).json()["detail"] == "Entry not found"

    client = signed_in(user)
    memory_storage.delete([key])
    assert document(client, entry).json()["detail"] == "File not found"

    disable(org, "ghg.scope1")
    assert document(client, entry).json()["detail"] == "Feature unavailable"


def test_an_entry_without_a_file_has_no_document(signed_in: SignIn, world: Any) -> None:
    org, site, user = world
    client = signed_in(user)
    create(client, site, q2())
    assert document(client, entries(org)[0]).json()["detail"] == "File not found"


# The daily cleanup


def test_the_daily_cleanup_removes_only_unclaimed_uploads_older_than_a_day(
    signed_in: SignIn, world: Any, memory_storage: MemoryStorage
) -> None:
    org, site, user = world
    client = signed_in(user)
    _, stale_key = uploaded(client, site, memory_storage)
    fresh_id, fresh_key = uploaded(client, site, memory_storage, fileName="Fresh.pdf")
    entry, claimed_key = saved_with_file(client, org, site, memory_storage)
    with scoped(org_scope(org)):
        Upload.objects.exclude(pk=UUID(fresh_id)).update(
            created_at=timezone.now() - timedelta(hours=25)
        )

    removed = discard_stale_uploads()

    assert removed == 1
    assert stale_key not in memory_storage.objects
    assert {fresh_key, claimed_key} <= set(memory_storage.objects)
    with scoped(org_scope(org)):
        assert set(Upload.objects.values_list("pk", flat=True)) == {
            UUID(fresh_id),
            *Upload.objects.filter(key=claimed_key).values_list("pk", flat=True),
        }
    assert entry.file_key == claimed_key


def test_the_entry_list_names_the_file_so_an_edit_can_keep_it(
    signed_in: SignIn, world: Any, memory_storage: MemoryStorage
) -> None:
    org, site, user = world
    client = signed_in(user)
    _, key = saved_with_file(client, org, site, memory_storage)
    query: dict[str, str | int] = {
        "siteId": str(site.pk),
        "questionCode": "Q2",
        "month": 1,
        "year": YEAR,
    }
    (row,) = client.get("/api/v1/ghg/entries", query).json()["items"]
    assert row["hasFile"] is True
    assert row["fileKey"] == key
    assert row["fileName"] == "Fuel bill.pdf"
