"""The publication workflow (ADR 0013): a set goes from draft to published only through a
second staff member, and an imported workbook produces a reviewable diff."""

import hashlib
import math
from collections.abc import Callable, Mapping
from decimal import Decimal
from typing import Any

import pytest
from django.test import Client
from hypothesis import given
from hypothesis import strategies as st

from accounts.models import PlatformRole, User
from audit.models import AuditLog
from factors import desnz, lookup
from factors.models import (
    Factor,
    FactorDataset,
    FactorImport,
    FactorUnit,
    FactorYearSet,
    WorkbookUpload,
    YearSetStatus,
)
from factors.publication import js_round, multiply, variance
from files.storage import MemoryStorage
from tenancy.scope import Scope, scoped
from tests.conftest import post_json
from tests.factories import make_set, make_user
from tests.test_desnz import flat, row

pytestmark = pytest.mark.django_db

Factors = Mapping[str, Mapping[str, tuple[str, Mapping[str, tuple[str, str | None]]]]]

Q1_2025: Factors = {
    "liquid_fuels.diesel": {
        "litres": ("litres", {"defra_v_1_0": ("Defra v 1.0", "2.51279")}),
        "tonnes": ("tonnes", {"defra_v_1_0": ("Defra v 1.0", "3203.0"), "other": ("Other", None)}),
    },
    "gaseous_fuels.butane": {"tonnes": ("tonnes", {"defra_v_1_0": ("Defra v 1.0", "0.512")})},
}


def staff(*grants: str, role: str = PlatformRole.ADMIN) -> User:
    return make_user(None, role="", platform_role=role, staff_permissions=list(grants))


def maker() -> User:
    return staff("emission_factors.view", "emission_factors.manage", "emission_factors.approve")


def client_for(user: User) -> Client:
    client = Client(enforce_csrf_checks=True)
    with scoped(Scope(kind="auth")):
        client.force_login(user)
    client.get("/api/v1/csrf")
    return client


def op(client: Client, action: str, body: dict[str, Any], dry_run: bool = False) -> Any:
    query = "?dryRun=true" if dry_run else ""
    return post_json(client, f"/api/v1/factors/{action}{query}", body)


def start(client: Client, year: int = 2025, **extra: Any) -> Any:
    response = op(
        client, "start_draft", {"method": "defra", "questionCode": "Q1", "year": year, **extra}
    )
    assert response.status_code == 200, response.json()
    return response.json()["result"]["id"]


def factors_of(set_id: Any) -> list[tuple[str, str, str, int, Decimal | None]]:
    rows = Factor.objects.filter(unit__year_set_id=set_id).order_by(
        "unit__context_position", "unit__unit_position", "position"
    )
    return [
        (f.unit.context_key, f.unit.unit_key, f.source_key, f.position, f.factor)
        for f in rows.select_related("unit")
    ]


@pytest.fixture
def published() -> FactorYearSet:
    return make_set("Q1", 2025, Q1_2025)


# Rounding --------------------------------------------------------------------------------


def test_js_round_sends_halves_towards_positive_infinity() -> None:
    assert js_round(Decimal("2.5")) == 3
    assert js_round(Decimal("-2.5")) == -2
    assert js_round(Decimal("-2.6")) == -3


def test_the_multiplier_rounds_to_eight_decimals_with_todays_digits() -> None:
    # factors.md, "Clone multiplier": 0.512 x 1.025 = 0.5248.
    assert str(multiply(Decimal("0.512"), Decimal("1.025"))) == "0.5248"
    assert str(multiply(Decimal("10"), Decimal("1"))) == "10"
    assert str(multiply(Decimal("0.123456789"), Decimal("1.1"))) == "0.13580247"


def test_variance_is_todays_one_decimal_percent() -> None:
    # factors.md, "Import variance".
    assert variance(Decimal("0.5"), Decimal("0.56")) == Decimal(12)
    assert variance(Decimal("0.5"), Decimal("0.54")) == Decimal(8)
    assert variance(Decimal(0), Decimal(1)) is None
    assert variance(None, Decimal(1)) is None


@given(
    factor=st.decimals(min_value=0, max_value=100_000, places=6, allow_nan=False),
    multiplier=st.decimals(min_value=Decimal("0.5"), max_value=2, places=3, allow_nan=False),
)
def test_the_multiplier_matches_javascript_unless_float_error_crosses_a_half(
    factor: Decimal, multiplier: Decimal
) -> None:
    # Today: Math.round(f * m * 1e8) / 1e8 on doubles. Decimal is exact, so the two can only
    # differ where the double product lands on the other side of a .5 tie.
    javascript = math.floor(float(factor) * float(multiplier) * 1e8 + 0.5) / 1e8
    exact = factor * multiplier * Decimal(100_000_000)
    near_tie = abs(exact - exact.to_integral_value() - Decimal("0.5")) < Decimal("1e-6") or abs(
        exact - exact.to_integral_value() + Decimal("0.5")
    ) < Decimal("1e-6")
    if not near_tie:
        assert multiply(factor, multiplier) == Decimal(repr(javascript))


# Drafts ----------------------------------------------------------------------------------


def test_a_draft_copies_the_set_in_effect_in_order(published: FactorYearSet) -> None:
    alice = maker()
    draft_id = start(client_for(alice))
    draft = FactorYearSet.objects.get(pk=draft_id)
    assert (draft.status, draft.revision, draft.base_set_id) == ("draft", 2, published.pk)
    assert draft.contributors == [str(alice.pk)]
    assert factors_of(draft_id) == factors_of(published.pk)
    # The lookup still serves the published set.
    resolved = lookup.resolve("defra", "Q1", 2025)
    assert resolved is not None
    assert resolved.year_set_id == published.pk


def test_a_new_year_draft_starts_from_the_latest_earlier_set(published: FactorYearSet) -> None:
    draft = FactorYearSet.objects.get(pk=start(client_for(maker()), year=2026))
    assert (draft.year, draft.revision, draft.base_set_id) == (2026, 1, published.pk)


def test_the_multiplier_applies_to_every_factor_and_leaves_nulls(
    published: FactorYearSet,
) -> None:
    draft_id = start(client_for(maker()), multiplier="1.025")
    values = {(c, u, s): f for c, u, s, _, f in factors_of(draft_id)}
    assert values[("gaseous_fuels.butane", "tonnes", "defra_v_1_0")] == Decimal("0.5248")
    assert values[("liquid_fuels.diesel", "tonnes", "other")] is None


def test_nan_multiplier_is_refused(published: FactorYearSet) -> None:
    response = op(
        client_for(maker()),
        "start_draft",
        {"method": "defra", "questionCode": "Q1", "year": 2025, "multiplier": "NaN"},
    )
    assert response.status_code == 422


def test_only_one_draft_per_year_is_open(published: FactorYearSet) -> None:
    client = client_for(maker())
    start(client)
    again = op(client, "start_draft", {"method": "defra", "questionCode": "Q1", "year": 2025})
    assert again.status_code == 409


def test_a_year_after_this_one_is_refused(published: FactorYearSet) -> None:
    response = op(
        client_for(maker()), "start_draft", {"method": "defra", "questionCode": "Q1", "year": 2999}
    )
    assert response.status_code == 422


def test_a_dry_run_start_leaves_nothing(published: FactorYearSet) -> None:
    response = op(
        client_for(maker()),
        "start_draft",
        {"method": "defra", "questionCode": "Q1", "year": 2025},
        dry_run=True,
    )
    assert response.status_code == 200
    assert response.json()["result"]["id"] is None
    assert not FactorYearSet.objects.filter(status="draft").exists()


def edit(client: Client, draft_id: Any, **change: Any) -> Any:
    body = {"contextKey": "gaseous_fuels.butane", "unitKey": "tonnes", "sourceKey": "defra_v_1_0"}
    return op(client, "edit_draft", {"draftId": draft_id, "changes": [{**body, **change}]})


def test_editing_a_draft_records_the_change_and_a_dataset(published: FactorYearSet) -> None:
    client = client_for(maker())
    draft_id = start(client)
    response = edit(client, draft_id, factor="0.6", name="Defra v 1.1")
    assert response.status_code == 200, response.json()
    factor = Factor.objects.get(
        unit__year_set_id=draft_id, unit__context_key="gaseous_fuels.butane"
    )
    assert (factor.factor, factor.name) == (Decimal("0.6"), "Defra v 1.1")
    assert factor.dataset.status == "draft"
    with scoped(Scope(kind="platform")):
        log = AuditLog.objects.filter(module="emission_factors", action="update").get()
    assert log.org_id is None
    assert "tonnes Defra v 1.0 0.512 → 0.6" in log.summary


def test_an_empty_source_name_is_refused(published: FactorYearSet) -> None:
    client = client_for(maker())
    response = edit(client, start(client), name="   ")
    assert response.status_code == 422
    assert response.json()["detail"] == "Source name cannot be empty"


def test_an_edit_that_changes_nothing_is_refused(published: FactorYearSet) -> None:
    client = client_for(maker())
    response = edit(client, start(client), factor="0.512")
    assert response.status_code == 422
    assert response.json()["type"] == "no_change"


# Two people ------------------------------------------------------------------------------


def approver() -> User:
    return staff("emission_factors.view", "emission_factors.approve")


def test_a_set_is_published_only_through_a_second_person(published: FactorYearSet) -> None:
    alice, bob = client_for(maker()), client_for(approver())
    draft_id = start(alice)
    edit(alice, draft_id, factor="0.6")

    assert op(alice, "approve", {"draftId": draft_id}).status_code == 403
    assert op(bob, "publish", {"draftId": draft_id}).status_code == 409  # not approved yet
    assert op(bob, "approve", {"draftId": draft_id}).status_code == 200
    assert op(alice, "publish", {"draftId": draft_id}).status_code == 403
    assert op(bob, "publish", {"draftId": draft_id}).status_code == 200

    published.refresh_from_db()
    draft = FactorYearSet.objects.get(pk=draft_id)
    assert (published.status, draft.status) == ("superseded", "published")
    resolved = lookup.resolve("defra", "Q1", 2025)
    assert resolved is not None
    assert resolved.factors["gaseous_fuels.butane"]["tonnes"]["source"]["defra_v_1_0"][
        "factor"
    ] == Decimal("0.6")
    assert FactorDataset.objects.get(pk=str(draft.edit_dataset_id)).status == "published"


def test_super_admin_cannot_approve_their_own_draft(published: FactorYearSet) -> None:
    boss = client_for(staff(role=PlatformRole.SUPER_ADMIN))
    draft_id = start(boss)
    assert op(boss, "approve", {"draftId": draft_id}).status_code == 403


def test_an_edit_after_approval_sends_the_draft_back(published: FactorYearSet) -> None:
    alice, bob = client_for(maker()), client_for(approver())
    draft_id = start(alice)
    op(bob, "approve", {"draftId": draft_id})
    edit(alice, draft_id, factor="0.7")
    assert FactorYearSet.objects.get(pk=draft_id).approved_by is None
    assert op(bob, "publish", {"draftId": draft_id}).status_code == 409


def test_an_approver_who_edited_cannot_approve(published: FactorYearSet) -> None:
    alice = client_for(maker())
    carol_user = maker()
    carol = client_for(carol_user)
    draft_id = start(alice)
    edit(carol, draft_id, factor="0.7")
    assert op(carol, "approve", {"draftId": draft_id}).status_code == 403


def test_a_draft_goes_stale_when_its_year_is_published_meanwhile(
    published: FactorYearSet,
) -> None:
    alice, bob = client_for(maker()), client_for(approver())
    draft_id = start(alice, year=2026)
    op(bob, "approve", {"draftId": draft_id})
    make_set("Q1", 2026, Q1_2025, revision=2)
    response = op(bob, "publish", {"draftId": draft_id})
    assert response.status_code == 409
    assert response.json()["type"] == "stale_draft"


def test_a_dry_run_publish_leaves_the_draft_as_it_was(published: FactorYearSet) -> None:
    alice, bob = client_for(maker()), client_for(approver())
    draft_id = start(alice)
    op(bob, "approve", {"draftId": draft_id})
    assert op(bob, "publish", {"draftId": draft_id}, dry_run=True).status_code == 200
    assert FactorYearSet.objects.get(pk=draft_id).status == "draft"
    published.refresh_from_db()
    assert published.status == "published"


def test_discarding_removes_the_draft_and_its_own_dataset(published: FactorYearSet) -> None:
    client = client_for(maker())
    draft_id = start(client)
    edit(client, draft_id, factor="0.6")
    dataset_id = FactorYearSet.objects.get(pk=draft_id).edit_dataset_id
    assert op(client, "discard", {"draftId": draft_id}).status_code == 200
    assert not FactorYearSet.objects.filter(pk=draft_id).exists()
    assert not FactorDataset.objects.filter(pk=str(dataset_id)).exists()
    assert FactorUnit.objects.filter(year_set=published).exists()


# Workbook import -------------------------------------------------------------------------


def profile(*rows: tuple[str, str, str, str]) -> desnz.Profile:
    return desnz.Profile(
        format="desnz-flat",
        generated_from=(),
        rows=tuple(
            desnz.ProfileRow(
                id=row_id,
                scope="Scope 1",
                level1="Fuels",
                level2="Gaseous fuels",
                level3="Butane",
                level4="",
                column_text="",
                uom="tonnes",
                ghg_unit="kg CO2e",
                targets=(
                    desnz.ProfileTarget(
                        method="defra",
                        question=question,
                        context=context,
                        unit=unit,
                        unit_label=unit,
                    ),
                ),
            )
            for row_id, question, context, unit in rows
        ),
    )


@pytest.fixture
def mapped(monkeypatch: pytest.MonkeyPatch) -> Callable[..., None]:
    def use(*rows: tuple[str, str, str, str]) -> None:
        monkeypatch.setattr("factors.operations.workbook.load_profile", lambda: profile(*rows))

    return use


def upload(client: Client, data: bytes, dry_run: bool = False) -> Any:
    token = client.cookies["csrftoken"].value
    query = "?dryRun=true" if dry_run else ""
    from django.core.files.uploadedfile import SimpleUploadedFile

    return client.post(
        f"/api/v1/factors/import_workbook{query}",
        {"file": SimpleUploadedFile("flat-2025.xlsx", data)},
        HTTP_X_CSRFTOKEN=token,
    )


def test_an_import_fills_the_years_drafts_and_records_the_file(
    published: FactorYearSet, mapped: Callable[..., None]
) -> None:
    mapped(
        ("1_1", "Q1", "gaseous_fuels.butane", "tonnes"),
        ("1_2", "Q1", "gaseous_fuels.propane", "tonnes"),
        ("1_3", "Q1", "liquid_fuels.diesel", "litres"),
        ("1_9", "Q1", "liquid_fuels.diesel", "kwh"),
    )
    data = flat([row("1_1", 0.6), row("1_2", 1.5), row("1_3", ""), row("7_7", 3.0)])
    alice_user = maker()
    alice = client_for(alice_user)
    response = upload(alice, data)
    assert response.status_code == 200, response.json()
    result = response.json()["result"]
    [q1] = result["drafts"]
    assert (q1["questionCode"], q1["started"], q1["changed"], q1["empty"], q1["missing"]) == (
        "Q1",
        True,
        2,
        1,
        1,
    )
    assert result["unmapped"] == 1
    assert result["sha256"] == hashlib.sha256(data).hexdigest()

    draft = FactorYearSet.objects.get(status=YearSetStatus.DRAFT)
    assert str(alice_user.pk) in draft.contributors
    assert WorkbookUpload.objects.get().sha256 == result["sha256"]
    record = FactorImport.objects.get(year_set=draft)
    assert record.dataset.source_file_sha256 == result["sha256"]

    # A new source goes after the existing ones, so the default source stays first.
    propane = Factor.objects.get(unit__year_set=draft, unit__context_key="gaseous_fuels.propane")
    assert (propane.source_key, propane.position, propane.factor) == (
        "defra_v_1_0",
        0,
        Decimal("1.5"),
    )

    diff = alice.get(f"/api/v1/factors/sets/{draft.pk}/diff").json()
    [changed] = diff["changed"]
    assert (changed["oldFactor"], changed["factor"], changed["percent"], changed["warn"]) == (
        "0.512",
        "0.6",
        "17.2",
        True,
    )
    assert diff["addedContexts"] == ["gaseous_fuels.propane"]
    [summary] = diff["imports"]
    assert [r["id"] for r in summary["unmapped"]] == ["7_7"]
    assert [r["id"] for r in summary["empty"]] == ["1_3"]
    assert [r["id"] for r in summary["missing"]] == ["1_9"]

    # Whoever imported counts as a maker.
    assert op(alice, "approve", {"draftId": str(draft.pk)}).status_code == 403


def test_an_import_into_an_approved_draft_sends_it_back(
    published: FactorYearSet, mapped: Callable[..., None]
) -> None:
    mapped(("1_1", "Q1", "gaseous_fuels.butane", "tonnes"))
    alice, bob = client_for(maker()), client_for(approver())
    draft_id = start(alice)
    op(bob, "approve", {"draftId": draft_id})
    assert upload(client_for(maker()), flat([row("1_1", 0.6)])).status_code == 200
    assert FactorYearSet.objects.get(pk=draft_id).approved_by is None


def test_the_imported_workbook_is_kept_in_storage(
    published: FactorYearSet,
    mapped: Callable[..., None],
    memory_storage: MemoryStorage,
    django_capture_on_commit_callbacks: Any,
) -> None:
    mapped(("1_1", "Q1", "gaseous_fuels.butane", "tonnes"))
    data = flat([row("1_1", 0.6)])
    with django_capture_on_commit_callbacks(execute=True):
        assert upload(client_for(maker()), data).status_code == 200

    key = FactorImport.objects.get().dataset.source_file_key
    assert key == f"factors/desnz/2025/{hashlib.sha256(data).hexdigest()}.xlsx"
    assert memory_storage.get(key) == data


def test_a_dry_run_import_leaves_nothing(
    published: FactorYearSet,
    mapped: Callable[..., None],
    memory_storage: MemoryStorage,
    django_capture_on_commit_callbacks: Any,
) -> None:
    mapped(("1_1", "Q1", "gaseous_fuels.butane", "tonnes"))
    with django_capture_on_commit_callbacks(execute=True):
        response = upload(client_for(maker()), flat([row("1_1", 0.6)]), dry_run=True)
    assert response.status_code == 200
    assert response.json()["result"]["drafts"][0]["draftId"] is None
    assert not WorkbookUpload.objects.exists()
    assert not FactorYearSet.objects.filter(status="draft").exists()
    assert memory_storage.objects == {}


def test_a_broken_workbook_is_refused_with_its_message(published: FactorYearSet) -> None:
    response = upload(client_for(maker()), b"not a workbook")
    assert response.status_code == 422
    assert response.json()["detail"]


def test_an_oversized_upload_is_refused_before_it_is_read(published: FactorYearSet) -> None:
    client = client_for(maker())
    response = client.post(
        "/api/v1/factors/import_workbook",
        data=b"x",
        content_type="multipart/form-data; boundary=x",
        HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value,
        CONTENT_LENGTH=str(desnz.MAX_BYTES * 2),
    )
    assert response.status_code == 413


# Reads -----------------------------------------------------------------------------------


def test_the_set_view_shows_the_fallback_year_and_the_open_draft(
    published: FactorYearSet,
) -> None:
    alice_user = maker()
    alice = client_for(alice_user)
    start(alice, year=2026)
    view = alice.get(
        "/api/v1/factors/sets", {"method": "defra", "questionCode": "Q1", "year": "2026"}
    ).json()
    assert view["fromYear"] == 2025, view
    assert view["inEffect"]["id"] == str(published.pk)
    assert view["draft"]["youWorkedOnIt"] is True
    assert view["draft"]["baseYear"] == 2025


def test_rows_carry_labels_and_exact_digits(published: FactorYearSet) -> None:
    client = client_for(maker())
    rows = client.get(f"/api/v1/factors/sets/{published.pk}/rows").json()
    first = rows["rows"][0]
    assert (first["contextKey"], first["unitKey"], first["factor"]) == (
        "liquid_fuels.diesel",
        "litres",
        "2.51279",
    )
    assert [r["factor"] for r in rows["rows"]][2] is None


def test_a_new_year_draft_goes_stale_when_its_base_is_corrected(
    published: FactorYearSet,
) -> None:
    alice, bob = client_for(maker()), client_for(approver())
    draft_id = start(alice, year=2026)
    op(bob, "approve", {"draftId": draft_id})
    published.status = YearSetStatus.SUPERSEDED
    published.save(update_fields=["status"])
    make_set("Q1", 2025, Q1_2025, revision=2)
    response = op(bob, "publish", {"draftId": draft_id})
    assert response.status_code == 409
    assert response.json()["type"] == "stale_draft"


def test_multiplied_factors_move_to_a_dataset_of_the_draft(published: FactorYearSet) -> None:
    draft_id = start(client_for(maker()), multiplier="1.025")
    butane = Factor.objects.select_related("dataset").get(
        unit__year_set_id=draft_id, unit__context_key="gaseous_fuels.butane"
    )
    assert butane.dataset.status == "draft"
    original = Factor.objects.select_related("dataset").get(
        unit__year_set=published, unit__context_key="gaseous_fuels.butane"
    )
    assert original.dataset.status != "draft"
    # A null factor is not multiplied, so it keeps where it came from.
    other = Factor.objects.get(unit__year_set_id=draft_id, source_key="other")
    assert other.dataset_id == original.dataset_id


def test_an_import_that_changes_a_draft_nothing_keeps_its_approval(
    published: FactorYearSet, mapped: Callable[..., None]
) -> None:
    mapped(("1_1", "Q1", "gaseous_fuels.butane", "tonnes"))
    alice, bob = client_for(maker()), client_for(approver())
    draft_id = start(alice)
    op(bob, "approve", {"draftId": draft_id})
    uploader_user = maker()
    assert upload(client_for(uploader_user), flat([row("1_1", 0.512)])).status_code == 200
    draft = FactorYearSet.objects.get(pk=draft_id)
    assert draft.approved_by is not None
    assert str(uploader_user.pk) not in draft.contributors


def test_discarding_a_multiplied_draft_removes_its_datasets(published: FactorYearSet) -> None:
    client = client_for(maker())
    draft_id = start(client, multiplier="2")
    own = set(
        Factor.objects.filter(unit__year_set_id=draft_id, dataset__status="draft").values_list(
            "dataset_id", flat=True
        )
    )
    assert own
    assert op(client, "discard", {"draftId": draft_id}).status_code == 200
    assert not FactorDataset.objects.filter(pk__in=own).exists()


def test_the_overview_shows_every_open_draft_and_each_questions_status(
    published: FactorYearSet,
) -> None:
    make_set("C1", 2025, {}, method="ghgp")
    person = maker()
    client = client_for(person)
    draft_id = start(client, year=2026, multiplier="1.2")
    other_year = start(client)

    def overview(year: int, method: str = "defra") -> Any:
        response = client.get(f"/api/v1/factors/overview?method={method}&year={year}")
        assert response.status_code == 200, response.json()
        return response.json()

    view = overview(2026)
    # Every open draft, whichever method and year the page shows.
    assert [d["id"] for d in view["drafts"]] == [other_year, draft_id]
    untouched, multiplied = view["drafts"]
    assert (multiplied["method"], multiplied["questionCode"], multiplied["year"]) == (
        "defra",
        "Q1",
        2026,
    )
    assert multiplied["status"] == "draft"
    assert [p["name"] for p in multiplied["contributors"]] == [person.name]
    # Three factors rise by 20%; the fourth has no value to multiply.
    assert (multiplied["changed"], multiplied["warnings"]) == (3, 3)
    assert (untouched["changed"], untouched["warnings"]) == (0, 0)

    by_code = {q["code"]: q for q in view["questions"]}
    # DEFRA falls back to the latest earlier year, as the lookup does.
    assert (by_code["Q1"]["inEffect"]["year"], by_code["Q1"]["inEffect"]["revision"]) == (2025, 1)
    assert by_code["Q1"]["draft"]["id"] == draft_id
    assert (by_code["Q2"]["inEffect"], by_code["Q2"]["draft"]) == (None, None)
    assert len(by_code) == 19

    # GHG Protocol reads its own year only.
    assert overview(2025, "ghgp")["questions"][0]["inEffect"]["year"] == 2025
    assert overview(2026, "ghgp")["questions"][0]["inEffect"] is None


# The catalog's question titles: today's `questions.title` in the page's locale


def test_catalog_titles_are_todays_question_titles_in_the_locale() -> None:
    client = client_for(staff("emission_factors.view"))

    english = client.get("/api/v1/factors/catalog?method=defra").json()["questions"]
    client.cookies["app_locale"] = "de"
    german = client.get("/api/v1/factors/catalog?method=ghgp").json()["questions"]

    assert english[0] == {
        "code": "Q1",
        "title": "GHG Inventory of Direct Emissions from Stationary Combustion",
    }
    assert german[0]["code"] == "C1"
    assert german[0]["title"] == "Eingekaufte Waren und Dienstleistungen"
