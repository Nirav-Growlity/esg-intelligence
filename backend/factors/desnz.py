"""The UK DESNZ GHG conversion factors "flat file" workbook, and the committed mapping profile
that ties its rows to today's DEFRA year sets (proposal 5.4, ADR 0014).

The workbook is uploaded by staff, so it is untrusted: the zip container is checked from its
central directory before calamine sees a byte, and every refusal is a `WorkbookError` whose
message can be shown to the user as is.
"""

import datetime as dt
import functools
import io
import math
import re
import zipfile
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel
from python_calamine import CalamineError, CalamineWorkbook

MAX_BYTES = 10 * 1024 * 1024
# The real flat files hold about 35 zip entries and inflate to about 4 MB.
MAX_ENTRIES = 200
MAX_UNCOMPRESSED = 100 * 1024 * 1024

FRONT_SHEET = "Front page"
FACTORS_SHEET = "Factors by Category"
HEADER = (
    "ID",
    "Scope",
    "Level 1",
    "Level 2",
    "Level 3",
    "Level 4",
    "Column Text",
    "UOM",
    "GHG/Unit",
)
FACTOR_HEADER = re.compile(r"GHG Conversion Factor (\d{4})")
# The header sits at row 5 in every published year; the slack allows for an extra banner line.
HEADER_SEARCH_ROWS = 50

PROFILE_PATH = Path(__file__).parent / "mappings" / "desnz-flat.json"

# What calamine returns for a cell.
Cell = int | float | str | bool | dt.date | dt.datetime | dt.time | dt.timedelta


class WorkbookError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


@dataclass(frozen=True)
class FlatRow:
    id: str
    scope: str
    level1: str
    level2: str
    level3: str
    level4: str
    column_text: str
    uom: str
    ghg_unit: str
    factor: Decimal | None


@dataclass(frozen=True)
class FlatFile:
    year: int
    version: str
    rows: list[FlatRow]


def _check_container(data: bytes) -> None:
    if len(data) > MAX_BYTES:
        raise WorkbookError("The file is larger than 10 MB.")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
    except (zipfile.BadZipFile, zipfile.LargeZipFile, ValueError, EOFError) as error:
        raise WorkbookError("The file is not an .xlsx workbook.") from error
    if len(entries) > MAX_ENTRIES:
        raise WorkbookError("The workbook has too many parts to be a DESNZ flat file.")
    if sum(e.file_size for e in entries) > MAX_UNCOMPRESSED:
        raise WorkbookError("The workbook is too large once unpacked.")
    if any(e.flag_bits & 0x1 for e in entries):
        raise WorkbookError("The workbook is encrypted.")
    if "xl/workbook.xml" not in {e.filename for e in entries}:
        raise WorkbookError("The file is not an .xlsx workbook.")
    _inflate_within_cap(data)


def _inflate_within_cap(data: bytes) -> None:
    """Declared sizes can lie, so inflate every part here, in chunks, and stop at the cap
    before calamine unpacks anything."""
    total = 0
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for entry in archive.infolist():
                with archive.open(entry) as part:
                    while chunk := part.read(1024 * 1024):
                        total += len(chunk)
                        if total > MAX_UNCOMPRESSED:
                            raise WorkbookError("The workbook is too large once unpacked.")
    except (zipfile.BadZipFile, EOFError, OSError, ValueError) as error:
        raise WorkbookError("The file is not an .xlsx workbook.") from error


def _text(cell: Cell) -> str:
    if isinstance(cell, str):
        return cell.strip()
    if isinstance(cell, float) and cell.is_integer():
        return str(int(cell))
    return str(cell).strip()


def _factor(cell: Cell, row_id: str) -> Decimal | None:
    if cell == "":
        return None
    # The digits DESNZ publishes are what Excel shows: at most 15 significant digits. Decimal(f)
    # would carry the binary expansion (0.1 -> 0.1000000000000000055...), and even repr keeps
    # the float noise of DESNZ's own formulas (motorbike 0.10107000000000001 is 0.10107).
    if isinstance(cell, float) and math.isfinite(cell):
        return Decimal(format(cell, ".15g"))
    if isinstance(cell, int) and not isinstance(cell, bool):
        return Decimal(cell)
    if isinstance(cell, str):
        try:
            value = Decimal(cell.strip())
        except InvalidOperation:
            value = None
        if value is not None and value.is_finite():
            return value
    raise WorkbookError(f"Row {row_id}: the conversion factor is not a number.")


def _version(front: list[list[Cell]]) -> str:
    for row in front:
        for i, cell in enumerate(row):
            if isinstance(cell, str) and cell.strip().rstrip(":").strip() == "Version":
                value = next((c for c in row[i + 1 :] if c != ""), "")
                if value != "":
                    return str(value).strip() if not isinstance(value, float) else repr(value)
    raise WorkbookError(f"The {FRONT_SHEET!r} sheet has no version.")


def _header(rows: list[list[Cell]]) -> tuple[int, int]:
    for index, row in enumerate(rows[:HEADER_SEARCH_ROWS]):
        cells = [_text(c) for c in row]
        if tuple(cells[: len(HEADER)]) == HEADER and len(cells) > len(HEADER):
            match = FACTOR_HEADER.fullmatch(cells[len(HEADER)])
            if match:
                return index, int(match.group(1))
    raise WorkbookError(f"The {FACTORS_SHEET!r} sheet has no DESNZ flat file header.")


def _sheet(workbook: CalamineWorkbook, name: str) -> list[list[Cell]]:
    if name not in workbook.sheet_names:
        raise WorkbookError(f"The workbook has no {name!r} sheet.")
    return list(workbook.get_sheet_by_name(name).to_python(skip_empty_area=False))


def read_flat_file(data: bytes) -> FlatFile:
    _check_container(data)
    try:
        with CalamineWorkbook.from_filelike(io.BytesIO(data)) as workbook:
            front = _sheet(workbook, FRONT_SHEET)
            rows = _sheet(workbook, FACTORS_SHEET)
    except CalamineError as error:
        raise WorkbookError("The workbook could not be read.") from error

    version = _version(front)
    header, year = _header(rows)
    width = len(HEADER) + 1
    out: list[FlatRow] = []
    seen: set[str] = set()
    for raw in rows[header + 1 :]:
        cells = [*raw, *[""] * (width - len(raw))]
        row_id = _text(cells[0])
        # The trailer (a blank row, then Scope "END") has no ID.
        if not row_id:
            continue
        if row_id in seen:
            raise WorkbookError(f"Row ID {row_id} appears more than once.")
        seen.add(row_id)
        scope, level1, level2, level3, level4, column_text, uom, ghg_unit = (
            _text(c) for c in cells[1 : len(HEADER)]
        )
        out.append(
            FlatRow(
                id=row_id,
                scope=scope,
                level1=level1,
                level2=level2,
                level3=level3,
                level4=level4,
                column_text=column_text,
                uom=uom,
                ghg_unit=ghg_unit,
                factor=_factor(cells[len(HEADER)], row_id),
            )
        )
    if not out:
        raise WorkbookError(f"The {FACTORS_SHEET!r} sheet has no factor rows.")
    return FlatFile(year, version, out)


class _Frozen(BaseModel):
    model_config = ConfigDict(
        frozen=True, extra="forbid", alias_generator=to_camel, populate_by_name=True
    )


class ProfileSource(_Frozen):
    year: int
    version: str
    sha256: str


class ProfileTarget(_Frozen):
    method: Literal["defra"]
    question: str
    context: str
    unit: str
    unit_label: str


class ProfileRow(_Frozen):
    id: str
    scope: str
    level1: str
    level2: str
    level3: str
    level4: str
    column_text: str
    uom: str
    ghg_unit: str
    targets: tuple[ProfileTarget, ...]


class Profile(_Frozen):
    format: Literal["desnz-flat"]
    generated_from: tuple[ProfileSource, ...]
    rows: tuple[ProfileRow, ...]


@functools.cache
def load_profile(path: Path = PROFILE_PATH) -> Profile:
    return Profile.model_validate_json(path.read_bytes())
