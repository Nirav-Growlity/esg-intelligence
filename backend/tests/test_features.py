"""Feature matrix rules (permissions.md "Calculations", organizations.md "Feature matrix")."""

import pytest

from orgs import features
from orgs.features import (
    FeatureMatrixError,
    effective_state,
    for_role,
    org_states,
    plan_presets,
    save,
    scope3_from,
    validate,
)
from tenancy.scope import scoped
from tests.factories import make_org, org_scope

KEYS = features.KEYS


def test_catalog_has_every_spec_key() -> None:
    expected = {
        "ghg",
        "ghg.scope1",
        "ghg.scope2",
        "ghg.scope3",
        "ghg.scope3.defra",
        "ghg.scope3.protocol",
        "ghg.bulk_import",
        "ghg.intensity",
        "organization_frameworks",
        "organization_frameworks.gri",
        "organization_frameworks.eudr",
        "esg_data.corporate.governance",
        "esg_score",
        "materiality.survey",
        "supplier_assessment.text_translation",
        "ai_assistant",
        "translation",
        "reports.ghg_client_ready",
        "reports.kpi.download",
        "dashboards.ghg",
        "dashboards.social.csr_local",
        "dashboards.governance.privacy_data_security",
        "kpi_monitoring.custom_kpi_management",
        "theme_switch",
        "decarbonization.report.download",
    }
    assert expected <= set(KEYS)
    assert len([k for k in KEYS if k.startswith("organization_frameworks.")]) == 14
    assert len(KEYS) == len(set(KEYS))


@pytest.mark.parametrize(
    ("states", "key", "expected"),
    [
        (
            {"reports": "enabled", "reports.brsr": "locked", "reports.brsr.download": "enabled"},
            "reports.brsr.download",
            "locked",
        ),
        ({"reports": "enabled"}, "reports.ghg", "hidden"),
        ({"reports": "locked", "reports.ghg": "hidden"}, "reports.ghg", "locked"),
        ({"reports": "enabled", "reports.ghg": "enabled"}, "reports.ghg", "enabled"),
        ({"reports": "bogus"}, "reports", "hidden"),
    ],
)
def test_effective_state_walks_from_the_root(
    states: dict[str, str], key: str, expected: str
) -> None:
    assert effective_state(states, key) == expected


def test_pro_with_defra_example() -> None:
    states = plan_presets("pro", "defra")

    off = {k: v for k, v in states.items() if v != "enabled"}
    assert off == {
        "translation": "locked",
        "supplier_assessment": "locked",
        "supplier_assessment.text_translation": "hidden",
        "decarbonization": "hidden",
        "kpi_monitoring": "hidden",
        "reports.kpi": "hidden",
        "ghg.scope3.protocol": "hidden",
    }


def test_enterprise_enables_kpi_and_decarbonisation() -> None:
    states = plan_presets("enterprise", "both")

    assert {k: v for k, v in states.items() if v != "enabled"} == {
        "supplier_assessment.text_translation": "hidden"
    }


def test_basic_locks_its_list() -> None:
    states = plan_presets("basic", "both")

    for key in (
        "esg_data",
        "materiality",
        "ai_assistant",
        "reports.esg",
        "reports.brsr",
        "reports.materiality",
        "dashboards.environment.energy",
        "translation",
        "supplier_assessment",
    ):
        assert states[key] == "locked", key


def test_custom_stops_after_text_translation_even_for_scope3() -> None:
    states = plan_presets("custom", "defra")

    assert {k: v for k, v in states.items() if v != "enabled"} == {
        "supplier_assessment.text_translation": "locked"
    }


def test_ghg_protocol_hides_defra() -> None:
    assert plan_presets("premium", "ghg_protocol")["ghg.scope3.defra"] == "hidden"


def test_no_plan_with_ghg_emission_access_keeps_only_ghg() -> None:
    states = plan_presets("", "both", access="ghg_emission")

    assert states["ghg.scope3.defra"] == "enabled"
    assert states["dashboards.ghg"] == "enabled"
    assert states["reports.ghg.preview"] == "enabled"
    assert states["reports.ghg_client_ready"] == "enabled"
    assert states["theme_switch"] == "enabled"
    assert states["organization_frameworks.gri"] == "enabled"
    assert states["esg_score"] == "hidden"
    assert states["dashboards.social"] == "hidden"
    # Rule 5 still applies after rule 3.
    assert states["translation"] == "locked"


def test_no_plan_with_esg_score_access_keeps_only_esg_score() -> None:
    states = plan_presets("", "both", access="esg_score")

    assert states["esg_score"] == "enabled"
    assert states["reports.esg_score.download"] == "enabled"
    assert states["ghg"] == "hidden"
    assert states["reports.ghg"] == "hidden"


def test_role_filter() -> None:
    states = plan_presets("enterprise", "both")

    admin = for_role(states, "org_admin")
    manager = for_role(states, "manager")

    assert admin == states
    for key in (
        "decarbonization",
        "dashboards.environment.materials",
        "dashboards.environment.decarbonization",
        "dashboards.environment.supplier",
        "dashboards.social.labour_mgmt",
        "dashboards.social.csr_local",
        "kpi_monitoring",
        "reports.kpi",
    ):
        assert manager[key] == "hidden", key
    assert manager["ghg"] == "enabled"


@pytest.mark.parametrize(
    ("defra", "protocol", "expected"),
    [
        ("enabled", "enabled", "both"),
        ("enabled", "hidden", "defra"),
        ("locked", "enabled", "ghg_protocol"),
        ("hidden", "hidden", "fallback"),
    ],
)
def test_scope3_from_states(defra: str, protocol: str, expected: str) -> None:
    states = {
        "ghg": "enabled",
        "ghg.scope3": "enabled",
        "ghg.scope3.defra": defra,
        "ghg.scope3.protocol": protocol,
    }
    assert scope3_from(states, "fallback") == expected


def test_validate_needs_exactly_every_key() -> None:
    full = plan_presets("custom", "both")

    assert validate(full) == full
    with pytest.raises(FeatureMatrixError, match="Feature access must be an object"):
        validate(["ghg"])
    with pytest.raises(FeatureMatrixError, match="missing or invalid"):
        validate({k: v for k, v in full.items() if k != "ghg"})
    with pytest.raises(FeatureMatrixError, match="missing or invalid"):
        validate({**full, "ghg": "on"})
    with pytest.raises(FeatureMatrixError, match="missing or invalid"):
        validate({**full, "unknown": "enabled"})


@pytest.mark.django_db
def test_org_without_rows_reads_its_plan_preset() -> None:
    org = make_org(subscription="pro", scope_3_selection="defra")

    with scoped(org_scope(org)):
        assert org_states(org) == plan_presets("pro", "defra")


@pytest.mark.django_db
def test_save_replaces_rows_and_forces_plan_keys() -> None:
    org = make_org(subscription="premium")
    chosen = {**plan_presets("custom", "both"), "esg_score": "locked", "decarbonization": "enabled"}

    with scoped(org_scope(org)):
        save(org, chosen, editor_id=None)
        save(org, chosen, editor_id=None)
        stored = features.stored_states(org)

    assert len(stored) == len(KEYS)
    assert stored["esg_score"] == "locked"
    # Premium: decarbonisation and KPI forced hidden, text translation hidden.
    assert stored["decarbonization"] == "hidden"
    assert stored["kpi_monitoring"] == "hidden"
    assert stored["supplier_assessment.text_translation"] == "hidden"


@pytest.mark.django_db
def test_custom_plan_keeps_its_choice_for_plan_keys() -> None:
    org = make_org(subscription="custom")
    chosen = {
        **plan_presets("custom", "both"),
        "decarbonization": "locked",
        "kpi_monitoring": "hidden",
    }

    with scoped(org_scope(org)):
        save(org, chosen, editor_id=None)
        states = org_states(org)

    assert states["decarbonization"] == "locked"
    assert states["kpi_monitoring"] == "hidden"


@pytest.mark.django_db
def test_old_saved_matrix_fills_missing_keys_and_rederives_kpi() -> None:
    org = make_org(subscription="pro", scope_3_selection="both")
    with scoped(org_scope(org)):
        from orgs.models import FeatureAccess

        FeatureAccess.objects.create(org=org, feature_key="ghg", state="enabled")
        FeatureAccess.objects.create(org=org, feature_key="kpi_monitoring", state="enabled")
        FeatureAccess.objects.create(org=org, feature_key="esg_score", state="locked")
        states = org_states(org)

    assert states["esg_score"] == "locked"
    assert states["kpi_monitoring"] == "hidden"
    assert states["translation"] == "locked"
    assert states["organization_frameworks.gri"] == "enabled"
