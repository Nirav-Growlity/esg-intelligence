"""The dashboard PDF (dashboard.md O5, O6; ADR 0022; S22, S28): `POST /api/v1/reports/dashboard/pdf`
and the job that prints the print bundle with the dashboard API's own data."""

import json
import re
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from django.conf import settings as django_settings
from django.test import Client
from pytest_django import Settings

from accounts.models import User
from orgs.models import FeatureAccess, Organization
from reports import gotenberg, jobs, storage, tasks
from sites.models import Site, SiteAssignment
from tenancy.scope import scoped
from tests.conftest import post_json
from tests.factories import assign_sites, make_org, make_site, make_user, org_scope
from tests.totals_factories import c_row, q_row

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
URL = "/api/v1/reports/dashboard/pdf"
CY_2025: dict[str, Any] = {"fromYear": 2025, "fromMonth": 1, "toYear": 2025, "toMonth": 12}
PAGE = (
    '<!doctype html><html><head><meta charset="UTF-8"><title>GHG Dashboard</title></head>'
    '<body><div id="root"></div></body></html>'
)


@pytest.fixture
def org() -> Organization:
    return make_org(scope_3_selection="both")


@pytest.fixture
def site(org: Organization) -> Site:
    return make_site(org, name="Pune Plant")


@pytest.fixture
def bucket(monkeypatch: pytest.MonkeyPatch) -> dict[str, bytes]:
    """Object storage as a dict."""
    objects: dict[str, bytes] = {}

    def put(key: str, body: bytes, content_type: str) -> None:
        objects[key] = body

    def signed_url(key: str, file_name: str, seconds: int = 3600) -> tuple[str, datetime]:
        return f"https://files.example/{key}", datetime.now(UTC) + timedelta(seconds=seconds)

    monkeypatch.setattr(storage, "put", put)
    monkeypatch.setattr(storage, "get", objects.get)
    monkeypatch.setattr(storage, "signed_url", signed_url)
    return objects


@pytest.fixture
def deferred(monkeypatch: pytest.MonkeyPatch, bucket: dict[str, bytes]) -> list[str]:
    started: list[str] = []
    monkeypatch.setattr(tasks.run_report_job, "defer", lambda job_id: started.append(job_id))
    return started


@pytest.fixture
def printed(
    monkeypatch: pytest.MonkeyPatch, settings: Settings, tmp_path: Path
) -> list[dict[str, Any]]:
    """A built print bundle in a temporary folder and Gotenberg recording what it was sent."""
    (tmp_path / "index.html").write_text(PAGE, encoding="utf-8")
    (tmp_path / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    settings.REPORT_PRINT_DIR = str(tmp_path)
    calls: list[dict[str, Any]] = []

    def html_to_pdf(index_html: str, **options: Any) -> bytes:
        calls.append({"html": index_html, **options})
        return b"%PDF-1.7 fake"

    monkeypatch.setattr(gotenberg, "html_to_pdf", html_to_pdf)
    return calls


def admin(org: Organization) -> User:
    return make_user(org, role="org_admin")


def turn_off(org: Organization, key: str) -> None:
    with scoped(org_scope(org)):
        FeatureAccess.objects.create(org=org, feature_key=key, state="disabled")


def start(client: Client, **body: Any) -> Any:
    return post_json(client, URL, {**CY_2025, **body})


def status(client: Client, job_id: str) -> Any:
    return client.get(f"/api/v1/reports/jobs/{job_id}")


def embedded(html: str) -> Any:
    match = re.search(r'<script id="report-data" type="application/json">(.*?)</script>', html)
    assert match is not None
    return json.loads(match.group(1))


def problem(response: Any, status_code: int, detail: str) -> None:
    assert response.status_code == status_code
    assert response["Content-Type"] == "application/problem+json"
    assert response.json()["detail"] == detail


# Gates


def test_signed_out_is_401(api: Client) -> None:
    api.get("/api/v1/csrf")

    assert start(api).status_code == 401


@pytest.mark.parametrize("key", ["ghg", "dashboards", "dashboards.ghg"])
def test_the_pdf_needs_the_dashboards_keys(
    signed_in: SignIn, org: Organization, deferred: list[str], key: str
) -> None:
    turn_off(org, key)

    problem(start(signed_in(admin(org))), 403, "Feature unavailable")
    assert deferred == []


def test_a_read_only_login_as_session_is_refused(
    signed_in: SignIn, org: Organization, deferred: list[str]
) -> None:
    staff = make_user(
        None, role="", platform_role="admin", staff_permissions=["organizations.context_switch"]
    )
    client = signed_in(admin(org), as_staff=staff)

    response = start(client)

    assert response.status_code == 403
    assert response.json()["type"] == "impersonation_read_only"
    assert deferred == []


def test_sites_are_checked_as_the_dashboard_checks_them(
    signed_in: SignIn, org: Organization, site: Site, deferred: list[str]
) -> None:
    client = signed_in(admin(org))

    problem(start(client, site=str(uuid.uuid4())), 404, "Site not found in your organization")
    problem(start(client, site="st-abc"), 404, "Invalid or malformed site token")
    elsewhere = make_site(make_org())
    problem(start(client, site=str(elsewhere.pk)), 404, "Site not found in your organization")
    manager = make_user(org, role="manager")
    assign_sites(manager, make_site(org))
    problem(
        start(signed_in(manager), site=str(site.pk)),
        403,
        "You do not have permission to view dashboard data for this site.",
    )
    assert deferred == []


def test_the_period_is_required_and_in_range(
    signed_in: SignIn, org: Organization, deferred: list[str]
) -> None:
    client = signed_in(admin(org))

    assert post_json(client, URL, {"site": "allsites"}).status_code == 422
    assert start(client, fromMonth=13).status_code == 422
    assert start(client, scope3View="other").status_code == 422


# Jobs


def test_start_answers_202_and_defers_the_job(
    signed_in: SignIn, org: Organization, site: Site, deferred: list[str]
) -> None:
    client = signed_in(admin(org))

    response = start(client, site=str(site.pk), scope3View="ghg_protocol")

    assert response.status_code == 202
    job_id = response.json()["jobId"]
    assert deferred == [job_id]
    assert status(client, job_id).json() == {
        "status": "processing",
        "stage": "data",
        "progress": 0,
        "downloadUrl": None,
        "expiresAt": None,
        "fileName": None,
        "message": None,
    }


def test_only_the_requester_reads_the_job(
    signed_in: SignIn, org: Organization, deferred: list[str], printed: list[dict[str, Any]]
) -> None:
    # S28: today any member of the org who knows the id may read it.
    owner = admin(org)
    job_id = start(signed_in(owner)).json()["jobId"]
    jobs.run(job_id)

    colleague = make_user(org, role="org_admin")
    problem(status(signed_in(colleague), job_id), 404, "Job not found")
    problem(
        status(signed_in(make_user(make_org(), role="org_admin")), job_id), 404, "Job not found"
    )
    problem(status(signed_in(owner), "not-a-uuid"), 404, "Job not found")
    body = status(signed_in(owner), job_id).json()
    assert body["status"] == "completed"
    assert body["fileName"] == "dashboard-report.pdf"
    assert (
        body["downloadUrl"] == f"https://files.example/reports/jobs/{job_id}/dashboard-report.pdf"
    )


def test_the_job_prints_one_tall_page_from_the_bundle(
    signed_in: SignIn,
    org: Organization,
    deferred: list[str],
    bucket: dict[str, bytes],
    printed: list[dict[str, Any]],
) -> None:
    job_id = start(signed_in(admin(org))).json()["jobId"]

    jobs.run(job_id)

    [call] = printed
    assert call["single_page"] is True
    assert call["wait_for_ready"] is True
    page = call["page"]
    assert (page.width, page.margin_top, page.margin_bottom) == ("1440px", "20px", "30px")
    assert (page.margin_left, page.margin_right) == ("20px", "20px")
    assert call["assets"] == {"favicon.svg": b"<svg/>"}
    assert call["html"].index('id="report-data"') > call["html"].index('<div id="root">')
    assert bucket[f"reports/jobs/{job_id}/dashboard-report.pdf"] == b"%PDF-1.7 fake"


def test_client_text_is_escaped_in_the_embedded_data(
    signed_in: SignIn, org: Organization, deferred: list[str], printed: list[dict[str, Any]]
) -> None:
    name = '</script><script>alert("x")</script> & Co'
    site = make_site(org, name=name)
    job_id = start(signed_in(admin(org)), site=str(site.pk)).json()["jobId"]

    jobs.run(job_id)

    html = printed[0]["html"]
    assert "<script>alert" not in html
    assert "\\u003C/script\\u003E" in html
    assert "\\u0026 Co" in html
    assert embedded(html)["siteName"] == name


def test_the_figures_are_the_dashboard_apis(
    signed_in: SignIn,
    org: Organization,
    site: Site,
    deferred: list[str],
    printed: list[dict[str, Any]],
) -> None:
    q_row(org, site, "Q1", "10.5", month=5)
    q_row(org, site, "Q4", "4.5", month=6)
    q_row(org, site, "Q19", "2.0", month=6)
    q_row(org, site, "Q9", "5.0", month=7)
    c_row(org, site, "C1", "spend_based_method", "12.0", month=7)
    c_row(org, site, "C1", "average_data_method", "8.0", month=7)
    q_row(org, site, "Q1", "7", year=2024, month=6)
    q_row(org, site, "Q1", "3", year=2026, month=2)
    client = signed_in(admin(org))
    body = {
        "fromYear": 2025,
        "fromMonth": 4,
        "toYear": 2026,
        "toMonth": 3,
        "baselineYear": 2024,
        "scope1ViewMode": "breakdown",
        "scope2ViewMode": "Q19",
    }
    job_id = post_json(client, URL, body).json()["jobId"]

    jobs.run(job_id)

    data = embedded(printed[0]["html"])
    screen = client.get(
        "/api/v1/dashboard/ghg?fromYear=2025&fromMonth=4&toYear=2026&toMonth=3&baselineYear=2024"
    ).json()
    assert data["dashboard"] == screen
    assert data["dashboard"]["current"]["scope1"] == "13.5"
    assert data["dashboard"]["baseline"]["scope1"] == "7"
    assert data["site"] == "allsites"
    assert data["siteName"] is None
    assert data["filters"] == {
        "yearType": "FY",
        "fromYear": 2025,
        "fromMonth": 4,
        "toYear": 2026,
        "toMonth": 3,
        "baselineYear": 2024,
        "emissionType": None,
        "scope1": "breakdown",
        "scope2": "Q19",
    }


def test_the_figures_cover_only_the_requesters_sites(
    signed_in: SignIn,
    org: Organization,
    site: Site,
    deferred: list[str],
    printed: list[dict[str, Any]],
) -> None:
    mine = make_site(org, name="Chakan")
    q_row(org, site, "Q1", "1")
    q_row(org, mine, "Q1", "2")
    manager = make_user(org, role="manager")
    assign_sites(manager, mine)
    job_id = start(signed_in(manager)).json()["jobId"]

    jobs.run(job_id)

    data = embedded(printed[0]["html"])["dashboard"]
    assert data["current"]["scope1"] == "2"
    assert data["sites"] == [{"id": str(mine.pk), "name": "Chakan"}]


def test_a_timeframe_has_no_baseline(
    signed_in: SignIn, org: Organization, deferred: list[str], printed: list[dict[str, Any]]
) -> None:
    body = {"fromYear": 2025, "fromMonth": 2, "toYear": 2025, "toMonth": 5, "baselineYear": 2024}
    job_id = post_json(signed_in(admin(org)), URL, body).json()["jobId"]

    jobs.run(job_id)

    data = embedded(printed[0]["html"])
    assert data["filters"]["yearType"] == "TIMEFRAME"
    assert data["filters"]["baselineYear"] is None
    assert data["dashboard"]["baseline"] is None


def test_an_explicit_year_type_wins_over_the_months(
    signed_in: SignIn, org: Organization, deferred: list[str], printed: list[dict[str, Any]]
) -> None:
    job_id = start(signed_in(admin(org)), yearType="TIMEFRAME").json()["jobId"]

    jobs.run(job_id)

    assert embedded(printed[0]["html"])["filters"]["yearType"] == "TIMEFRAME"


def test_a_feature_turned_off_before_the_build_fails_the_job(
    signed_in: SignIn,
    org: Organization,
    deferred: list[str],
    bucket: dict[str, bytes],
    printed: list[dict[str, Any]],
) -> None:
    job_id = start(signed_in(admin(org))).json()["jobId"]
    turn_off(org, "dashboards.ghg")

    jobs.run(job_id)

    assert printed == []
    saved = json.loads(bucket[f"reports/jobs/{job_id}.json"])
    assert (saved["status"], saved["message"]) == ("error", "Feature unavailable")


def test_a_site_unassigned_before_the_build_fails_the_job(
    signed_in: SignIn,
    org: Organization,
    site: Site,
    deferred: list[str],
    printed: list[dict[str, Any]],
) -> None:
    manager = make_user(org, role="manager")
    assign_sites(manager, site)
    client = signed_in(manager)
    job_id = start(client, site=str(site.pk)).json()["jobId"]
    with scoped(org_scope(org)):
        SiteAssignment.objects.filter(user=manager).delete()

    jobs.run(job_id)

    assert printed == []
    assert status(client, job_id).json()["message"] == (
        "You do not have permission to view dashboard data for this site."
    )


def test_missing_print_files_fail_the_job_with_a_clear_message(
    signed_in: SignIn,
    org: Organization,
    deferred: list[str],
    settings: Settings,
    tmp_path: Path,
) -> None:
    settings.REPORT_PRINT_DIR = str(tmp_path / "nowhere")
    client = signed_in(admin(org))
    job_id = start(client).json()["jobId"]

    jobs.run(job_id)

    body = status(client, job_id).json()
    assert body["status"] == "error"
    assert "bun run build:print" in body["message"]


# One real render, only where the local Gotenberg and a built bundle exist.

BUILT = Path(django_settings.BASE_DIR).parent / "frontend" / "dist-print" / "index.html"


def _gotenberg_up() -> bool:
    try:
        return httpx.get("http://localhost:3000/health", timeout=2).status_code == 200
    except httpx.HTTPError:
        return False


@pytest.fixture
def real_render(settings: Settings) -> None:
    if not BUILT.is_file() or not _gotenberg_up():
        pytest.skip("needs frontend/dist-print and Gotenberg on localhost:3000")
    settings.GOTENBERG_URL = "http://localhost:3000"
    settings.REPORT_PRINT_DIR = str(BUILT.parent)


def test_a_real_render_gives_a_pdf(
    real_render: None,
    signed_in: SignIn,
    org: Organization,
    site: Site,
    deferred: list[str],
    bucket: dict[str, bytes],
) -> None:
    q_row(org, site, "Q1", "10.5")
    q_row(org, site, "Q4", "4.5", month=2)
    q_row(org, site, "Q9", "5.0", month=3)
    job_id = start(signed_in(admin(org)), baselineYear=2024).json()["jobId"]

    jobs.run(job_id)

    pdf = bucket[f"reports/jobs/{job_id}/dashboard-report.pdf"]
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 10_000


# A worker that dies mid-build


def _building_since(bucket: dict[str, bytes], job_id: str, seconds_ago: float) -> None:
    saved = json.loads(bucket[f"reports/jobs/{job_id}.json"])
    saved["startedAt"] = (datetime.now(UTC) - timedelta(seconds=seconds_ago)).isoformat()
    bucket[f"reports/jobs/{job_id}.json"] = json.dumps(saved).encode()


def test_a_build_past_its_limit_reads_as_failed(
    signed_in: SignIn, org: Organization, deferred: list[str], bucket: dict[str, bytes]
) -> None:
    client = signed_in(admin(org))
    job_id = start(client).json()["jobId"]
    _building_since(bucket, job_id, jobs.BUILD_LIMIT_SECONDS + 1)

    body = status(client, job_id).json()

    assert (body["status"], body["message"]) == ("error", "Unable to generate the report.")
    assert json.loads(bucket[f"reports/jobs/{job_id}.json"])["status"] == "processing"


def test_a_build_within_its_limit_is_still_processing(
    signed_in: SignIn, org: Organization, deferred: list[str], bucket: dict[str, bytes]
) -> None:
    client = signed_in(admin(org))
    job_id = start(client).json()["jobId"]
    _building_since(bucket, job_id, jobs.BUILD_LIMIT_SECONDS - 30)

    assert status(client, job_id).json()["status"] == "processing"


def test_a_job_still_queued_is_never_failed_by_age(
    signed_in: SignIn, org: Organization, deferred: list[str], bucket: dict[str, bytes]
) -> None:
    client = signed_in(admin(org))
    job_id = start(client).json()["jobId"]
    saved = json.loads(bucket[f"reports/jobs/{job_id}.json"])
    saved["createdAt"] = (datetime.now(UTC) - timedelta(hours=2)).isoformat()
    bucket[f"reports/jobs/{job_id}.json"] = json.dumps(saved).encode()

    assert status(client, job_id).json()["status"] == "processing"


def test_the_worker_records_when_the_build_started(
    signed_in: SignIn,
    org: Organization,
    deferred: list[str],
    bucket: dict[str, bytes],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    job_id = start(signed_in(admin(org))).json()["jobId"]
    seen: dict[str, Any] = {}

    def build(ctx: jobs.JobContext) -> jobs.Built:
        seen.update(json.loads(bucket[f"reports/jobs/{job_id}.json"]))
        return jobs.Built(b"%PDF", "dashboard-report.pdf", "application/pdf")

    monkeypatch.setitem(jobs.BUILDERS, "dashboard_pdf", build)

    jobs.run(job_id)

    assert "startedAt" in seen
