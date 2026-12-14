"""The feature matrix: one state per catalog key per org (permissions.md, "Feature flags" and
"Calculations"; organizations.md, "Feature matrix and plan presets").

ESG data category keys come from ESG categories, which do not exist before the ESG module, so
the catalog holds only the fixed keys.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Literal
from uuid import UUID

from orgs.models import FeatureAccess, Organization

State = Literal["enabled", "locked", "hidden"]
STATES: frozenset[str] = frozenset({"enabled", "locked", "hidden"})


@dataclass(frozen=True)
class Feature:
    key: str
    label: str
    children: tuple[Feature, ...] = field(default_factory=tuple)


def _node(key: str, label: str, *children: Feature) -> Feature:
    return Feature(key, label, tuple(children))


def _report(key: str, label: str) -> Feature:
    return _node(
        f"reports.{key}",
        label,
        _node(f"reports.{key}.preview", "Preview"),
        _node(f"reports.{key}.download", "Download"),
    )


def _dashboard(key: str, label: str) -> Feature:
    return _node(f"dashboards.{key}", label)


# Framework ids in the order the product lists them (organization-frameworks).
FRAMEWORKS: tuple[tuple[str, str], ...] = (
    ("brsr", "BRSR"),
    ("gri", "GRI"),
    ("csrd", "CSRD / ESRS"),
    ("vsme", "VSME"),
    ("ifrs", "IFRS S1 S2"),
    ("slfrs", "SLFRS S1 S2"),
    ("sasb", "SASB"),
    ("tcfd", "TCFD"),
    ("tnfd", "TNFD"),
    ("cdp", "CDP"),
    ("sb_253", "SB 253"),
    ("sb_261", "SB 261"),
    ("sfdr", "SFDR"),
    ("eudr", "EUDR"),
)

CATALOG: tuple[Feature, ...] = (
    _node(
        "ghg",
        "GHG Emission",
        _node("ghg.scope1", "Scope 1"),
        _node("ghg.scope2", "Scope 2"),
        _node(
            "ghg.scope3",
            "Scope 3",
            _node("ghg.scope3.defra", "DEFRA"),
            _node("ghg.scope3.protocol", "GHG Protocol"),
        ),
        _node("ghg.bulk_import", "Bulk Import"),
        _node("ghg.intensity", "Intensity Matrix"),
    ),
    _node(
        "organization_frameworks",
        "Organization Frameworks",
        *(_node(f"organization_frameworks.{fid}", code) for fid, code in FRAMEWORKS),
    ),
    _node(
        "esg_data",
        "ESG Data Management",
        _node("esg_data.environment", "Environment"),
        _node("esg_data.social", "Social"),
        _node("esg_data.governance", "Governance"),
        _node(
            "esg_data.corporate",
            "Corporate Disclosure",
            _node("esg_data.corporate.environment", "Environment"),
            _node("esg_data.corporate.social", "Social"),
            _node("esg_data.corporate.governance", "Governance"),
        ),
    ),
    _node("esg_score", "ESG Score Calculation"),
    _node(
        "materiality",
        "Materiality Assessment",
        _node("materiality.stakeholders", "Stakeholder Management"),
        _node("materiality.survey", "Survey"),
    ),
    _node(
        "supplier_assessment",
        "Supplier Assessment",
        _node("supplier_assessment.dashboard", "Dashboard"),
        _node("supplier_assessment.suppliers", "Suppliers"),
        _node("supplier_assessment.questionnaires", "Questionnaires"),
        _node("supplier_assessment.campaigns", "Send & Track"),
        _node("supplier_assessment.reviews", "Reviews"),
        _node("supplier_assessment.actions", "Corrective Actions"),
        _node("supplier_assessment.text_translation", "Translate client and supplier text"),
    ),
    _node("ai_assistant", "AI Assistant"),
    _node("translation", "Language Translation"),
    _node(
        "reports",
        "Reports",
        _node("reports.ghg_client_ready", "GHG Summary Report"),
        _report("ghg", "GHG"),
        _report("esg", "ESG"),
        _report("brsr", "BRSR"),
        _report("materiality", "Materiality"),
        _report("esg_score", "ESG Score Report"),
        _report("kpi", "KPI Reports"),
    ),
    _node(
        "dashboards",
        "Dashboards",
        _dashboard("ghg", "GHG Dashboard"),
        _node(
            "dashboards.environment",
            "Environment",
            _dashboard("environment.energy", "Energy"),
            _dashboard("environment.ghg", "GHG & Air Emissions"),
            _dashboard("environment.water", "Water & Effluents"),
            _dashboard("environment.waste", "Waste"),
            _dashboard("environment.materials", "Materials & Products"),
            _dashboard("environment.decarbonization", "Decarbonization"),
            _dashboard("environment.supplier", "Supplier Environment Assessment"),
        ),
        _node(
            "dashboards.social",
            "Social",
            _dashboard("social.employment", "Employment"),
            _dashboard("social.learning_dev", "Learning & Development"),
            _dashboard("social.diversity", "Diversity and Equal Opportunity"),
            _dashboard("social.occ_health_safety", "Occupational Health & Safety"),
            _dashboard("social.human_rights", "Human Rights"),
            _dashboard("social.labour_mgmt", "Labour/Management Relations"),
            _dashboard("social.csr_local", "Relations CSR (Local Communities)"),
        ),
        _node(
            "dashboards.governance",
            "Governance",
            _dashboard("governance.economic_performance", "Economic Performance"),
            _dashboard("governance.fair_ethical", "Fair & Ethical Practices"),
            _dashboard("governance.board_governance", "Board Governance"),
            _dashboard("governance.stakeholder_engagement", "Stakeholder Engagement"),
            _dashboard("governance.privacy_data_security", "Privacy & Data Security"),
        ),
    ),
    _node(
        "kpi_monitoring",
        "KPI Monitoring",
        _node("kpi_monitoring.dashboard", "KPI Dashboard"),
        _node("kpi_monitoring.my_kpis", "My KPIs"),
        _node("kpi_monitoring.library", "KPI Library"),
        _node("kpi_monitoring.targets_baselines", "Targets & Baselines"),
        _node("kpi_monitoring.analytics", "Progress Analytics / Predictive Lookout"),
        _node("kpi_monitoring.insert_data", "Insert Data"),
        _node("kpi_monitoring.custom_kpi_management", "Custom KPI Management"),
    ),
    _node("theme_switch", "Light/Dark mode"),
    _node(
        "decarbonization",
        "Decarbonisation",
        _node("decarbonization.dashboard", "Dashboard"),
        _node("decarbonization.targets", "Targets"),
        _node("decarbonization.pathway", "Pathway"),
        _node("decarbonization.actions", "Actions"),
        _node("decarbonization.roadmap", "Roadmap"),
        _node("decarbonization.tracking", "SBTi Readiness"),
        _node(
            "decarbonization.report",
            "Report",
            _node("decarbonization.report.preview", "Preview"),
            _node("decarbonization.report.download", "Download"),
        ),
    ),
)


def _flatten(nodes: tuple[Feature, ...]) -> list[str]:
    return [key for node in nodes for key in (node.key, *_flatten(node.children))]


KEYS: tuple[str, ...] = tuple(_flatten(CATALOG))
_KEY_SET = frozenset(KEYS)

TEXT_TRANSLATION = "supplier_assessment.text_translation"
KPI_KEYS = ("kpi_monitoring", "reports.kpi")
ORG_ADMIN_DASHBOARDS = (
    "dashboards.environment.materials",
    "dashboards.environment.decarbonization",
    "dashboards.environment.supplier",
    "dashboards.social.labour_mgmt",
    "dashboards.social.csr_local",
)
_BASIC_LOCKED = (
    "esg_data",
    "materiality",
    "ai_assistant",
    "reports.esg",
    "reports.brsr",
    "reports.materiality",
    "dashboards.environment.energy",
)


class FeatureMatrixError(ValueError):
    """A submitted matrix is not one valid state per catalog key."""


def _is_framework(key: str) -> bool:
    return key == "organization_frameworks" or key.startswith("organization_frameworks.")


def effective_state(states: Mapping[str, str], key: str) -> State:
    """Walks the dotted path from the root: hidden or locked wins, anything else is hidden."""
    parts = key.split(".")
    for length in range(1, len(parts) + 1):
        state = states.get(".".join(parts[:length]))
        if state == "hidden":
            return "hidden"
        if state == "locked":
            return "locked"
        if state != "enabled":
            return "hidden"
    return "enabled"


# Plan-derived states. A custom plan keeps the saved choice; other plans are forced.
def _text_translation(plan: str, selected: str | None = None) -> str:
    # Translating client and supplier text calls a paid API: only custom, and it starts locked.
    return (selected or "locked") if plan == "custom" else "hidden"


def _enterprise_feature(plan: str, selected: str | None = None) -> str:
    if plan == "enterprise":
        return "enabled"
    if plan == "custom":
        return selected or "enabled"
    return "hidden"


def _plan_overrides(plan: str, states: Mapping[str, str]) -> dict[str, str]:
    plan = plan.lower()
    return {
        "decarbonization": _enterprise_feature(plan, states.get("decarbonization")),
        TEXT_TRANSLATION: _text_translation(plan, states.get(TEXT_TRANSLATION)),
        **{key: _enterprise_feature(plan, states.get(key)) for key in KPI_KEYS},
    }


def _kept_for_access(access: str, key: str) -> bool:
    if key == "theme_switch" or _is_framework(key):
        return True
    if access == "ghg_emission":
        return (
            key in ("ghg", "dashboards", "dashboards.ghg", "reports", "reports.ghg")
            or key.startswith(("ghg.", "reports.ghg."))
            or key == "reports.ghg_client_ready"
        )
    if access == "esg_score":
        return key in ("esg_score", "reports", "reports.esg_score") or key.startswith(
            "reports.esg_score."
        )
    return False


def plan_presets(plan: str, scope3: str = "both", access: str = "all") -> dict[str, str]:
    """Defaults for an org with no saved rows, in the spec's rule order."""
    plan = (plan or "").lower()
    states = dict.fromkeys(KEYS, "enabled")
    states[TEXT_TRANSLATION] = _text_translation(plan)
    if plan == "custom":
        return states
    if not plan and access != "all":
        for key in KEYS:
            if not _kept_for_access(access, key):
                states[key] = "hidden"
    if plan == "basic":
        for key in _BASIC_LOCKED:
            states[key] = "locked"
    if plan != "enterprise":
        states["translation"] = "locked"
        states["supplier_assessment"] = "locked"
    states["decarbonization"] = _enterprise_feature(plan)
    for key in KPI_KEYS:
        states[key] = _enterprise_feature(plan)
    if scope3 == "defra":
        states["ghg.scope3.protocol"] = "hidden"
    if scope3 == "ghg_protocol":
        states["ghg.scope3.defra"] = "hidden"
    return states


def for_role(states: Mapping[str, str], role: str) -> dict[str, str]:
    """What a client role sees: org-admin-only features hidden for everyone else."""
    if role == "org_admin":
        return dict(states)
    result = {**states, "decarbonization": "hidden"}
    for key in (*ORG_ADMIN_DASHBOARDS, *KPI_KEYS):
        result[key] = "hidden"
    return result


def scope3_from(states: Mapping[str, str], fallback: str) -> str:
    defra = effective_state(states, "ghg.scope3.defra") == "enabled"
    protocol = effective_state(states, "ghg.scope3.protocol") == "enabled"
    if defra and protocol:
        return "both"
    if defra:
        return "defra"
    if protocol:
        return "ghg_protocol"
    return fallback


def validate(submitted: Any) -> dict[str, str]:
    if not isinstance(submitted, dict):
        raise FeatureMatrixError("Feature access must be an object")
    if set(submitted) != _KEY_SET or any(str(s) not in STATES for s in submitted.values()):
        raise FeatureMatrixError("Feature access contains missing or invalid settings")
    return {str(key): str(state) for key, state in submitted.items()}


def stored_states(org: Organization) -> dict[str, str]:
    rows = FeatureAccess.objects.filter(org=org).values_list("feature_key", "state")
    return dict(rows)


def org_states(org: Organization) -> dict[str, str]:
    """The org's states: saved rows over plan defaults, plan-derived keys re-derived."""
    saved = stored_states(org)
    defaults = plan_presets(org.subscription, org.scope_3_selection, org.access)
    if not saved:
        return defaults
    states = {**defaults, **saved}
    states.update(_plan_overrides(org.subscription, states))
    for key in KEYS:
        if _is_framework(key):
            states.setdefault(key, "enabled")
    return states


def editable_states(org: Organization | None, plan: str, scope3: str) -> dict[str, str]:
    """The matrix the staff form edits for `plan`: one state per catalog key.

    Saved rows count only when they belong to the requested plan, or the plan is custom.
    """
    defaults = plan_presets(plan, scope3, org.access if org else "all")
    saved = stored_states(org) if org is not None else {}
    if org is not None and plan != org.subscription and plan != "custom":
        saved = {}
    if not saved:
        return defaults
    if "decarbonization" in saved and all(
        key == "decarbonization" or _is_framework(key) for key in saved
    ):
        # A standalone Decarbonisation grant: the plan defaults with those rows on top.
        merged = {**defaults, **saved}
    else:
        merged = {
            key: saved.get(key)
            or defaults.get(key)
            or ("enabled" if _is_framework(key) else "hidden")
            for key in KEYS
        }
    merged.update(_plan_overrides(plan, merged))
    return merged


def save(org: Organization, states: Mapping[str, str], editor_id: UUID | None) -> None:
    """Replaces every row of the org; plan-derived keys take the plan's state."""
    forced = _plan_overrides(org.subscription, states)
    FeatureAccess.objects.filter(org=org).delete()
    FeatureAccess.objects.bulk_create(
        FeatureAccess(org=org, feature_key=key, state=forced.get(key, state), updated_by=editor_id)
        for key, state in states.items()
    )


def catalog_tree() -> list[dict[str, Any]]:
    def to_dict(node: Feature) -> dict[str, Any]:
        return {
            "key": node.key,
            "label": node.label,
            "children": [to_dict(c) for c in node.children],
        }

    return [to_dict(node) for node in CATALOG]
