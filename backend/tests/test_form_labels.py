"""Form label translations: today's translateFormSchema (schema-translator.ts) over the committed
per-locale files, and the generator's lookup order (translations.md, "Translate a form schema")."""

import hashlib
from typing import Any

from ghg import labels
from ghg.labels.build import Sources, resolve

FORM: dict[str, Any] = {
    "title": "Stationary Combustion",
    "description": "  Fuel burnt on site  ",
    "fields": [
        {
            "id": "type",
            "type": "select",
            "label": "Fuel Type",
            "placeholder": "Select Fuel Type",
            "helpText": "Pick one",
            "options": {
                "static": [
                    {"value": "diesel", "label": "Diesel"},
                    {"value": "lpg", "label": "LPG"},
                ]
            },
            "validation": {"required": True, "label": "Fuel Type"},
        },
        {"id": "note", "type": "text", "label": "Remarks", "placeholder": "Enter Remarks"},
    ],
    "resolver": {"unitTree": {"diesel": {"litres": {"label": "Litres", "value": "litres"}}}},
}

DE = {
    "Stationary Combustion": "Stationäre Verbrennung",
    "Fuel burnt on site": "Vor Ort verbrannter Brennstoff",
    "Fuel Type": "Brennstoffart",
    "Select Fuel Type": "Brennstoffart auswählen",
    "Diesel": "Dieselkraftstoff",
    "Litres": "Liter",
    "Remarks": "Anmerkungen",
}


def test_text_fields_option_labels_and_resolver_labels_are_translated() -> None:
    out = labels.translate(FORM, DE)

    assert out["title"] == "Stationäre Verbrennung"
    assert out["description"] == "Vor Ort verbrannter Brennstoff"
    field = out["fields"][0]
    assert field["label"] == "Brennstoffart"
    assert field["placeholder"] == "Brennstoffart auswählen"
    assert [o["label"] for o in field["options"]["static"]] == ["Dieselkraftstoff", "LPG"]
    assert out["resolver"]["unitTree"]["diesel"]["litres"]["label"] == "Liter"
    assert out["fields"][1]["label"] == "Anmerkungen"


def test_missing_texts_stay_english_and_values_never_change() -> None:
    out = labels.translate(FORM, DE)

    field = out["fields"][0]
    assert field["helpText"] == "Pick one"
    assert out["fields"][1]["placeholder"] == "Enter Remarks"
    assert [o["value"] for o in field["options"]["static"]] == ["diesel", "lpg"]
    assert field["id"] == "type"


def test_validation_and_other_machine_keys_are_skipped() -> None:
    schema = {
        **FORM,
        "emissionFactors": {"diesel": {"2025": {"litres": {"label": "Litres"}}}},
        "rules": {"label": "Remarks"},
        "dependencies": {"title": "Remarks"},
    }

    out = labels.translate(schema, DE)

    assert out["fields"][0]["validation"]["label"] == "Fuel Type"
    assert out["emissionFactors"]["diesel"]["2025"]["litres"]["label"] == "Litres"
    assert out["rules"]["label"] == "Remarks"
    assert out["dependencies"]["title"] == "Remarks"


def test_an_options_array_translates_text_too() -> None:
    schema = {"options": [{"value": "a", "label": "Remarks", "text": "Fuel Type"}]}

    out = labels.translate(schema, DE)

    assert out["options"] == [{"value": "a", "label": "Anmerkungen", "text": "Brennstoffart"}]


def test_the_input_is_never_mutated() -> None:
    before = repr(FORM)

    labels.translate(FORM, DE)

    assert repr(FORM) == before


def test_english_returns_the_same_object() -> None:
    assert labels.translate_form_schema(FORM, "en") is FORM


def test_a_locale_without_data_returns_english() -> None:
    assert labels.translate_form_schema(FORM, "xx") == FORM


def test_the_committed_files_translate_a_real_label() -> None:
    schema = {"fields": [{"id": "q", "type": "number", "label": "Quantity"}]}

    out = labels.translate_form_schema(schema, "de")

    assert out["fields"][0]["label"] == labels.load("de")["Quantity"]
    assert out["fields"][0]["label"] != "Quantity"


def test_form_texts_are_trimmed_and_collected_from_every_text_key() -> None:
    texts = labels.form_texts(FORM)

    assert texts == {
        "Stationary Combustion",
        "Fuel burnt on site",
        "Fuel Type",
        "Select Fuel Type",
        "Pick one",
        "Diesel",
        "LPG",
        "Remarks",
        "Enter Remarks",
        "Litres",
    }


# The generator's lookup order


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def sources(**kw: Any) -> Sources:
    return Sources(
        v2=kw.get("v2", {}),
        legacy=kw.get("legacy", {}),
        catalog=kw.get("catalog", {}),
        enter=kw.get("enter"),
        select=kw.get("select"),
    )


def test_v2_comes_first_and_the_legacy_hash_fills_what_nothing_else_does() -> None:
    src = sources(
        v2={"Fuel Type": "Kraftstoffart"},
        legacy={_sha("Fuel Type"): "Brennstoffart", _sha("Remarks"): "Bemerkungen"},
    )

    out = resolve({"Fuel Type", "Remarks"}, src)

    assert out["Fuel Type"].text == "Kraftstoffart"
    assert out["Remarks"].text == "Bemerkungen"
    assert (out["Fuel Type"].origin, out["Remarks"].origin) == ("v2", "legacy")


def test_the_legacy_cache_never_overrides_the_catalog_or_a_template() -> None:
    src = sources(
        legacy={_sha("Unit"): "Maßeinheit", _sha("Enter Unit"): "Maßeinheit eingeben"},
        catalog={"Unit": "Einheit"},
        enter="{label} eingeben",
    )

    out = resolve({"Unit", "Enter Unit"}, src)

    assert out["Unit"].text == "Einheit"
    assert out["Enter Unit"].text == "Einheit eingeben"


def test_cached_html_entities_are_decoded() -> None:
    out = resolve({"Gas & Oil"}, sources(v2={"Gas & Oil": "Gas &amp; &#39;Öl&#39;"}))

    assert out["Gas & Oil"].text == "Gas & 'Öl'"


def test_the_offline_catalog_fills_what_the_cache_lacks() -> None:
    out = resolve({"Consumption"}, sources(catalog={"Consumption": "Verbrauch"}))

    assert out["Consumption"].text == "Verbrauch"
    assert out["Consumption"].origin == "catalog"


def test_enter_and_select_use_the_catalog_and_the_locale_template() -> None:
    src = sources(
        catalog={"Consumption": "Verbrauch", "Unit": "Einheit"},
        enter="{label} eingeben",
        select="{label} auswählen",
    )

    out = resolve({"Enter Consumption", "select  Unit", "Enter Nothing Known"}, src)

    assert out["Enter Consumption"].text == "Verbrauch eingeben"
    assert out["select  Unit"].text == "Einheit auswählen"
    assert "Enter Nothing Known" not in out


def test_the_template_ignores_the_cache_for_x() -> None:
    src = sources(v2={"Unit": "Einheit"}, enter="{label} eingeben")

    assert "Enter Unit" not in resolve({"Enter Unit"}, src)


def test_an_empty_translation_counts_as_missing() -> None:
    src = sources(v2={"Unit": ""}, catalog={"Unit": "Einheit"})

    assert resolve({"Unit"}, src)["Unit"].text == "Einheit"
