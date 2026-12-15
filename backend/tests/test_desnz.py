"""The DESNZ flat file reader on made-up workbooks, and the committed mapping profile.

The workbooks are written here as raw xlsx parts, since calamine only reads. The real flat
files are never committed: the profile test runs only when FLAT_DIR points at them.
"""

import io
import json
import os
import zipfile
from decimal import Decimal
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

import pytest
from django.core.management import call_command
from pydantic import ValidationError

from factors import desnz
from factors.desnz import WorkbookError, load_profile, read_flat_file

HEADER = [*desnz.HEADER, "GHG Conversion Factor 2025"]
PREAMBLE: list[list[Any]] = [
    ["UK Government GHG Conversion Factors for Company Reporting"],
    ["Factors by Category"],
    ["Freeze panes are active on this sheet."],
    [],
    ["", "", "Category"],
]
TRAILER: list[list[Any]] = [[], ["", "END"]]
FRONT: list[list[Any]] = [
    ["UK Government GHG Conversion Factors for Company Reporting"],
    ["Version:", 1.0, "Year:", 2025.0],
]


def _column(index: int) -> str:
    name = ""
    index += 1
    while index:
        index, rest = divmod(index - 1, 26)
        name = chr(65 + rest) + name
    return name


def _sheet_xml(rows: list[list[Any]]) -> str:
    out = []
    for r, row in enumerate(rows, start=1):
        cells = []
        for c, value in enumerate(row):
            ref = f"{_column(c)}{r}"
            if value is None or value == "":
                continue
            if isinstance(value, str):
                cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{escape(value)}</t></is></c>')
            else:
                cells.append(f'<c r="{ref}"><v>{value!r}</v></c>')
        out.append(f'<row r="{r}">{"".join(cells)}</row>')
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"<sheetData>{''.join(out)}</sheetData></worksheet>"
    )


def xlsx(sheets: dict[str, list[list[Any]]]) -> bytes:
    main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    names = list(sheets)
    parts = {
        "[Content_Types].xml": (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" '
            'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/'
            'vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            + "".join(
                f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/'
                'vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                for i in range(1, len(names) + 1)
            )
            + "</Types>"
        ),
        "_rels/.rels": (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f'<Relationship Id="rId1" Type="{rel}/officeDocument" Target="xl/workbook.xml"/>'
            "</Relationships>"
        ),
        "xl/workbook.xml": (
            f'<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="{main}" xmlns:r="{rel}">'
            "<sheets>"
            + "".join(
                f'<sheet name="{escape(n)}" sheetId="{i}" r:id="rId{i}"/>'
                for i, n in enumerate(names, start=1)
            )
            + "</sheets></workbook>"
        ),
        "xl/_rels/workbook.xml.rels": (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(
                f'<Relationship Id="rId{i}" Type="{rel}/worksheet" '
                f'Target="worksheets/sheet{i}.xml"/>'
                for i in range(1, len(names) + 1)
            )
            + "</Relationships>"
        ),
    }
    for i, name in enumerate(names, start=1):
        parts[f"xl/worksheets/sheet{i}.xml"] = _sheet_xml(sheets[name])
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path, content in parts.items():
            archive.writestr(path, content)
    return buffer.getvalue()


def row(row_id: str, factor: Any, ghg_unit: str = "kg CO2e") -> list[Any]:
    return [
        row_id,
        "Scope 1",
        "Fuels",
        "Gaseous fuels",
        "Butane",
        "",
        "",
        "tonnes",
        ghg_unit,
        factor,
    ]


def flat(rows: list[list[Any]], preamble: list[list[Any]] = PREAMBLE) -> bytes:
    return xlsx({"Front page": FRONT, "Factors by Category": [*preamble, HEADER, *rows, *TRAILER]})


def refused(data: bytes) -> str:
    with pytest.raises(WorkbookError) as caught:
        read_flat_file(data)
    return caught.value.message


def test_reads_the_header_version_year_and_rows() -> None:
    result = read_flat_file(flat([row("1_100_1000_15_1", 3033.38067), row("1_100_1000_15_2", 2)]))

    assert (result.year, result.version) == (2025, "1.0")
    assert [r.id for r in result.rows] == ["1_100_1000_15_1", "1_100_1000_15_2"]
    first = result.rows[0]
    assert (first.scope, first.level1, first.level3, first.uom, first.ghg_unit) == (
        "Scope 1",
        "Fuels",
        "Butane",
        "tonnes",
        "kg CO2e",
    )
    assert first.factor == Decimal("3033.38067")


def test_the_header_is_found_wherever_the_preamble_ends() -> None:
    result = read_flat_file(flat([row("a_1", 1.5)], preamble=PREAMBLE[:2]))

    assert [r.id for r in result.rows] == ["a_1"]


def test_the_blank_row_and_end_trailer_are_skipped() -> None:
    result = read_flat_file(flat([row("a_1", 1.5), [], row("a_2", 2.5)]))

    assert [r.id for r in result.rows] == ["a_1", "a_2"]


def test_an_empty_factor_is_none() -> None:
    assert read_flat_file(flat([row("a_1", "")])).rows[0].factor is None


@pytest.mark.parametrize(
    ("cell", "digits"),
    [
        (0.1, "0.1"),
        (3033.38067, "3033.38067"),
        (7564.0, "7564"),
        # DESNZ's own formula noise: Excel shows 15 significant digits.
        (0.10107000000000001, "0.10107"),
        (1e-05, "0.00001"),
    ],
)
def test_factors_keep_the_digits_excel_shows(cell: float, digits: str) -> None:
    factor = read_flat_file(flat([row("a_1", cell)])).rows[0].factor

    assert str(factor) == digits


def test_a_non_numeric_factor_is_refused_with_its_row() -> None:
    assert "a_2" in refused(flat([row("a_1", 1.0), row("a_2", "n/a")]))


def test_a_duplicate_id_is_refused() -> None:
    assert "a_1" in refused(flat([row("a_1", 1.0), row("a_1", 2.0)]))


def test_a_missing_sheet_is_refused() -> None:
    message = refused(xlsx({"Factors by Category": [HEADER, row("a_1", 1.0)]}))

    assert "Front page" in message


def test_a_sheet_without_the_header_is_refused() -> None:
    data = xlsx({"Front page": FRONT, "Factors by Category": [["ID", "Scope"], row("a_1", 1)]})

    assert "header" in refused(data)


def test_a_file_that_is_not_a_zip_is_refused() -> None:
    assert ".xlsx" in refused(b"ID,Scope\n1,Scope 1\n")


def test_a_zip_without_a_workbook_is_refused() -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("readme.txt", "hello")

    assert ".xlsx" in refused(buffer.getvalue())


def test_an_upload_over_the_size_cap_is_refused() -> None:
    assert "10 MB" in refused(b"\0" * (desnz.MAX_BYTES + 1))


def test_too_many_entries_are_refused() -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for i in range(desnz.MAX_ENTRIES + 1):
            archive.writestr(f"xl/part{i}.xml", "")

    assert "too many parts" in refused(buffer.getvalue())


def test_a_zip_bomb_is_refused_before_it_is_inflated() -> None:
    buffer = io.BytesIO()
    chunk = b"\0" * (1024 * 1024)
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("xl/workbook.xml", "<workbook/>")
        with archive.open("xl/worksheets/sheet1.xml", "w", force_zip64=True) as part:
            for _ in range(desnz.MAX_UNCOMPRESSED // len(chunk) + 1):
                part.write(chunk)
    data = buffer.getvalue()
    assert len(data) < desnz.MAX_BYTES

    assert "too large once unpacked" in refused(data)


PROFILE = {
    "format": "desnz-flat",
    "generatedFrom": [{"year": 2025, "version": "1.0", "sha256": "ab"}],
    "rows": [
        {
            "id": "1_100_1000_15_1",
            "scope": "Scope 1",
            "level1": "Fuels",
            "level2": "Gaseous fuels",
            "level3": "Butane",
            "level4": "",
            "columnText": "",
            "uom": "tonnes",
            "ghgUnit": "kg CO2e",
            "targets": [
                {
                    "method": "defra",
                    "question": "Q1",
                    "context": "gaseous_fuels_butane",
                    "unit": "tonnes",
                    "unitLabel": "tonnes",
                }
            ],
        }
    ],
}


def test_a_profile_loads_as_immutable_data(tmp_path: Path) -> None:
    path = tmp_path / "profile.json"
    path.write_text(json.dumps(PROFILE), encoding="utf-8")

    profile = load_profile(path)

    assert profile is load_profile(path)
    target = profile.rows[0].targets[0]
    assert (target.question, target.context, target.unit_label) == (
        "Q1",
        "gaseous_fuels_butane",
        "tonnes",
    )
    with pytest.raises(ValidationError):
        target.unit = "kg"  # type: ignore[misc]


def test_a_profile_with_unknown_fields_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "profile.json"
    path.write_text(json.dumps({**PROFILE, "extra": 1}), encoding="utf-8")

    with pytest.raises(ValidationError):
        load_profile(path)


def test_the_committed_profile_loads() -> None:
    profile = load_profile()

    assert profile.format == "desnz-flat"
    assert [s.year for s in profile.generated_from] == [2025, 2026]
    ids = [r.id for r in profile.rows]
    assert len(ids) == len(set(ids))
    assert all(r.targets for r in profile.rows)
    targets = [(t.question, t.context, t.unit) for r in profile.rows for t in r.targets]
    assert len(targets) == len(set(targets))


FLAT_DIR = os.environ.get("FLAT_DIR")


@pytest.mark.skipif(not FLAT_DIR, reason="FLAT_DIR (the DESNZ 2025 and 2026 flat files) not set")
def test_the_committed_profile_is_what_the_flat_files_generate(tmp_path: Path) -> None:
    folder = Path(FLAT_DIR or "")
    out = tmp_path / "profile.json"
    call_command(
        "build_desnz_profile",
        str(folder / "ghg-2025-flat.xlsx"),
        str(folder / "ghg-2026-flat.xlsx"),
        out=out,
        report=tmp_path / "report.md",
        stdout=io.StringIO(),
    )

    assert out.read_text(encoding="utf-8") == desnz.PROFILE_PATH.read_text(encoding="utf-8")


def test_a_zip_that_understates_its_sizes_is_refused() -> None:
    # Declared sizes are what the first check reads; a part that inflates past what it
    # declares must still be stopped before calamine unpacks it.
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("xl/workbook.xml", "<workbook/>")
        archive.writestr("xl/worksheets/sheet1.xml", b"\0" * (4 * 1024 * 1024))
    data = bytearray(buffer.getvalue())
    for signature, offset in ((b"PK\x01\x02", 24), (b"PK\x03\x04", 22)):
        start = data.rfind(signature)
        data[start + offset : start + offset + 4] = (10).to_bytes(4, "little")

    assert refused(bytes(data))
