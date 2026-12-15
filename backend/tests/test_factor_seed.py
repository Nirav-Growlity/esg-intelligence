"""The committed B1 export is unpacked into a private folder, not a shared, predictable one."""

import hashlib
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest

from factors import seed


@pytest.fixture(autouse=True)
def fresh_cache() -> Iterator[None]:
    seed.export_dir.cache_clear()
    yield
    seed.export_dir.cache_clear()


def test_the_export_is_unpacked_once_per_process() -> None:
    assert seed.export_dir() == seed.export_dir()


def test_each_unpack_gets_a_fresh_private_folder() -> None:
    first = seed.export_dir()
    seed.export_dir.cache_clear()
    second = seed.export_dir()

    assert first != second
    assert (second / "manifest.json").is_file()


def test_a_planted_folder_at_the_old_shared_path_is_ignored(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The temp directory is swapped for an empty one, so nothing real is touched.
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    digest = hashlib.sha256(seed.ARCHIVE.read_bytes()).hexdigest()[:16]
    planted = tmp_path / f"esg-factor-export-{digest}"
    (planted / "factor-export").mkdir(parents=True)
    (planted / "factor-export" / "planted.txt").write_text("x", encoding="utf-8")
    (planted / ".verified").touch()

    root = seed.export_dir()

    assert not root.is_relative_to(planted)
    assert not (root / "planted.txt").exists()
    assert (root / "manifest.json").is_file()


def test_a_tampered_archive_is_refused_and_leaves_no_folder(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    created: list[Path] = []
    real_mkdtemp = tempfile.mkdtemp

    def tracked(*args: str, **kwargs: str) -> str:
        path = real_mkdtemp(*args, **kwargs)
        created.append(Path(path))
        return path

    def refuse(root: Path) -> None:
        raise ValueError("SHA-256 does not match the manifest")

    monkeypatch.setattr(tempfile, "mkdtemp", tracked)
    monkeypatch.setattr(seed, "verify", refuse)

    with pytest.raises(ValueError, match="SHA-256"):
        seed.export_dir()

    assert created
    assert not any(path.exists() for path in created)
