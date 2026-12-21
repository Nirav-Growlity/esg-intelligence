"""The GHG client-ready report: options, the figures it shows, the deck, the PDF deck and the
routes (`reports.md`, "GHG client-ready options" and "generate"; ADR 0022)."""

import io
import os
import uuid
from collections.abc import Callable
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import httpx
import pytest
from django.db import connection
from django.test import Client, override_settings
from django.test.utils import CaptureQueriesContext
from pptx import Presentation

from accounts.models import User
from orgs.models import FeatureAccess, Organization
from reports import client_ready as cr
from reports import deck_pdf, deck_pptx, gotenberg, jobs, storage, sums
from reports.summary import PROTOCOL_SCOPE, ReportEntry
from sites.models import Site
from tenancy.scope import scoped
from tests.conftest import post_json
from tests.factories import assign_sites, make_org, make_site, make_user, org_scope
from tests.totals_factories import c_row, q_row

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
BASE = "/api/v1/reports/client-ready"
LABEL = "16 Dec 2026, 3:35 pm (Asia/Kolkata)"
TODAY = date(2026, 12, 16)


def diesel(consumption: str, emissions: str) -> dict[str, Any]:
    return {
        "type": "diesel",
        "unit": "litres",
        "consumption": consumption,
        "emissions": Decimal(emissions),
    }


def entry(code: str, site: str, emission: str, scope: str = "1", **info: Any) -> ReportEntry:
    return ReportEntry(
        id=uuid.uuid4(),
        site_id=uuid.uuid5(uuid.NAMESPACE_DNS, site),
        site_name=site,
        question_code=code,
        scope=scope,
        year=2025,
        month=5,
        created_at=datetime(2025, 5, 1, tzinfo=UTC),
        info=info,
        emission=Decimal(emission),
    )


def admin(org: Organization) -> User:
    return make_user(org, role="org_admin")


def seed(org: Organization, a: Site, b: Site) -> None:
    """Two financial years at two sites: Scope 1, 2, 3, Q19 and two GHG Protocol methods."""
    for year, month in ((2024, 5), (2025, 6)):
        q_row(org, a, "Q1", "1.5", year=year, month=month, info=diesel("100", "1.5"))
        q_row(org, b, "Q1", "0.5", year=year, month=month, info=diesel("20", "0.5"))
        q_row(
            org,
            a,
            "Q4",
            "3",
            year=year,
            month=month,
            info={"type": "grid", "unit": "kwh", "consumption": "4000", "emissions": "3"},
        )
        q_row(
            org,
            a,
            "Q19",
            "0.25",
            year=year,
            month=month,
            info={"type": "solar", "unit": "kwh", "consumption": "300", "emissions": "0.25"},
        )
        q_row(
            org,
            b,
            "Q6",
            "2",
            year=year,
            month=month,
            info={"type": "car", "unit": "km", "travel": "900", "emissions": "2"},
        )
        c_row(org, a, "C6", "Spend-based", "4", year=year, month=month)
        c_row(org, a, "C6", "Distance-based", "1", year=year, month=month)


def presentation(org: Organization, sites: list[Site], years: list[int]) -> cr.PresentationData:
    with scoped(org_scope(org)):
        chosen = cr.resolve_sites(org, [s.pk for s in sites], None)
        return cr.build(org, chosen, years, None, LABEL, today=TODAY)


@pytest.fixture
def org() -> Organization:
    return make_org(scope_3_selection="both", company_name="Acme Industries")


@pytest.fixture
def sites(org: Organization) -> list[Site]:
    return [make_site(org, name="Pune Plant"), make_site(org, name="Mumbai Office")]


@pytest.fixture
def seeded(org: Organization, sites: list[Site]) -> cr.PresentationData:
    seed(org, *sites)
    return presentation(org, sites, [2024, 2025])


@pytest.fixture
def no_store(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    seen: dict[str, Any] = {}

    def put(key: str, body: bytes, content_type: str) -> None:
        seen["key"], seen["body"], seen["content_type"] = key, body, content_type

    def put_json(key: str, value: dict[str, Any]) -> None:
        seen.setdefault("json", []).append((key, value))

    def signed_url(key: str, file_name: str, seconds: int = 3600) -> tuple[str, datetime]:
        return f"https://files.example/{key}", datetime(2026, 12, 16, 11, tzinfo=UTC)

    monkeypatch.setattr(storage, "put", put)
    monkeypatch.setattr(storage, "put_json", put_json)
    monkeypatch.setattr(storage, "signed_url", signed_url)
    return seen


# Sources


def test_title_case_keeps_fuel_acronyms_upper() -> None:
    assert cr.title_case("natural_gas-cng") == "Natural Gas CNG"
    assert cr.title_case("  lpg   bottled ") == "LPG Bottled"
    assert cr.title_case(None) == ""


def test_source_identity_joins_the_kinds_else_uses_the_source() -> None:
    assert cr.source_identity({"type": "diesel", "fuel_type": "bio_blend"}) == (
        "diesel|bio_blend",
        "Diesel - Bio Blend",
    )
    assert cr.source_identity({"source_label": "Grid electricity"}) == (
        "Grid electricity",
        "Grid Electricity",
    )
    assert cr.source_identity({}) == ("default", "")


def test_activity_is_the_first_number_with_its_unit() -> None:
    assert cr.activity_metric({"consumption": "40", "unit": "litres"}) == cr.Activity(
        "consumption", "Litres", Decimal("40")
    )
    assert cr.activity_metric({"travel": 12}) == cr.Activity("travel", "Distance", Decimal("12"))
    assert cr.activity_metric({"consumption": "", "no_of_nights": "3"}) == cr.Activity(
        "no_of_nights", "Nights", Decimal("3")
    )
    assert cr.activity_metric({"remark": "x"}) is None


def test_protocol_rows_keep_the_lowest_positive_method_per_site_month() -> None:
    spend = entry("C6", "Pune", "4", PROTOCOL_SCOPE, methodology="Spend-based", emissions="4")
    distance = entry("C6", "Pune", "1", PROTOCOL_SCOPE, methodology="Distance", emissions="1")
    zero = entry("C6", "Pune", "0", PROTOCOL_SCOPE, methodology="Average", emissions="0")

    assert cr.selected_protocol_entries([spend, distance, zero]) == [distance]
    assert cr.selected_protocol_entries([zero]) == []


# Facility contribution


def test_facilities_with_one_name_are_added_together() -> None:
    rows = [
        ("1", entry("Q1", "Pune", "2", emissions="2")),
        ("1", entry("Q1", "Mumbai", "5", emissions="5")),
        ("1", entry("Q1", "Pune", "4", emissions="4")),
        ("2", entry("Q19", "Pune", "9", emissions="9")),
        ("1", entry("Q1", "", "7", emissions="7")),
    ]

    assert sums.client_ready_site_contributions(rows, "defra") == [
        ("Pune", Decimal("6")),
        ("Mumbai", Decimal("5")),
    ]


def test_protocol_rows_count_for_facilities_unless_both_methods_show() -> None:
    rows = [
        ("1", entry("Q1", "Pune", "2", emissions="2")),
        (PROTOCOL_SCOPE, entry("C6", "Pune", "3", PROTOCOL_SCOPE, emissions="3")),
    ]

    assert sums.client_ready_site_contributions(rows, "both") == [("Pune", Decimal("2"))]
    assert sums.client_ready_site_contributions(rows, "ghg_protocol") == [("Pune", Decimal("5"))]


def test_more_than_six_facilities_become_five_and_the_rest() -> None:
    year = cr.YearReport(
        start_year=2025,
        label="FY 2025-26",
        period_label="",
        is_complete=False,
        total_defra=Decimal(0),
        total_ghg_protocol=Decimal(0),
        avoided_emission=Decimal(0),
        scope_totals=(),
        sources=(),
        site_contributions=tuple(cr.SiteContribution(f"S{i}", Decimal(i)) for i in range(1, 8)),
    )

    top = cr.top_contributions(year, "Other Facilities")

    assert [c.site_name for c in top] == ["S7", "S6", "S5", "S4", "S3", "Other Facilities"]
    assert top[-1].emission == Decimal("3")


# Financial years


def test_options_drop_future_months_and_years_before_2021() -> None:
    periods = [(2020, 5), (2021, 2), (2026, 4), (2026, 12), (2027, 1)]

    options = cr.build_financial_year_options(periods, TODAY)

    assert [(o.start_year, o.period_label) for o in options] == [
        (2026, "Apr 2026 to Dec 2026"),
    ]


def test_a_year_is_complete_with_all_twelve_months() -> None:
    whole = [(2024, m) for m in range(4, 13)] + [(2025, m) for m in range(1, 4)]

    (option,) = cr.build_financial_year_options(whole, TODAY)

    assert option.label == "FY 2024-25"
    assert option.is_complete
    assert option.period_label == "Apr 2024 to Mar 2025"
    assert not cr.build_financial_year_options(whole[1:], TODAY)[0].is_complete


def test_options_come_from_counted_entries_with_an_emission(sites: list[Site]) -> None:
    org = make_org(maker_checker_enabled=True)
    sites = [make_site(org), make_site(org)]
    q_row(org, sites[0], "Q1", "1", year=2024, month=5)
    q_row(org, sites[0], "Q1", None, year=2023, month=5)
    q_row(org, sites[0], "Q1", "1", year=2022, month=5, approval_status="pending")
    q_row(org, sites[1], "Q1", "1", year=2021, month=5)

    with scoped(org_scope(org)):
        options = cr.financial_year_options(org, [sites[0].pk], TODAY)

    assert [o.start_year for o in options] == [2024]


def test_file_names_and_the_generated_at_label() -> None:
    assert cr.file_name("Acme & Sons, Ltd.", [2025, 2023], "pptx") == (
        "GHG-Client-Ready-Acme-Sons-Ltd-FY-2023-26.pptx"
    )
    assert cr.file_name("", [2099], "pdf") == "GHG-Client-Ready-Organization-FY-2099-00.pdf"
    long = cr.file_name("A" * 200, [2024], "docx")
    assert long == f"GHG-Client-Ready-{'A' * 130}-FY-2024-25.docx"
    assert cr.generated_at_label(datetime(2026, 9, 1, 0, 5, tzinfo=UTC)) == (
        "1 Sept 2026, 5:35 am (Asia/Kolkata)"
    )


# The report


def test_the_report_has_each_years_totals_sources_and_facilities(
    seeded: cr.PresentationData,
) -> None:
    assert [y.label for y in seeded.years] == ["FY 2024-25", "FY 2025-26"]
    year = seeded.years[0]
    assert year.total_defra == Decimal("7")
    assert year.scope_total("1") == Decimal("2")
    assert year.scope_total("3") == Decimal("2")
    assert year.avoided_emission == Decimal("0.25")

    by_code = {s.question_code: s for s in year.sources}
    assert by_code["Q1"].activity_value == Decimal("120")
    assert by_code["Q1"].emission == Decimal("2")
    assert by_code["Q19"].is_avoided
    assert by_code["C6"].emission == Decimal("1")
    assert [(c.site_name, c.emission) for c in year.site_contributions] == [
        ("Pune Plant", Decimal("4.5")),
        ("Mumbai Office", Decimal("2.5")),
    ]
    assert cr.baseline_change(seeded) == Decimal(0)


def test_one_method_drops_the_other_scope_3(org: Organization, sites: list[Site]) -> None:
    seed(org, *sites)
    with scoped(org_scope(org)):
        chosen = cr.resolve_sites(org, [s.pk for s in sites], None)
        data = cr.build(org, chosen, [2025], "ghg_protocol", LABEL, today=TODAY)

    (year,) = data.years
    assert {s.scope for s in year.sources} == {"1", "2", PROTOCOL_SCOPE}
    assert cr.headline_total(data, year) == year.total_ghg_protocol
    assert cr.scope_figures(data, year)[2] == year.scope_total(PROTOCOL_SCOPE)


def test_the_report_refuses_years_it_cannot_show(org: Organization, sites: list[Site]) -> None:
    seed(org, *sites)
    with scoped(org_scope(org)):
        chosen = cr.resolve_sites(org, [s.pk for s in sites], None)
        for years, message in (
            ([], "Select at least one financial year."),
            ([2021, 2022, 2023, 2024, 2025], "You can select at most 4 financial years."),
            ([2023], "One or more selected financial years have no reportable data."),
        ):
            with pytest.raises(cr.ClientReadyError) as refused:
                cr.build(org, chosen, years, None, LABEL, today=TODAY)
            assert (refused.value.status, refused.value.message) == (400, message)


def test_sites_outside_the_callers_reach_are_refused(org: Organization, sites: list[Site]) -> None:
    other = make_site(make_org(), name="Elsewhere")
    with scoped(org_scope(org)):
        with pytest.raises(cr.ClientReadyError) as refused:
            cr.resolve_sites(org, [sites[0].pk], [sites[1].pk])
        assert refused.value.status == 403
        with pytest.raises(cr.ClientReadyError) as refused:
            cr.resolve_sites(org, [other.pk], None)
        assert refused.value.message == "No accessible sites are available for this report."


# The deck


def test_the_deck_has_every_slide_with_native_charts(seeded: cr.PresentationData) -> None:
    deck = Presentation(io.BytesIO(deck_pptx.render(seeded)))

    slides = list(deck.slides)
    charts = [s for slide in slides for s in slide.shapes if s.has_chart]
    text = "\n".join(
        p.text
        for slide in slides
        for s in slide.shapes
        if s.has_text_frame
        for p in s.text_frame.paragraphs
    )
    # 6 opening slides; per scope 1, 2, 3 and 3 (GHG Protocol) a divider, one source and a
    # summary (12), Scope 3 categories before each Scope 3 (2), avoided emissions after Scope 2
    # (1); per year Scope 3 and totals (4); the trend (1); per year facilities (2); methodology
    # and closing (2).
    assert len(slides) == 30
    assert len(charts) >= 6
    assert "Acme Industries" in text
    assert "FY 2024-25" in text
    assert "FY 2025-26" in text


# The PDF deck


def test_the_pdf_deck_is_one_html_per_sixty_slides(
    seeded: cr.PresentationData, monkeypatch: pytest.MonkeyPatch
) -> None:
    printed: list[tuple[str, dict[str, Any]]] = []
    merged: list[list[bytes]] = []

    def html_to_pdf(index_html: str, **kwargs: Any) -> bytes:
        printed.append((index_html, kwargs))
        return b"%PDF-1.7 part"

    def merge(parts: list[bytes]) -> bytes:
        merged.append(parts)
        return b"%PDF-1.7 whole"

    monkeypatch.setattr(gotenberg, "html_to_pdf", html_to_pdf)
    monkeypatch.setattr(gotenberg, "merge", merge)
    monkeypatch.setattr(deck_pdf, "CHUNK", 10)
    # The backend CI job has no frontend node_modules; the chunking needs no real ECharts.
    monkeypatch.setattr(deck_pdf, "_echarts", lambda: b"/* echarts */")

    assert deck_pdf.render(seeded) == b"%PDF-1.7 whole"

    deck = deck_pdf.slides(seeded)
    assert len(printed) == -(-len(deck) // 10)
    index_html, kwargs = printed[0]
    assert kwargs["page"] == gotenberg.SLIDE
    assert kwargs["wait_for_ready"] is True
    assert set(kwargs["assets"]) == {"deck.css", "deck.js", "echarts.min.js", "growlity-logo.png"}
    assert "Acme Industries" in index_html
    assert 'id="deck-charts"' in index_html
    assert [d["kind"] for d in deck][:6] == [
        "cover",
        "intro",
        "pillars",
        "locations",
        "about",
        "summary",
    ]
    assert deck[-1]["kind"] == "closing"


def test_the_pdf_deck_escapes_what_users_typed(
    org: Organization, monkeypatch: pytest.MonkeyPatch
) -> None:
    site = make_site(org, name="<script>alert(1)</script>")
    q_row(org, site, "Q1", "1", year=2025, month=5, info=diesel("10", "1"))
    data = presentation(org, [site], [2025])

    page = deck_pdf.html(data, deck_pdf.slides(data))

    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page


def _gotenberg_url() -> str | None:
    url = os.environ.get("GOTENBERG_URL", "http://localhost:3000")
    try:
        httpx.get(f"{url.rstrip('/')}/health", timeout=2)
    except httpx.HTTPError:
        return None
    return url


@pytest.mark.skipif(_gotenberg_url() is None, reason="Gotenberg is not reachable")
@pytest.mark.skipif(not deck_pdf.echarts_path().is_file(), reason="ECharts is not installed")
def test_gotenberg_prints_the_pdf_deck(seeded: cr.PresentationData) -> None:
    with override_settings(GOTENBERG_URL=_gotenberg_url()):
        pdf = deck_pdf.render(seeded)

    assert pdf.startswith(b"%PDF")


# Routes


def test_options_list_the_years_for_the_callers_sites(
    signed_in: SignIn, org: Organization, sites: list[Site]
) -> None:
    seed(org, *sites)
    q_row(org, sites[1], "Q1", "1", year=2023, month=5)
    user = make_user(org, role="user")
    assign_sites(user, sites[0])

    response = signed_in(user).get(f"{BASE}/options")

    assert response.status_code == 200
    body = response.json()
    assert [y["startYear"] for y in body["financialYears"]] == [2025, 2024]
    assert body["financialYears"][0] == {
        "startYear": 2025,
        "label": "FY 2025-26",
        "periodLabel": "Jun 2025 to Jun 2025",
        "isComplete": False,
    }
    assert body["scope3Selection"] == "both"

    response = signed_in(user).get(f"{BASE}/options", {"siteIds": str(sites[1].pk)})
    assert response.status_code == 403
    response = signed_in(user).get(f"{BASE}/options", {"siteIds": "nope"})
    assert response.json()["detail"] == "Invalid site selection."


def test_the_routes_need_their_feature(signed_in: SignIn, org: Organization) -> None:
    with scoped(org_scope(org)):
        FeatureAccess.objects.create(
            org=org, feature_key="reports.ghg_client_ready", state="disabled"
        )
    client = signed_in(admin(org))

    assert client.get(f"{BASE}/options").status_code == 403
    body = {"siteIds": None, "financialYears": [2025]}
    assert post_json(client, f"{BASE}/generate", body).status_code == 403


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ({"financialYears": [2025]}, "Invalid input: expected array, received undefined"),
        ({"siteIds": [], "financialYears": [2025]}, "Select at least one site."),
        ({"siteIds": ["x"], "financialYears": [2025]}, "Invalid site selection."),
        (
            {"siteIds": None, "financialYears": [2025], "format": "xlsx"},
            'Invalid option: expected one of "pptx"|"pdf"|"docx"',
        ),
        ({"siteIds": None}, "Invalid input: expected array, received undefined"),
        (
            {"siteIds": None, "financialYears": "2025"},
            "Invalid input: expected array, received string",
        ),
        (
            {"siteIds": None, "financialYears": ["2025"]},
            "Financial year must be a valid year number.",
        ),
        ({"siteIds": None, "financialYears": [2025.5]}, "Financial year must be an integer."),
        (
            {"siteIds": None, "financialYears": [2020]},
            "Financial years prior to FY 2021-22 (start year 2021) are not supported.",
        ),
        ({"siteIds": None, "financialYears": [2099]}, "Future financial years are not supported."),
        ({"siteIds": None, "financialYears": []}, "Select at least one financial year."),
        (
            {"siteIds": None, "financialYears": [2021, 2022, 2023, 2024, 2025]},
            "You can select at most 4 financial years.",
        ),
        (
            {"siteIds": None, "financialYears": [2025], "scope3Selection": "both"},
            'Invalid option: expected one of "defra"|"ghg_protocol"',
        ),
        (
            {"siteIds": None, "financialYears": [2023]},
            "One or more selected financial years have no reportable data.",
        ),
    ],
)
def test_generate_refuses_with_todays_messages(
    signed_in: SignIn,
    org: Organization,
    sites: list[Site],
    body: dict[str, Any],
    message: str,
) -> None:
    seed(org, *sites)

    response = post_json(signed_in(admin(org)), f"{BASE}/generate", body)

    assert response.status_code == 400
    assert response["Content-Type"] == "application/problem+json"
    assert response.json()["detail"] == message


@pytest.mark.parametrize("kind", ["pptx", "pdf"])
def test_generate_stores_the_file_and_links_it(
    signed_in: SignIn,
    org: Organization,
    sites: list[Site],
    no_store: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    kind: str,
) -> None:
    seed(org, *sites)
    monkeypatch.setattr(deck_pdf, "render", lambda data: b"%PDF-1.7 deck")
    body = {"siteIds": [str(sites[0].pk)], "financialYears": [2025, 2024], "format": kind}

    response = post_json(signed_in(admin(org)), f"{BASE}/generate", body)

    assert response.status_code == 200
    name = f"GHG-Client-Ready-Acme-Industries-FY-2024-26.{kind}"
    assert response.json()["fileName"] == name
    assert no_store["key"].startswith(f"reports/temp/{org.pk}/")
    assert no_store["key"].endswith(f"-{name}")
    assert no_store["content_type"] == (deck_pdf if kind == "pdf" else deck_pptx).CONTENT_TYPE
    assert no_store["body"].startswith(b"%PDF" if kind == "pdf" else b"PK")


def test_a_failed_render_is_todays_500(
    signed_in: SignIn,
    org: Organization,
    sites: list[Site],
    no_store: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seed(org, *sites)

    def broken(data: Any) -> bytes:
        raise gotenberg.RenderError("secret detail")

    monkeypatch.setattr(deck_pdf, "render", broken)
    body = {"siteIds": None, "financialYears": [2025], "format": "pdf"}

    response = post_json(signed_in(admin(org)), f"{BASE}/generate", body)

    assert response.status_code == 500
    assert response["Content-Type"] == "application/problem+json"
    assert response.json() == {
        "type": "about:blank",
        "title": "Internal Server Error",
        "status": 500,
        "detail": "Unable to generate the GHG summary report.",
    }
    assert "secret" not in response.content.decode()


@pytest.mark.parametrize("kind", ["pptx", "pdf"])
def test_the_deck_is_rendered_after_the_request_transaction(
    signed_in: SignIn,
    org: Organization,
    sites: list[Site],
    monkeypatch: pytest.MonkeyPatch,
    kind: str,
) -> None:
    """The figures are read in the request's transaction, in the caller's org; the render, the
    upload and the link run after it commits and never touch the database."""
    seed(org, *sites)
    rival = make_org(scope_3_selection="both", company_name="Rival Corp")
    q_row(rival, make_site(rival, name="Rival Works"), "Q1", "9", year=2025, month=6)
    client = signed_in(admin(org))
    outside = len(connection.atomic_blocks)
    queries = CaptureQueriesContext(connection)
    seen: dict[str, Any] = {}
    renderer = deck_pptx if kind == "pptx" else deck_pdf
    real: Callable[[cr.PresentationData], bytes] = renderer.render

    def render(data: cr.PresentationData) -> bytes:
        seen["render"] = (len(connection.atomic_blocks), len(queries.captured_queries))
        seen["data"] = data
        return real(data)

    def html_to_pdf(index_html: str, **kwargs: Any) -> bytes:
        seen["print"] = len(connection.atomic_blocks)
        return b"%PDF-1.7 part"

    def put(key: str, body: bytes, content_type: str) -> None:
        seen["put"] = len(connection.atomic_blocks)

    def signed_url(key: str, file_name: str, seconds: int = 3600) -> tuple[str, datetime]:
        seen["sign"] = (len(connection.atomic_blocks), len(queries.captured_queries))
        return f"https://files.example/{key}", datetime(2026, 12, 16, 11, tzinfo=UTC)

    monkeypatch.setattr(renderer, "render", render)
    monkeypatch.setattr(gotenberg, "html_to_pdf", html_to_pdf)
    monkeypatch.setattr(gotenberg, "merge", lambda parts: b"%PDF-1.7 deck")
    monkeypatch.setattr(deck_pdf, "_echarts", lambda: b"/* echarts */")
    monkeypatch.setattr(storage, "put", put)
    monkeypatch.setattr(storage, "signed_url", signed_url)
    body = {"siteIds": None, "financialYears": [2025, 2024], "format": kind}

    with queries:
        response = post_json(client, f"{BASE}/generate", body)

    assert response.status_code == 200, response.content
    assert seen["render"][0] == outside
    assert seen.get("print", outside) == outside
    assert seen["put"] == outside
    assert seen["sign"] == (outside, seen["render"][1])
    data: cr.PresentationData = seen["data"]
    assert {s.name for s in data.sites} == {"Pune Plant", "Mumbai Office"}
    assert [y.start_year for y in data.years] == [2024, 2025]
    assert data.years[1].total_defra == Decimal("7")
    assert response.json()["fileName"] == f"GHG-Client-Ready-Acme-Industries-FY-2024-26.{kind}"


def test_a_render_failure_after_the_transaction_writes_nothing(
    signed_in: SignIn,
    org: Organization,
    sites: list[Site],
    no_store: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seed(org, *sites)

    def empty(data: Any) -> bytes:
        return b""

    monkeypatch.setattr(deck_pptx, "render", empty)
    body = {"siteIds": None, "financialYears": [2025], "format": "pptx"}

    response = post_json(signed_in(admin(org)), f"{BASE}/generate", body)

    assert response.status_code == 500
    assert response.json()["detail"] == "Unable to generate the GHG summary report."
    assert "key" not in no_store


def test_the_word_report_starts_a_job(
    signed_in: SignIn,
    org: Organization,
    sites: list[Site],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seed(org, *sites)
    started: dict[str, Any] = {}

    def start(who: Any, kind: str, params: dict[str, Any], features: tuple[str, ...]) -> str:
        started.update(kind=kind, params=params, features=features, org=who.org.pk)
        return "job-1"

    monkeypatch.setattr(jobs, "start", start)
    body = {
        "siteIds": None,
        "financialYears": [2025, 2024, 2025],
        "format": "docx",
        "scope3Selection": "defra",
        "locale": "hi-IN",
    }

    response = post_json(signed_in(admin(org)), f"{BASE}/generate", body)

    assert response.status_code == 202
    assert response.json() == {"jobId": "job-1"}
    assert started["kind"] == "client_ready_docx"
    assert started["features"] == ("reports.ghg_client_ready",)
    assert started["org"] == org.pk
    params = started["params"]
    assert params["siteIds"] == [str(s.pk) for s in sites]
    assert params["financialYears"] == [2024, 2025]
    assert params["scope3Selection"] == "defra"
    assert params["locale"] == "hi-IN"
    assert params["generatedAtLabel"].endswith("(Asia/Kolkata)")
