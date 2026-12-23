"""The GHG report: preview, PDF and Excel (`reports.md`, "GHG report PDF", "GHG report Excel",
"Calculations"; ADR 0022 for the sums the renderers keep)."""

import io
import json
import os
import shutil
import zipfile
from collections.abc import Callable
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from django.db import connection
from django.test import Client, RequestFactory, override_settings
from django.test.utils import CaptureQueriesContext
from python_calamine import CalamineWorkbook

from accounts.models import User
from factors.models import ChoiceItem, ChoiceList
from orgs.models import FeatureAccess, Organization
from reports import after_commit, columns, ghg_excel, ghg_pdf, gotenberg, storage, summary, sums
from reports.access import Caller
from reports.ghg_report import GhgReport, ReportRequest, build, parse_date
from reports.ghg_report import cards as ghg_cards
from reports.ghg_report import excel_header as ghg_excel_header
from reports.ghg_report import pdf_details as ghg_pdf_details
from reports.ghg_report import pdf_header as ghg_pdf_header
from reports.schemas import DownloadLink
from reports.summary import ReportEntry
from sites.models import Site
from tenancy.scope import scoped
from tests.approvals_requests_factories import staff
from tests.conftest import post_json
from tests.factories import assign_sites, make_entry, make_org, make_site, make_user, org_scope
from tests.protocol_factories import publish_protocol
from tests.test_forms_api import DIESEL, publish
from tests.totals_factories import c_row, q_row

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
BASE = "/api/v1/reports/ghg"
CY_2026 = {"myear": "cy", "start": "2026-01-01", "end": "2026-12-31"}
BODY_2026 = {"locale": "en", "siteId": None, **CY_2026, "exportedAtLabel": "16 Dec 2026, 10:00"}


def preview(client: Client, **query: Any) -> Any:
    return client.get(f"{BASE}/preview", {**CY_2026, **query})


def turn_off(org: Organization, key: str) -> None:
    with scoped(org_scope(org)):
        FeatureAccess.objects.create(org=org, feature_key=key, state="disabled")


def admin(org: Organization) -> User:
    return make_user(org, role="org_admin")


def caller(user: User) -> Caller:
    assert user.org is not None
    return Caller(principal=None, user=user, org=user.org)  # type: ignore[arg-type]


def report_for(user: User, request: ReportRequest | None = None, **kwargs: Any) -> GhgReport:
    assert user.org is not None
    with scoped(org_scope(user.org, user)):
        return build(caller(user), request or ReportRequest(), **kwargs)


def entries(org: Organization) -> list[ReportEntry]:
    with scoped(org_scope(org)):
        return summary.report_entries(org, None, None)


def q1_info(**over: Any) -> dict[str, Any]:
    """40 litres of diesel at 2.51233 kg/l."""
    return {
        "type": "diesel",
        "unit": "litres",
        "consumption": "40",
        "emissionFactor": Decimal("2.51233"),
        "emissionSource": "defra",
        "emissionSourceLabel": "Defra 2025",
        "emissions": Decimal("0.1004932"),
        "remark": "Boiler",
        **over,
    }


def publish_q1(year: int = 2026) -> None:
    year_set = publish("Q1", year, DIESEL)
    types = ChoiceList.objects.get(year_set=year_set, name="field:type")
    ChoiceItem.objects.create(
        choice_list=types, position=0, value="diesel", option={"value": "diesel", "label": "Diesel"}
    )


@pytest.fixture
def org() -> Organization:
    return make_org(scope_3_selection="both", measurement_year="Calendar Year")


@pytest.fixture
def site(org: Organization) -> Site:
    return make_site(org, name="Pune Plant")


@pytest.fixture
def no_render(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Gotenberg and storage replaced; what they were given is kept."""
    seen: dict[str, Any] = {}

    def html_to_pdf(index_html: str, **kwargs: Any) -> bytes:
        seen["html"], seen["kwargs"] = index_html, kwargs
        return b"%PDF-1.7 test"

    def put(key: str, body: bytes, content_type: str) -> None:
        seen["key"], seen["body"], seen["content_type"] = key, body, content_type

    def signed_url(key: str, file_name: str, seconds: int = 3600) -> tuple[str, datetime]:
        seen["file_name"] = file_name
        return f"https://files.example/{key}", datetime(2026, 12, 16, 11, tzinfo=UTC)

    monkeypatch.setattr(gotenberg, "html_to_pdf", html_to_pdf)
    monkeypatch.setattr(storage, "put", put)
    monkeypatch.setattr(storage, "signed_url", signed_url)
    return seen


# Gates


def test_preview_needs_its_feature(signed_in: SignIn, org: Organization) -> None:
    turn_off(org, "reports.ghg.preview")

    response = preview(signed_in(admin(org)))

    assert response.status_code == 403
    assert response["Content-Type"] == "application/problem+json"


def test_downloads_need_their_feature(
    signed_in: SignIn, org: Organization, site: Site, no_render: dict[str, Any]
) -> None:
    q_row(org, site, "Q1", "1.5", year=2026, month=3)
    turn_off(org, "reports.ghg.download")
    client = signed_in(admin(org))

    assert post_json(client, f"{BASE}/pdf", BODY_2026).status_code == 403
    assert client.get(f"{BASE}/xlsx", CY_2026).status_code == 403
    assert post_json(client, f"{BASE}/xlsx", BODY_2026).status_code == 403
    assert preview(client).status_code == 200


def test_signed_out_is_401(api: Client) -> None:
    assert api.get(f"{BASE}/preview").status_code == 401


def test_read_only_login_as_may_look_but_not_download(
    signed_in: SignIn, org: Organization, site: Site, no_render: dict[str, Any]
) -> None:
    q_row(org, site, "Q1", "1.5", year=2026, month=3)
    client = signed_in(admin(org), as_staff=staff("admin"))

    pdf = post_json(client, f"{BASE}/pdf", BODY_2026)
    xlsx = client.get(f"{BASE}/xlsx", CY_2026)

    assert (pdf.status_code, pdf.json()["type"]) == (403, "impersonation_read_only")
    assert (xlsx.status_code, xlsx.json()["type"]) == (403, "impersonation_read_only")
    assert preview(client).status_code == 200
    assert "key" not in no_render


# Request rules


def test_sites_are_cut_to_the_ones_the_caller_reaches(
    signed_in: SignIn, org: Organization, site: Site
) -> None:
    mine = make_site(org, name="Chakan")
    q_row(org, site, "Q1", "5", year=2026, month=3)
    q_row(org, mine, "Q1", "2", year=2026, month=3)
    user = make_user(org, role="manager")
    assign_sites(user, mine)
    client = signed_in(user)

    every = preview(client).json()
    asked = preview(client, siteId=f"{site.pk},{mine.pk}", siteName="Two sites").json()
    other = preview(client, siteId=str(site.pk)).json()

    assert every["siteLabel"] == "All Sites"
    assert every["cards"][0] == {"label": "Total GHG Emissions (DEFRA)", "value": "2"}
    assert asked["cards"][0]["value"] == "2"
    assert asked["siteLabel"] == "Two sites"
    assert other["scopes"] == []
    # An id the caller can't see is labelled like several sites.
    assert other["siteLabel"] == "Select Sites"


def test_one_site_is_labelled_with_its_name_and_address(
    signed_in: SignIn, org: Organization, site: Site
) -> None:
    body = preview(signed_in(admin(org)), siteId=str(site.pk)).json()
    details = [(d["label"], d["value"]) for d in body["details"]]

    assert body["siteLabel"] == "Pune Plant"
    assert body["title"] == "GHG Inventory Report - Pune Plant"
    # Today's English labels, the year line included (generate/route.tsx:212-240).
    assert details[:2] == [
        ("Prepared for:", "Acme Industries"),
        ("Website", "https://acme.example"),
    ]
    assert ("Org Address", "1 Industrial Estate, Pune, Pune, India, 411001") in details
    assert (
        "Site Address",
        "Plot 4, MIDC Chakan, Pune, Pune, Maharashtra, India, 410501.",
    ) in details
    assert ("Reporting Period", "Calendar Year") in details
    assert ("Reporting Period", "Jan 2026 \u2013 Dec 2026") in details
    assert details[-1][0] == "Generated On:"


@pytest.mark.parametrize(
    ("selection", "kept", "card"),
    [
        ("defra", ["1", "3"], "Total GHG Emissions (DEFRA)"),
        ("ghg_protocol", ["1", "3 (GHG Protocol)"], "Total GHG Emissions (GHG Protocol)"),
        ("both", ["1", "3", "3 (GHG Protocol)"], None),
    ],
)
def test_the_scope_3_choice_drops_the_other_method(
    signed_in: SignIn, selection: str, kept: list[str], card: str | None
) -> None:
    org = make_org(scope_3_selection=selection, measurement_year="Calendar Year")
    site = make_site(org)
    q_row(org, site, "Q1", "1", year=2026, month=3)
    q_row(org, site, "Q8", "2", year=2026, month=3)
    c_row(org, site, "C1", "average_data_method", "3", year=2026, month=3)

    body = preview(signed_in(admin(org))).json()
    labels = [c["label"] for c in body["cards"]]

    assert [s["scope"] for s in body["scopes"]] == kept
    assert body["scopes"][0]["questions"][0]["tables"][0]["columns"][-2] == {
        "header": "GHG Emissions (tCO2e)",
        "isNumeric": True,
    }
    assert "Avoided Emissions" in labels
    if card is not None:
        assert labels[0] == card
        assert len([label for label in labels if label.startswith("Total")]) == 1


def test_a_start_after_the_end_is_swapped(signed_in: SignIn, org: Organization) -> None:
    body = preview(signed_in(admin(org)), start="2026-12-31", end="2026-01-01").json()

    assert (body["start"], body["end"]) == ("2026-01-01", "2026-12-31")


def test_dates_read_as_today_does() -> None:
    assert parse_date("2026-02-30") == date(2026, 3, 2)
    assert parse_date("2026-04-01T18:30:00.000Z") == date(2026, 4, 1)
    assert parse_date("2026-13-01") == date(2027, 1, 1)
    assert parse_date("26-01-01") == date(1926, 1, 1)
    assert parse_date("2026-04") is None
    assert parse_date("abc") is None
    assert parse_date("") is None


def test_no_dates_is_the_current_measurement_period(org: Organization) -> None:
    fy_org = make_org(measurement_year="Financial Year")
    cy = report_for(admin(org), today=date(2026, 2, 10))
    fy = report_for(admin(fy_org), today=date(2026, 2, 10))
    asked = report_for(admin(fy_org), ReportRequest(myear="cy"), today=date(2026, 5, 1))

    assert (cy.start, cy.end, cy.measurement_year_label) == (
        date(2026, 1, 1),
        date(2026, 12, 31),
        "Calendar Year",
    )
    assert (fy.start, fy.end, fy.measurement_year_label) == (
        date(2025, 4, 1),
        date(2026, 3, 31),
        "Financial Year",
    )
    assert (asked.start, asked.end) == (date(2026, 1, 1), date(2026, 12, 31))


def test_the_generated_label_is_the_clients_else_utc(org: Organization) -> None:
    now = datetime(2026, 12, 16, 9, 5, tzinfo=UTC)
    user = admin(org)

    assert report_for(user, now=now).generated_at == "16 Dec 2026, 09:05 (UTC)"
    assert report_for(user, ReportRequest(exported_at_label="today"), now=now).generated_at == (
        "today"
    )


# Columns and numbers


def test_a_q1_row_reads_its_form(org: Organization, site: Site) -> None:
    publish_q1()
    make_entry(
        org,
        site,
        question_code="Q1",
        year=2026,
        month=3,
        info=q1_info(),
        emission=Decimal("0.1004932"),
    )
    [entry] = entries(org)
    config = columns.load_config("Q1", 2026)

    headers = [c.header for c in columns.columns("Q1", config)]
    cells = columns.row(entry, config)
    raw = columns.row(entry, config, raw=True)

    created = entry.created_at.astimezone(UTC)
    assert headers == [
        "Date",
        "Entry Period",
        "Site Name",
        "Type",
        "Unit of Measurement",
        "Consumption",
        "Supporting Document",
        "Source",
        "Emission Factor",
        "GHG Emissions (TCO2Eq)",
        "Remarks",
    ]
    assert cells == [
        f"{created.day} - {created:%B} - {created.year}",
        "March - 2026",
        "Pune Plant",
        "Diesel",
        "Litres",
        "40.00000",
        "-",
        "Defra 2025",
        "2.51233",
        "0.10049",
        "Boiler",
    ]
    assert raw[5] == "40"
    assert raw[8] == Decimal("2.51233")
    assert raw[9] == Decimal("0.1004932")


def test_the_unit_label_comes_from_the_start_years_factors(org: Organization) -> None:
    publish_q1()
    config = columns.load_config("Q1", 2026)

    assert columns.unit_label("Q1", q1_info(), config, 2026) == "Litres"
    # Another year's row finds no label under the report's year and shows the unit itself.
    assert columns.unit_label("Q1", q1_info(), config, 2027) == "litres"
    assert columns.unit_label("Q1", q1_info(), None, 2026) == "litres"


def test_a_question_without_a_form_has_the_fixed_columns_only() -> None:
    headers = [c.header for c in columns.columns("Q19", None)]

    assert headers == [
        "Date",
        "Entry Period",
        "Site Name",
        "Source",
        "Emission Factor",
        "GHG Emissions (TCO2Eq)",
        "Remarks",
    ]


def test_excel_and_pdf_question_sums() -> None:
    def entry(emissions: Any, emission: str = "9") -> ReportEntry:
        return ReportEntry(
            id=None,  # type: ignore[arg-type]
            site_id=None,  # type: ignore[arg-type]
            site_name="",
            question_code="Q1",
            scope="1",
            year=2026,
            month=1,
            created_at=datetime(2026, 1, 1, tzinfo=UTC),
            info={} if emissions is ... else {"emissions": emissions},
            emission=Decimal(emission),
        )

    # Rows 1.5 and 2.25 give 3.75 (reports.md, Calculations).
    assert sums.excel_question_total([entry("1.5"), entry("2.25")]) == Decimal("3.75")
    # `??`: an empty string is kept and skipped; `parseFloat` reads a leading number.
    assert sums.excel_question_total([entry(""), entry("4abc"), entry(...)]) == Decimal(13)
    # `||`: 0 and "" fall through to the column; text is 0.
    assert sums.pdf_entry_sum([entry(Decimal(0)), entry(""), entry("x"), entry("1")]) == Decimal(19)


# Excel


def _sheet(content: bytes) -> list[list[Any]]:
    with CalamineWorkbook.from_filelike(io.BytesIO(content)) as book:
        rows: list[list[Any]] = book.get_sheet_by_index(0).to_python()
        return rows


def _value_after(rows: list[list[Any]], label: str) -> Any:
    return next(r[1] for r in rows if r and r[0] == label)


def test_the_workbook_matches_the_engine(signed_in: SignIn, org: Organization, site: Site) -> None:
    publish_q1()
    publish_protocol("C1")
    make_entry(
        org,
        site,
        question_code="Q1",
        year=2026,
        month=3,
        info=q1_info(emissions=Decimal("1234.5")),
        emission=Decimal("1234.5"),
    )
    q_row(org, site, "Q19", "0.25", year=2026, month=3)
    c_row(org, site, "C1", "average_data_method", "120", year=2026, month=3)
    c_row(org, site, "C1", "supplier_specific_method", "80", year=2026, month=3)
    client = signed_in(admin(org))

    response = client.get(f"{BASE}/xlsx", {**CY_2026, "siteId": str(site.pk)})
    rows = _sheet(response.content)
    report = report_for(admin(org), ReportRequest(**CY_2026, site_id=str(site.pk)))
    totals = report.summary.totals
    flat = [str(c) for r in rows for c in r]

    assert response.status_code == 200
    assert response["Content-Type"] == ghg_excel.CONTENT_TYPE
    assert f'filename="ghg-report-2026-{site.pk}.xlsx"' in response["Content-Disposition"]
    assert rows[0][0] == "GHG INVENTORY REPORT"
    assert rows[1][0] == "Pune Plant"
    assert _value_after(rows, "Total GHG Emissions (DEFRA)") == float(totals.total_defra)
    assert _value_after(rows, "Total GHG Emissions (GHG Protocol)") == float(totals.total_protocol)
    assert _value_after(rows, "Avoided Emissions") == float(totals.avoided) == 0.25
    assert _value_after(rows, "  Scope 1") == 1234.5
    assert _value_after(rows, "  Scope 3 (GHG Protocol)") == 80
    assert _value_after(rows, "Sector") == "Manufacturing"
    assert "Total Category Emissions: 200.00000 TCO₂e" in flat
    assert "Total Emissions: 1,234.50000 TCO₂e" in flat
    assert "Methodology: Average Data Method" in flat
    assert "Methodology: Supplier Specific Method" in flat
    assert "Generated by ESGtech  •  " in " ".join(flat)
    # The PDF's category total is the month-wise lowest method.
    assert sums.pdf_question_total(report.summary, "C1", []) == Decimal(80)
    # Numbers stay numbers in the table.
    q1_row = next(r for r in rows if r and r[2] == "Pune Plant" and r[3] == "Diesel")
    assert q1_row[5] == 40
    assert q1_row[9] == 1234.5


def test_the_workbook_posts_too_and_names_the_sheet(signed_in: SignIn, org: Organization) -> None:
    site = make_site(org, name="A very long site name that goes on and on")
    q_row(org, site, "Q1", "1", year=2026, month=3)
    client = signed_in(admin(org))

    response = post_json(client, f"{BASE}/xlsx", {**BODY_2026, "siteId": str(site.pk)})

    query_only = client.post(
        f"{BASE}/xlsx?myear=cy&start=2026-01-01&end=2026-12-31",
        content_type="application/json",
        HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value,
    )
    neither = client.post(f"{BASE}/xlsx", HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value)

    with CalamineWorkbook.from_filelike(io.BytesIO(response.content)) as book:
        assert book.sheet_names == ["A very long site name that g..."]
    assert ghg_excel.sheet_name("a/b:c") == "a-b-c"
    assert query_only.status_code == 200
    assert (neither.status_code, neither.json()["detail"]) == (400, "Invalid request body")
    # ExcelJS wrote `views: [{ySplit: 10}]` without a state: a plain view, nothing frozen.
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert b"<pane" not in archive.read("xl/worksheets/sheet1.xml")


def test_no_rows_is_404(signed_in: SignIn, org: Organization) -> None:
    response = signed_in(admin(org)).get(f"{BASE}/xlsx", CY_2026)

    assert response.status_code == 404
    assert response.json()["detail"] == "No data available for the selected filters"


# PDF


def test_the_pdf_is_stored_and_linked(
    signed_in: SignIn, org: Organization, no_render: dict[str, Any]
) -> None:
    site = make_site(org, name="<b>Pune</b> & Co")
    q_row(org, site, "Q1", "1234.5", year=2026, month=3, info={"emissions": "1234.5"})
    c_row(org, site, "C1", "average_data_method", "120", year=2026, month=3)
    c_row(org, site, "C1", "supplier_specific_method", "80", year=2026, month=3)
    client = signed_in(admin(org))

    response = post_json(client, f"{BASE}/pdf", {**BODY_2026, "siteId": str(site.pk)})
    body, html = response.json(), no_render["html"]

    assert response.status_code == 200, response.content
    assert body["downloadUrl"].startswith(f"https://files.example/reports/temp/report-{org.pk}-")
    assert body["fileName"] == "GHG-Report--b-Pune-b-Co.pdf"
    assert no_render["content_type"] == "application/pdf"
    assert no_render["kwargs"]["page"] == gotenberg.A2_LANDSCAPE
    assert "&lt;b&gt;Pune&lt;/b&gt; &amp; Co" in html
    assert "<b>Pune</b>" not in html
    assert "Total GHG Emissions: 1,234.50000 TCO2Eq" in html
    assert "Total GHG Emissions: 80.00000 TCO2Eq" in html
    assert "methodology: Average Data Method" in html
    assert "Total:: 120.00000 TCO2Eq" in html
    assert "GHG EMISSIONS (TCO2E)" in html
    assert "Standards \u2013 GHG Protocol &amp; ISO 14064" in html
    assert "SITE NAME" in html
    assert "Generated On:: </b>16 Dec 2026, 10:00" in html
    assert "© Growlity Private Limited" in no_render["kwargs"]["footer_html"]


def test_a_failed_render_is_a_problem_without_the_error(
    signed_in: SignIn, org: Organization, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*args: Any, **kwargs: Any) -> bytes:
        raise gotenberg.RenderError("Gotenberg 500: secret detail")

    monkeypatch.setattr(gotenberg, "html_to_pdf", broken)

    response = post_json(signed_in(admin(org)), f"{BASE}/pdf", BODY_2026)

    assert response.status_code == 500
    assert response["Content-Type"] == "application/problem+json"
    assert response.json() == {
        "type": "about:blank",
        "title": "Internal Server Error",
        "status": 500,
        "detail": "The report could not be generated.",
    }
    assert "secret" not in response.content.decode()


def test_the_pdf_is_printed_after_the_request_transaction(
    signed_in: SignIn, org: Organization, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The figures are read in the request's transaction, in the caller's org; Gotenberg, the
    upload and the link run after it commits and never touch the database."""
    site = make_site(org, name="Pune Plant")
    q_row(org, site, "Q1", "1234.5", year=2026, month=3, info={"emissions": "1234.5"})
    rival = make_org(scope_3_selection="both", measurement_year="Calendar Year")
    q_row(rival, make_site(rival, name="Rival Works"), "Q1", "9876.5", year=2026, month=3)
    client = signed_in(admin(org))
    outside = len(connection.atomic_blocks)
    queries = CaptureQueriesContext(connection)
    seen: dict[str, Any] = {}

    def html_to_pdf(index_html: str, **kwargs: Any) -> bytes:
        seen["html"] = index_html
        seen["print"] = (len(connection.atomic_blocks), len(queries.captured_queries))
        return b"%PDF-1.7 test"

    def put(key: str, body: bytes, content_type: str) -> None:
        seen["put"] = (len(connection.atomic_blocks), body)

    def signed_url(key: str, file_name: str, seconds: int = 3600) -> tuple[str, datetime]:
        seen["sign"] = (len(connection.atomic_blocks), len(queries.captured_queries))
        return f"https://files.example/{key}", datetime(2026, 12, 16, 11, tzinfo=UTC)

    monkeypatch.setattr(gotenberg, "html_to_pdf", html_to_pdf)
    monkeypatch.setattr(storage, "put", put)
    monkeypatch.setattr(storage, "signed_url", signed_url)

    with queries:
        response = post_json(client, f"{BASE}/pdf", BODY_2026)

    assert response.status_code == 200, response.content
    assert seen["print"][0] == outside
    assert seen["put"] == (outside, b"%PDF-1.7 test")
    assert seen["sign"] == (outside, seen["print"][1])
    assert "Total GHG Emissions: 1,234.50000 TCO2Eq" in seen["html"]
    assert "9,876.5" not in seen["html"]
    assert "Rival Works" not in seen["html"]
    # Ninja's own JSON, as before.
    assert response["Content-Type"] == "application/json; charset=utf-8"
    assert response.content.startswith(
        f'{{"downloadUrl": "https://files.example/reports/temp/report-{org.pk}-'.encode()
    )
    assert response.content.endswith(
        b'.pdf", "expiresAt": "2026-12-16T11:00:00Z", "fileName": "GHG-Report-All-Sites.pdf"}'
    )


def test_the_after_commit_step_starts_without_its_database_connection(
    monkeypatch: pytest.MonkeyPatch, rf: RequestFactory
) -> None:
    """Outside a test's wrapping transaction the request's connection is closed before the
    render, so none stays held for its length."""
    closed: list[bool] = []
    monkeypatch.setattr(
        after_commit,
        "connection",
        SimpleNamespace(in_atomic_block=False, close=lambda: closed.append(True)),
    )

    def finish() -> DownloadLink:
        assert closed == [True]
        expires = datetime(2026, 12, 16, 11, tzinfo=UTC)
        return DownloadLink(download_url="https://f.example/a", expires_at=expires, file_name="a")

    response = after_commit.AfterCommit(rf.post(f"{BASE}/pdf"), finish).render()

    assert response.status_code == 200
    assert response.content == (
        b'{"downloadUrl": "https://f.example/a", "expiresAt": "2026-12-16T11:00:00Z",'
        b' "fileName": "a"}'
    )


def test_a_failed_upload_is_the_plain_500_problem(
    signed_in: SignIn, org: Organization, no_render: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(key: str, body: bytes, content_type: str) -> None:
        raise RuntimeError("bucket secret")

    monkeypatch.setattr(storage, "put", broken)

    response = post_json(signed_in(admin(org)), f"{BASE}/pdf", BODY_2026)

    assert response.status_code == 500
    assert response["Content-Type"] == "application/problem+json"
    assert response.json() == {
        "type": "about:blank",
        "title": "Internal Server Error",
        "status": 500,
    }


def _gotenberg_url() -> str | None:
    url = os.environ.get("GOTENBERG_URL", "http://localhost:3000")
    try:
        httpx.get(f"{url.rstrip('/')}/health", timeout=2)
    except httpx.HTTPError:
        return None
    return url


@pytest.mark.skipif(_gotenberg_url() is None, reason="Gotenberg is not reachable")
def test_gotenberg_prints_the_report(org: Organization, site: Site) -> None:
    q_row(org, site, "Q1", "1234.5", year=2026, month=3)
    report = report_for(admin(org), ReportRequest(**CY_2026))

    with override_settings(GOTENBERG_URL=_gotenberg_url()):
        pdf = ghg_pdf.render(report)

    assert pdf.startswith(b"%PDF")


# Locales: labels follow the request's locale cookie (today's next-intl config reads the cookie,
# i18n/request.ts), question names and the Excel's fixed German the body's `locale`.

GERMAN_REPORTS = {
    "ghgFile": {
        "title": "THG-Bilanzbericht",
        "preparedFor": "Erstellt für:",
        "scopeEmission": "Emissionen nach Bereich",
        "scopeLabel": "Bereich {scope}",
        "totalGhgEmissions": "THG-Emissionen gesamt",
        "allSites": "Alle Standorte",
        "pdfHeaders": {"siteName": "Standortname"},
        "excelHeaders": {"source": "Quelle"},
    }
}


@pytest.fixture
def german(tmp_path: Path, settings: Any) -> Path:
    shutil.copytree(Path(settings.MESSAGES_DIR) / "en", tmp_path / "en")
    (tmp_path / "de").mkdir()
    (tmp_path / "de" / "reports.json").write_text(json.dumps(GERMAN_REPORTS), encoding="utf-8")
    (tmp_path / "de" / "ghg.json").write_text(
        json.dumps({"questions": {"Q1": {"name": "Stationäre Verbrennung"}}}), encoding="utf-8"
    )
    settings.MESSAGES_DIR = tmp_path
    return tmp_path


def test_pdf_labels_follow_the_ui_locale_with_english_behind(
    german: Path, org: Organization, site: Site
) -> None:
    q_row(org, site, "Q1", "1", year=2026, month=3)
    report = report_for(admin(org), ReportRequest(**CY_2026, locale="de", ui_locale="de"))
    labels = [d.label for d in ghg_pdf_details(report)]
    page, _ = ghg_pdf.html(report)

    assert report.title == "THG-Bilanzbericht - Alle Standorte"
    assert labels[:2] == ["Erstellt für:", "Website"]
    assert "Bereich 1" in [c.label for c in ghg_cards(report)]
    assert "Emissionen nach Bereich" in page
    assert "<h3>Bereich 1</h3>" in page
    assert '<span class="question-total">THG-Emissionen gesamt: ' in page
    assert "STANDORTNAME" in page
    assert "Stationäre Verbrennung" in page
    assert "ERFASSUNGSZEITRAUM" in page


def test_the_pdf_reads_the_cookie_and_names_questions_by_the_body(
    german: Path, signed_in: SignIn, org: Organization, site: Site, no_render: dict[str, Any]
) -> None:
    q_row(org, site, "Q1", "1", year=2026, month=3)
    client = signed_in(admin(org))
    client.cookies["NEXT_LOCALE"] = "de"

    response = post_json(client, f"{BASE}/pdf", BODY_2026)
    html = no_render["html"]

    assert response.status_code == 200, response.content
    assert "THG-Bilanzbericht - Alle Standorte" in html
    assert "Stationäre Verbrennung" not in html


def test_headers_without_a_german_message_use_todays_german_table(
    german: Path, org: Organization
) -> None:
    report = report_for(admin(org), ReportRequest(**CY_2026, locale="de", ui_locale="de"))
    english_body = report_for(admin(org), ReportRequest(**CY_2026, ui_locale="de"))

    assert ghg_pdf_header(report, "Site Name") == "Standortname"
    assert ghg_pdf_header(report, "Facility Name") == "Name der Einrichtung"
    assert ghg_pdf_header(report, "Type of Fuel") == "Fuel Type"
    assert ghg_pdf_header(english_body, "Facility Name") == "Facility Name"
    # The PDF's German table covers only today's header list, which lacks "Fuel Type"
    # (generate/route.tsx:100-148, 180-212); the Excel checks it for every header.
    assert ghg_pdf_header(report, "Fuel Type") == "Fuel Type"
    assert ghg_excel_header(report, "Fuel Type") == "Kraftstoffart"
    assert ghg_excel_header(report, "Source") == "Quelle"
    assert ghg_excel_header(report, "Entry Period") == "Erfassungszeitraum"
    assert ghg_excel_header(report, "consumption") == "Consumption"
    assert ghg_excel_header(english_body, "Entry Period") == "Entry Period"


def test_the_workbook_in_german(
    german: Path, signed_in: SignIn, org: Organization, site: Site
) -> None:
    q_row(org, site, "Q1", "1", year=2026, month=3)
    client = signed_in(admin(org))
    client.cookies["NEXT_LOCALE"] = "de"

    rows = _sheet(client.get(f"{BASE}/xlsx", {**CY_2026, "locale": "de"}).content)
    flat = [str(c) for r in rows for c in r]

    assert rows[0][0] == "THG-BILANZBERICHT"
    assert rows[1][0] == "Alle Standorte"
    assert "ORGANISATIONSDETAILS" in flat
    assert _value_after(rows, "Organisation") == "Acme Industries"
    assert "EMISSIONSZUSAMMENFASSUNG" in flat
    assert "  Bereich 1" in flat
    assert "THG-Gesamtemissionen (DEFRA)" in flat
    assert "Vermiedene Emissionen" in flat
    assert "DETAILLIERTE EMISSIONSDATEN" in flat
    assert "BEREICH 1" in flat
    assert "Stationäre Verbrennung" in flat
    assert any(c.startswith("Gesamtemissionen: ") for c in flat)
    assert "Erfassungszeitraum" in flat
    assert "Erstellt von ESGtech  •  " in " ".join(flat)


def test_an_english_body_keeps_the_fixed_excel_labels_english(
    german: Path, signed_in: SignIn, org: Organization, site: Site
) -> None:
    q_row(org, site, "Q1", "1", year=2026, month=3)
    client = signed_in(admin(org))
    client.cookies["NEXT_LOCALE"] = "de"

    rows = _sheet(client.get(f"{BASE}/xlsx", CY_2026).content)
    flat = [str(c) for r in rows for c in r]

    assert rows[0][0] == "THG-BILANZBERICHT"
    assert "ORGANIZATION DETAILS" in flat
    assert "Total GHG Emissions (DEFRA)" in flat
    assert "  Bereich 1" in flat
