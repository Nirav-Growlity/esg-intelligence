"""The client-ready Word report as a report job (ADR 0020; today's route.ts Word branch,
`reports.md` "GHG client-ready Word").

The whole build has 295 s, as today's request had. Labels get the first 150 s; the cover and
the narratives then run side by side, the cover within 240 s of the start. No cover means no
report, with today's message.
"""

import time
import uuid
from concurrent.futures import Future, ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from typing import Final

import structlog

from ghg import entry_rules as rules
from orgs import logo
from reports import access, client_ready
from reports.client_ready import ClientReadyError
from reports.jobs import Built, JobContext, JobFailure, builder
from reports.word import cover, document, labels, narratives
from reports.word.evidence import compile_evidence
from sites.access import reachable_sites

log = structlog.get_logger(__name__)

KIND: Final = "client_ready_docx"
TOTAL_SECONDS: Final = 295.0
LABELS_SECONDS: Final = 150.0
COVER_SECONDS: Final = 240.0
FAILED: Final = "Unable to generate the GHG summary report."


def _site_ids(raw: object) -> list[uuid.UUID] | None:
    if not isinstance(raw, list):
        return None
    try:
        return [uuid.UUID(str(value)) for value in raw]
    except ValueError:
        raise JobFailure("One or more selected sites are not available to this user.") from None


def _locale(raw: object) -> str:
    return labels.normalize_locale(raw if isinstance(raw, str) else "en")


@builder(KIND)
def build(ctx: JobContext) -> Built:
    started = time.monotonic()
    deadline = started + TOTAL_SECONDS
    params = ctx.params
    locale = _locale(params.get("locale"))
    raw_years = params.get("financialYears")
    years = [int(y) for y in raw_years] if isinstance(raw_years, list) else []
    selection = params.get("scope3Selection")
    label = params.get("generatedAtLabel")

    ctx.stage("data", 10)
    with ctx.scope() as (user, org):
        if not rules.feature_on(org, access.CLIENT_READY):
            raise JobFailure("Feature unavailable")
        try:
            reachable = list(
                reachable_sites(user).order_by("created_at").values_list("pk", flat=True)
            )
            sites = client_ready.resolve_sites(org, reachable, _site_ids(params.get("siteIds")))
            data = client_ready.build(
                org,
                sites,
                years,
                selection if isinstance(selection, str) else None,
                label if isinstance(label, str) else client_ready.generated_at_label(),
                compacted=True,
            )
        except ClientReadyError as error:
            raise JobFailure(error.message) from error
        company = org.company_name
        cover_org = cover.CoverOrganization(
            name=company or data.organization.name,
            sector=org.sector,
            sub_sector=org.sub_sector,
            industry=org.industry,
            logo=logo.saved_png(org.company_image, org.org_code),
        )
    evidence = compile_evidence(data)

    ctx.stage("ai", 30)
    translated = labels.translate(locale, deadline_at=started + LABELS_SECONDS)
    now = time.monotonic()
    cover_deadline = min(started + COVER_SECONDS, now + COVER_SECONDS)
    if cover_deadline <= now:
        raise JobFailure(cover.FAILED)
    # Today's Hindi cover brief stays English.
    cover_labels = dict(labels.LABELS_EN) if locale == "hi" else translated
    pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="word-report")
    try:
        cover_job: Future[cover.Cover] = pool.submit(
            cover.generate,
            cover_org,
            [y.label for y in data.years],
            cover_labels,
            deadline_at=cover_deadline,
        )
        narrative_job = pool.submit(
            narratives.generate, evidence, locale=locale, labels=translated, deadline_at=deadline
        )
        try:
            art = cover_job.result(timeout=max(0.0, cover_deadline - time.monotonic()))
            narrative = narrative_job.result(timeout=max(0.0, deadline - time.monotonic()))
        except (cover.CoverError, FutureTimeout) as error:
            raise JobFailure(cover.FAILED) from error
    finally:
        pool.shutdown(wait=False, cancel_futures=True)

    try:
        body = document.render(data, evidence, narrative, art, locale)
    except Exception as error:
        # Today's too-wide table error also reached the user as this message only.
        log.exception("word_report_failed")
        raise JobFailure(FAILED) from error
    if time.monotonic() > deadline:
        # Today the whole request aborted at 295 s with the cover message.
        raise JobFailure(cover.FAILED)

    ctx.stage("save", 90)
    return Built(
        body,
        client_ready.file_name(company, [y.start_year for y in data.years], "docx"),
        document.CONTENT_TYPE,
    )
