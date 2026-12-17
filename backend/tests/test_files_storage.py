"""The object storage interface (`files.storage`): the S3 adapter against the local RustFS of
`docker compose`, skipped when it isn't running, and the in-memory adapter the other tests use.
Both answer the same contract."""

import socket
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from uuid import uuid7

import httpx
import pytest

from files.storage import MemoryStorage, S3Storage, Storage


def _rustfs_up() -> bool:
    try:
        socket.create_connection(("127.0.0.1", 9000), timeout=0.5).close()
    except OSError:
        return False
    return True


def _s3() -> S3Storage:
    conf = {
        "endpoint_url": "http://127.0.0.1:9000",
        "public_endpoint_url": "http://127.0.0.1:9000",
        "bucket": "esg-test-files",
        "access_key": "esglocal",
        "secret_key": "esglocalsecret",
        "region": "auto",
    }
    return S3Storage(conf, create_bucket=True, browser_origin=APP)


APP = "http://localhost:5173"


@pytest.fixture(params=["memory", "s3"])
def store(request: pytest.FixtureRequest) -> Iterator[Storage]:
    if request.param == "memory":
        yield MemoryStorage()
        return
    if not _rustfs_up():
        pytest.skip("RustFS is not running on 127.0.0.1:9000")
    yield _s3()


def _key() -> str:
    return f"test/{uuid7()}/a b_é.pdf"


def test_put_get_head_and_delete(store: Storage) -> None:
    key = _key()
    store.put(key, b"%PDF-1.7 hello", "application/pdf")

    assert store.get(key) == b"%PDF-1.7 hello"
    info = store.head(key)
    assert info is not None
    assert info.size == 14
    assert info.content_type == "application/pdf"
    assert store.read_start(key, 4) == b"%PDF"

    store.delete([key])
    assert store.get(key) is None
    assert store.head(key) is None
    assert store.read_start(key, 4) is None


def test_missing_objects_read_as_none(store: Storage) -> None:
    assert store.get("test/none/missing.pdf") is None
    assert store.head("test/none/missing.pdf") is None
    store.delete(["test/none/missing.pdf"])  # deleting what isn't there is not an error


def test_signed_put_then_signed_get(store: Storage) -> None:
    key = _key()
    body = b"%PDF-uploaded"
    link = store.signed_put(key, "application/pdf", len(body), seconds=300)
    assert link.headers == {"Content-Type": "application/pdf", "If-None-Match": "*"}
    if isinstance(store, MemoryStorage):
        store.put(key, body, "application/pdf")
    else:
        response = httpx.put(link.url, content=body, headers=link.headers)
        assert response.status_code == 200

    get_url = store.signed_get(key, "Report 1.pdf", seconds=300)
    if isinstance(store, MemoryStorage):
        assert store.get(key) == b"%PDF-uploaded"
        assert "Report%201.pdf" in get_url
    else:
        response = httpx.get(get_url)
        assert response.content == b"%PDF-uploaded"
        assert "filename*=UTF-8''Report%201.pdf" in response.headers["content-disposition"]
    store.delete([key])


def test_a_signed_link_writes_its_declared_size_once() -> None:
    """The link binds the length and refuses a second write, so the object a claim checked can't
    be swapped or grown through the same link afterwards."""
    if not _rustfs_up():
        pytest.skip("RustFS is not running on 127.0.0.1:9000")
    store = _s3()
    key = _key()
    link = store.signed_put(key, "application/pdf", 14, seconds=300)

    assert httpx.put(link.url, content=b"%PDF-1.7 hello!", headers=link.headers).status_code == 403
    assert httpx.put(link.url, content=b"%PDF-1.7 hello", headers=link.headers).status_code == 200
    assert httpx.put(link.url, content=b"%PDF-1.7 HELLO", headers=link.headers).status_code == 412
    assert store.get(key) == b"%PDF-1.7 hello"
    store.delete([key])


def test_the_local_bucket_lets_the_app_upload_from_the_browser() -> None:
    """The browser PUTs to the signed link from the app's own origin, so RustFS has to answer the
    preflight; production buckets get the same rule from the operator."""
    if not _rustfs_up():
        pytest.skip("RustFS is not running on 127.0.0.1:9000")
    link = _s3().signed_put(_key(), "application/pdf", 14, seconds=300)

    preflight = httpx.options(
        link.url,
        headers={
            "Origin": APP,
            "Access-Control-Request-Method": "PUT",
            "Access-Control-Request-Headers": "content-type,if-none-match",
        },
    )

    assert preflight.headers.get("access-control-allow-origin") == APP


def test_older_than_lists_every_page_under_a_prefix(store: Storage) -> None:
    prefix = f"test/{uuid7()}/"
    keys = [f"{prefix}{n}.txt" for n in range(3)]
    for key in keys:
        store.put(key, b"x", "text/plain")

    future = datetime.now(UTC) + timedelta(minutes=5)
    past = datetime.now(UTC) - timedelta(minutes=5)
    assert sorted(store.keys_older_than(prefix, future)) == keys
    assert list(store.keys_older_than(prefix, past)) == []
    store.delete(keys)
