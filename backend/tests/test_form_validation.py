"""Unit tests for ghg.validation (pure form validation, resolvers, and factor picking)."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from ghg.validation import (
    FactorLookupError,
    PickedFactor,
    get_available_sources,
    get_available_units,
    has_multiple_sources,
    pick_factor,
    pick_factor_ghg,
    resolve_depends_on,
    validate,
)


def _sample_config() -> dict[str, Any]:
    return {
        "id": "Q_DEMO",
        "title": "Demo",
        "fields": [
            {
                "id": "type",
                "type": "select",
                "label": "Fuel Type",
                "validation": {"required": True},
                "options": {
                    "static": [
                        {"value": "diesel", "label": "Diesel"},
                        {"value": "petrol", "label": "Petrol"},
                    ]
                },
            },
            {
                "id": "unit",
                "type": "select",
                "label": "Unit",
                "validation": {"required": True},
                "options": {
                    "resolver": "getAvailableUnits",
                    "dependsOn": ["type"],
                },
            },
            {
                "id": "emissionSource",
                "type": "select",
                "label": "Source",
                "visibility": {"resolver": "hasMultipleSources"},
                "validation": {"required": True},
                "options": {
                    "resolver": "getAvailableSources",
                    "dependsOn": ["type", "unit"],
                },
            },
            {
                "id": "consumption",
                "type": "number",
                "label": "Consumption",
                "validation": {
                    "required": True,
                    "min": 10,
                    "max": 1000,
                },
            },
        ],
        "emissionFactors": {
            "diesel": {
                "2031": {
                    "litres": {
                        "label": "Litres",
                        "source": {
                            "defra": {"name": "DEFRA 2031", "factor": Decimal("2.5123456789")},
                            "epa": {"name": "EPA", "label": "EPA Label", "factor": Decimal("2.4")},
                        },
                    },
                    "kg": {
                        "source": {
                            "defra": {"name": "DEFRA", "factor": Decimal("3.1")},
                        },
                    },
                }
            },
            "petrol": {
                "2031": {
                    "litres": {
                        "label": "Litres",
                        "factor": Decimal("2.2"),
                    }
                }
            },
        },
    }


def test_validate_hidden_fields_are_skipped() -> None:
    config = {
        "fields": [
            {
                "id": "secret",
                "type": "text",
                "label": "Secret",
                "visibility": {"hidden": True},
                "validation": {"required": True},
            },
            {
                "id": "mode",
                "type": "text",
                "label": "Mode",
            },
            {
                "id": "extra",
                "type": "number",
                "label": "Extra",
                "visibility": {
                    "conditions": [{"field": "mode", "operator": "equals", "value": "advanced"}]
                },
                "validation": {"required": True},
            },
        ]
    }
    errors = validate(config, {"mode": "basic", "extra": "not-a-number"}, year=2031)
    assert errors == {}


def test_validate_bulk_skips_hide_in_excel() -> None:
    config = {
        "fields": [
            {
                "id": "supporting_document",
                "type": "text",
                "label": "Supporting Document",
                "hideInExcel": True,
                "validation": {"required": True},
            }
        ]
    }
    assert validate(config, {}, year=2031, bulk=False) == {
        "supporting_document": "Supporting Document is required"
    }
    assert validate(config, {}, year=2031, bulk=True) == {}


def test_validate_number_type_max_and_disabled_min() -> None:
    config = _sample_config()
    base = {"type": "petrol", "unit": "litres"}

    # Non-numeric and boolean values fail with "<label> must be a number".
    assert validate(config, {**base, "consumption": "abc"}, year=2031) == {
        "consumption": "Consumption must be a number"
    }
    assert validate(config, {**base, "consumption": True}, year=2031) == {
        "consumption": "Consumption must be a number"
    }

    # Commented-out minimum check stays off (min=10 in config, 1 is allowed).
    assert validate(config, {**base, "consumption": 1}, year=2031) == {}

    # Max check triggers default message.
    assert validate(config, {**base, "consumption": 1001}, year=2031) == {
        "consumption": "Consumption must be at most 1000"
    }

    # Custom maxMessage overrides default.
    config["fields"][3]["validation"]["maxMessage"] = "Too large"
    assert validate(config, {**base, "consumption": 1001}, year=2031) == {
        "consumption": "Too large"
    }


@pytest.mark.parametrize(
    "value",
    ["1 \t2\n3", "\ufeff1\u00a02", "0x1A", "0b101", "0o17", ".5", "5.", "1e3", "-Infinity"],
)
def test_number_cast_accepts_js_literals(value: str) -> None:
    field = {"id": "n", "type": "number", "validation": {"max": 1000}}
    assert validate({"fields": [field]}, {"n": value}, year=2031) == {}


@pytest.mark.parametrize("value", ["", " \t", "1_000", "NaN", "inf", "+0x1", "??", "1\u00852"])
@pytest.mark.parametrize("required", [True, False])
def test_number_cast_type_error(value: str, required: bool) -> None:
    field = {"id": "n", "type": "number", "label": "Count", "validation": {"required": required}}
    assert validate({"fields": [field]}, {"n": value}, year=2031) == {"n": "Count must be a number"}


def test_number_absence_and_infinity() -> None:
    rules: dict[str, Any] = {}
    field = {"id": "n", "type": "number", "label": "Count", "validation": rules}
    config = {"fields": [field]}
    for payload in ({}, {"n": None}, {"n": "Infinity"}):
        assert validate(config, payload, year=2031) == {}
    rules.update(required=True, max=25)
    for payload in ({}, {"n": None}):
        assert validate(config, payload, year=2031) == {"n": "Count is required"}
    for value in ("+Infinity", "0x1A", "2 6", "25.000000000000000001"):
        assert validate(config, {"n": value}, year=2031) == {"n": "Count must be at most 25"}


def test_source_membership_uses_config_tree_only() -> None:
    config = _sample_config()
    sources = config["emissionFactors"]["diesel"]["2031"]["litres"]["source"]
    sources["cea_0"] = {"applicableMonths": ["Jan"]}
    payload = {
        "type": "diesel",
        "unit": "litres",
        "month": "2",
        "consumption": 5,
        "emissionSource": "cea_0",
    }
    assert validate(config, payload, year=2031) == {}
    config["resolver"] = {"getAvailableSources": {"diesel": {"litres": [{"value": "epa"}]}}}
    assert validate(config, payload, year=2031) == {"emissionSource": 'Source is invalid: "cea_0"'}


def test_select_casts_input_only() -> None:
    options = [{"value": "4", "label": "false"}, {"value": 1}]
    field = {"id": "x", "type": "select", "label": "Choice", "options": {"static": options}}
    for value in (4, Decimal("4.00"), False):
        assert validate({"fields": [field]}, {"x": value}, year=2031) == {}
    assert validate({"fields": [field]}, {"x": True}, year=2031) == {
        "x": 'Choice is invalid: "true"'
    }


def test_unit_key_skips_falsy_dependencies_and_uses_js_strings() -> None:
    values = [
        0,
        "",
        False,
        None,
        Decimal("NaN"),
        "0",
        True,
        4.0,
        Decimal("1e-6"),
        Decimal("1e-7"),
        Decimal("1e21"),
    ]
    payload = {str(i): value for i, value in enumerate(values)}
    config: dict[str, Any] = {
        "emissionFactors": {"0.true.4.0.000001.1e-7.1e+21": {"2031": {"kg": {}}}}
    }
    assert get_available_units(config, payload, year=2031, depends_on=list(payload)) == [
        {"value": "kg", "label": "kg"}
    ]


def test_validate_required_messages_and_conditional_required() -> None:
    config = {
        "fields": [
            {"id": "kind", "type": "text", "label": "Kind"},
            {
                "id": "a",
                "type": "text",
                "label": "Field A",
                "validation": {"required": True, "requiredMessage": "Provide A"},
            },
            {
                "id": "b",
                "type": "text",
                "label": "Field B",
                "validation": {
                    "required": {
                        "when": {
                            "conditions": [{"field": "kind", "operator": "equals", "value": "x"}]
                        }
                    }
                },
            },
        ]
    }
    # Field order is preserved in returned errors.
    assert list(validate(config, {"kind": "x"}, year=2031).items()) == [
        ("a", "Provide A"),
        ("b", "Field B is required"),
    ]
    assert validate(config, {"kind": "y", "a": "ok"}, year=2031) == {}


def test_validate_text_pattern_default_and_custom() -> None:
    config: dict[str, Any] = {
        "fields": [
            {
                "id": "code",
                "type": "text",
                "label": "Code",
                "validation": {"pattern": r"^[A-Z]{3}$"},
            }
        ]
    }
    assert validate(config, {"code": "ab"}, year=2031) == {"code": "Code format is invalid"}
    assert validate(config, {"code": "ABC"}, year=2031) == {}

    config["fields"][0]["validation"]["patternMessage"] = "Need 3 uppercase letters"
    assert validate(config, {"code": "ab"}, year=2031) == {"code": "Need 3 uppercase letters"}


def test_validate_select_membership_static_and_resolver_tree() -> None:
    config = {
        "fields": [
            {
                "id": "category",
                "type": "select",
                "label": "Category",
                "options": {"static": [{"value": "cat_a", "label": "Category A"}]},
            },
            {
                "id": "sub",
                "type": "select",
                "label": "Subcategory",
                "options": {"resolver": "getSubs", "dependsOn": ["category"]},
            },
        ],
        "resolver": {
            "getSubs": {
                "cat_a": [{"value": "s1", "label": "Sub 1"}],
            }
        },
    }
    # Match by code or label.
    assert validate(config, {"category": "Category A", "sub": "Sub 1"}, year=2031) == {}
    # Case-insensitive parent key lookup in resolver tree.
    assert validate(config, {"category": "CAT_A", "sub": "s1"}, year=2031) == {
        "category": 'Category is invalid: "CAT_A"'
    }
    # Invalid option reports exact message.
    assert validate(config, {"category": "cat_a", "sub": "bad"}, year=2031) == {
        "sub": 'Subcategory is invalid: "bad"'
    }
    # Empty option list bypasses membership check.
    assert validate(config, {"category": "cat_a", "sub": ""}, year=2031) == {}


def test_validate_month_aliases() -> None:
    config = {
        "fields": [
            {
                "id": "month",
                "type": "select",
                "label": "Reporting Period",
                "options": {
                    "static": [
                        {"value": "1", "label": "Jan"},
                        {"value": "9", "label": "Sep"},
                    ]
                },
            }
        ]
    }
    for alias in ("January", "jan", "01", "1", "September", "sept"):
        assert validate(config, {"month": alias}, year=2031) == {}

    assert validate(config, {"month": "Smarch"}, year=2031) == {
        "month": 'Reporting Period is invalid: "Smarch"'
    }


def test_validate_methodology_case_insensitive_and_condition_operators() -> None:
    config = {
        "fields": [
            {"id": "methodology", "type": "text", "label": "Methodology"},
            {
                "id": "spend",
                "type": "number",
                "label": "Spend",
                "visibility": {
                    "conditions": [
                        {"field": "methodology", "operator": "===", "value": "spend_based_method"}
                    ]
                },
                "validation": {"required": True},
            },
        ]
    }
    assert validate(config, {"methodology": "SPEND_BASED_METHOD"}, year=2031) == {
        "spend": "Spend is required"
    }
    assert validate(config, {"methodology": "average_data_method"}, year=2031) == {}


def test_resolver_helpers_units_sources_and_multiple_sources() -> None:
    config = _sample_config()

    # Exact and case-insensitive context key match; missing label falls back to unit key.
    units = get_available_units(config, {"type": "DIESEL"}, year=2031, depends_on=["type"])
    assert units == [
        {"value": "litres", "label": "Litres"},
        {"value": "kg", "label": "kg"},
    ]

    assert (
        has_multiple_sources(
            config, {"type": "diesel", "unit": "litres"}, year=2031, depends_on=["type", "unit"]
        )
        is True
    )
    assert (
        has_multiple_sources(
            config, {"type": "diesel", "unit": "kg"}, year=2031, depends_on=["type", "unit"]
        )
        is False
    )
    assert (
        has_multiple_sources(config, {"type": "diesel"}, year=2031, depends_on=["type", "unit"])
        is False
    )


def test_get_available_sources_month_filter_and_india_fallback() -> None:
    config = {
        "emissionFactors": {
            "country_india": {
                "2031": {
                    "kwh": {
                        "label": "kWh",
                        "source": {
                            "cea": {
                                "name": "CEA FY2031-32",
                                "factor": Decimal("0.58"),
                                "applicableMonths": ["Apr", "May"],
                            },
                            "cea_0": {
                                "name": "CEA FY2030-31",
                                "factor": Decimal("0.60"),
                                "applicableMonths": ["Jan", "Feb", "Mar"],
                            },
                        },
                    }
                }
            }
        }
    }

    # Month filter accepts numeric and short names; unrecognised month applies no filter.
    assert get_available_sources(
        config,
        {"country": "country_india", "unit": "kwh", "month": "2"},
        year=2031,
        depends_on=["country", "unit"],
    ) == [{"value": "cea_0", "label": "CEA FY2030-31"}]

    assert (
        len(
            get_available_sources(
                config,
                {"country": "country_india", "unit": "kwh", "month": "unknown"},
                year=2031,
                depends_on=["country", "unit"],
            )
        )
        == 2
    )

    # hasMultipleSources ignores applicableMonths.
    assert (
        has_multiple_sources(
            config,
            {"country": "country_india", "unit": "kwh", "month": "2"},
            year=2031,
            depends_on=["country", "unit"],
        )
        is True
    )

    # India fallback when filtered sources are empty and country == "india".
    assert get_available_sources(
        config,
        {"country": "india", "unit": "kwh", "month": "12"},
        year=2031,
        depends_on=["country", "unit"],
    ) == [{"value": "exiobase_3", "label": "EXIOBASE 3"}]


def test_resolve_depends_on_conditional() -> None:
    deps = {
        "conditional": {
            "field": "type",
            "cases": {"air": ["type", "air_type"], "default": ["type"]},
        }
    }
    assert resolve_depends_on(deps, {"type": "air"}) == ["type", "air_type"]
    assert resolve_depends_on(deps, {"type": "rail"}) == ["type"]


def test_pick_factor_exact_name_match_first_key_direct_and_errors() -> None:
    config = _sample_config()

    # First-key default and exact Decimal preservation.
    picked = pick_factor(config, {"type": "diesel", "unit": "litres"}, year=2031)
    assert picked == PickedFactor(
        factor=Decimal("2.5123456789"),
        source_key="defra",
        source_label="DEFRA 2031",
        unit_label="Litres",
    )
    assert isinstance(picked.factor, Decimal)

    # Requested source by case-insensitive trimmed label/name.
    picked_by_label = pick_factor(
        config,
        {"type": "diesel", "unit": "litres", "emissionSource": "  epa label "},
        year=2031,
    )
    assert picked_by_label.source_key == "epa"
    assert picked_by_label.factor == Decimal("2.4")

    # Direct factor with no source map -> source_key=None, source_label="-".
    direct = pick_factor(config, {"type": "petrol", "unit": "litres"}, year=2031)
    assert direct == PickedFactor(
        factor=Decimal("2.2"),
        source_key=None,
        source_label="-",
        unit_label="Litres",
    )

    # Error messages match legacy strings.
    with pytest.raises(
        FactorLookupError, match="Required fields for emission factor key are missing"
    ):
        pick_factor(config, {"unit": "litres"}, year=2031)

    with pytest.raises(FactorLookupError, match="Emission factor not found for provided inputs"):
        pick_factor(config, {"type": "coal", "unit": "litres"}, year=2031)

    with pytest.raises(FactorLookupError, match="Emission source not found for provided inputs"):
        pick_factor(
            config,
            {"type": "diesel", "unit": "litres", "emissionSource": "nonexistent"},
            year=2031,
        )


def test_pick_factor_ghg_variant() -> None:
    config = {
        "fields": [
            {"id": "type", "type": "select", "label": "Type"},
            {
                "id": "unit",
                "type": "select",
                "label": "Unit",
                "options": {"dependsOn": ["type"]},
            },
        ],
        "emissionFactors": {
            "steel": {
                "2031": {
                    "kg": {
                        "label": "kg",
                        "source": {
                            "s1": {"name": "Source 1", "factor": Decimal("1.85")},
                            "bad": {"name": "Bad", "factor": "not-a-number"},
                        },
                    }
                }
            }
        },
    }

    # First key default.
    assert pick_factor_ghg(config, {"type": "steel", "unit": "kg"}, year=2031) == PickedFactor(
        factor=Decimal("1.85"),
        source_key="s1",
        source_label="Source 1",
        unit_label="kg",
    )

    # Non-numeric factor yields 0 with no error.
    assert pick_factor_ghg(
        config, {"type": "steel", "unit": "kg", "source": "bad"}, year=2031
    ) == PickedFactor(
        factor=Decimal("0"),
        source_key="bad",
        source_label="Bad",
        unit_label="kg",
    )

    # Missing source key yields 0 and "-" label with no error.
    assert pick_factor_ghg(
        config, {"type": "steel", "unit": "kg", "source": "missing"}, year=2031
    ) == PickedFactor(
        factor=Decimal("0"),
        source_key="missing",
        source_label="-",
        unit_label="kg",
    )
