"""The B1 form and factor export, committed as seed data (build plan, bridge tasks).

The archive holds today's getFormConfig / getGhgFormConfig output for every method, question,
year and option combination, CEA rows and form versions, exported from the dev database. It
holds no org or user data (checked 2026-12-15). Re-run B1 against the environment going live
before cut-over (M11) and pass that folder to the importer instead.
"""

import atexit
import functools
import hashlib
import json
import shutil
import tarfile
import tempfile
from pathlib import Path

ARCHIVE = Path(__file__).with_name("factor-export-2026-12-15.tar.xz")


def verify(export_dir: Path) -> None:
    """Every file the manifest lists exists with its SHA-256; raises otherwise."""
    manifest = json.loads((export_dir / "manifest.json").read_text(encoding="utf-8"))
    for entry in manifest["files"]:
        path = export_dir / entry["file"]
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != entry["sha256"]:
            raise ValueError(f"{entry['file']}: SHA-256 does not match the manifest")


@functools.cache
def export_dir() -> Path:
    """The committed export, unpacked and verified once per process into a private folder.

    The folder is new and owner-only (`mkdtemp`), so nothing planted beforehand can be in it and
    parallel test workers never share one; it goes at exit. A shared path trusted through a
    marker file would give both up."""
    target = Path(tempfile.mkdtemp(prefix="esg-factor-export-"))
    atexit.register(shutil.rmtree, target, ignore_errors=True)
    try:
        with tarfile.open(ARCHIVE, "r:xz") as tar:
            tar.extractall(target, filter="data")
        root = target / "factor-export"
        verify(root)
    except BaseException:
        shutil.rmtree(target, ignore_errors=True)
        raise
    return root
