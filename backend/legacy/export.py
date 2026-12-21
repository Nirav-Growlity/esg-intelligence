"""Reading a B4 legacy export folder (format in `docs/legacy-export-format.md`).

The folder holds client data and lives outside every repository (`LEGACY_EXPORT_DIR`). It is
checked before anything is read: the run finished, the format is the one this code reads, and
every table file has the row count and SHA-256 the manifest states.
"""

import hashlib
import json
from collections.abc import Iterator
from dataclasses import dataclass
from decimal import Decimal
from functools import cached_property
from pathlib import Path
from typing import Any, Final
from zoneinfo import ZoneInfo

FORMAT: Final = "esgtech-legacy-export/1"
TABLES: Final = (
    "organizations",
    "organization_feature_access",
    "growlity_admin_role",
    "growlity_admin_user_permission",
    "users",
    "account",
    "sites",
    "entries",
    "ghg_protocol_entries",
    "site_fuel_cv_overrides",
    "site_operational_metrics",
    "org_intensity_metrics",
    "notifications",
    "admin_change_requests",
    "admin_org_access_requests",
    "login_logs",
    "audit_logs",
    # Every line of today's archive files (`audit_log_archives` names them): history rows like
    # `audit_logs`, re-archived here with `archive_audit_log` after the import.
    "audit_logs_archived",
)
TOTALS: Final = (
    "ghg-detail-by-scope-question-site-month.json",
    "ghg-monthly-by-site.json",
    "ghg-totals-by-org-financial-year.json",
)
ENVIRONMENTS: Final = ("local", "development", "staging", "production")

Row = dict[str, Any]


class ExportInvalid(Exception):
    pass


def _loads(text: str) -> Any:
    # Decimals keep the digits JavaScript printed (ADR 0016); ints stay ints.
    return json.loads(text, parse_float=Decimal)


@dataclass(frozen=True)
class Export:
    folder: Path

    @cached_property
    def manifest(self) -> dict[str, Any]:
        path = self.folder / "manifest.json"
        if not (self.folder / "complete.json").is_file() or not path.is_file():
            raise ExportInvalid(f"{self.folder} is not a finished export (no complete.json)")
        manifest: dict[str, Any] = _loads(path.read_text(encoding="utf-8"))
        if manifest.get("format") != FORMAT:
            raise ExportInvalid(f"format {manifest.get('format')!r}, expected {FORMAT!r}")
        if manifest.get("environment") not in ENVIRONMENTS:
            raise ExportInvalid(
                f"environment {manifest.get('environment')!r} is not one of {ENVIRONMENTS}"
            )
        missing = [t for t in TABLES if t not in manifest.get("tables", {})]
        if missing:
            raise ExportInvalid(f"tables missing from the manifest: {', '.join(missing)}")
        # Table names become file names; only the known ones are read.
        unknown = [t for t in manifest["tables"] if t not in TABLES]
        if unknown:
            raise ExportInvalid(f"tables this format doesn't have: {', '.join(map(str, unknown))}")
        return manifest

    @property
    def environment(self) -> str:
        return str(self.manifest["environment"])

    @property
    def zone(self) -> ZoneInfo:
        return ZoneInfo(self.manifest["timeZone"])

    def verify(self) -> None:
        """Every table file matches its manifest line; raises on the first that doesn't."""
        for table, stated in self.manifest["tables"].items():
            path = self._path(table)
            digest = hashlib.sha256()
            lines = 0
            with path.open("rb") as f:
                for line in f:
                    digest.update(line)
                    lines += bool(line.strip())
            if digest.hexdigest() != stated["sha256"] or lines != stated["rows"]:
                raise ExportInvalid(
                    f"{path.name}: {lines} rows, sha256 {digest.hexdigest()[:12]}…; the manifest "
                    f"says {stated['rows']} rows, {str(stated['sha256'])[:12]}…"
                )

    def _path(self, table: str) -> Path:
        path = self.folder / "tables" / f"{table}.jsonl"
        if not path.is_file():
            raise ExportInvalid(f"{path} is missing")
        return path

    def rows(self, table: str) -> Iterator[Row]:
        for line in self.lines(table):
            yield _loads(line)

    def lines(self, table: str) -> Iterator[str]:
        """The rows as their exported text, for copying without re-printing a number."""
        with self._path(table).open(encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    yield line if line.endswith("\n") else line + "\n"

    def totals(self, name: str) -> list[Row]:
        rows: list[Row] = _loads((self.folder / "totals" / name).read_text(encoding="utf-8"))[
            "rows"
        ]
        return rows
