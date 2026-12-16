"""GHG Protocol C1 to C15 calculation (`calculate-ghg-emission.ts`, `calculateEmissionForGhg`).

Per-row arithmetic runs through `jsnum` as for Q1 to Q19 (ADR 0016), in today's operand order.
A protocol row stores two values: `info.emissions`, the JavaScript text, and the `emission`
column, that text rounded half up to 10 decimal places (today's `ghg_protocol_entries.emission`).

Each category and methodology is a branch with an optional factor step and the arithmetic. The
factor step is what `pick_protocol` runs for the forms validate endpoint, so the preview and the
save agree.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Context, Decimal
from typing import Any

from ghg.calc import jsnum
from ghg.calc.handlers import (
    NOT_FINITE,
    CalculationError,
    Pick,
    _factor_entry,
    _join_truthy,
    _prop,
    _text,
)
from ghg.calc.jsnum import UNDEFINED, get, mul, number, number_or, or_, truthy
from ghg.validation import resolve_depends_on

COLUMN_PLACES = Decimal("1e-10")


@dataclass(frozen=True)
class ProtocolCalculation:
    emission_js: Decimal  # info.emissions, the JavaScript number's text
    column: Decimal  # the stored `emission`: emission_js rounded half up to 10 decimals
    result: dict[str, Any]  # the calculator's whole result object, spread into info on insert
    factor: Decimal | None  # result["emissionFactor"]; None when the key is absent or null
    source_key: str | None
    source_label: str | None
    unit_label: str | None
    context_key: str | None
    unit_key: str | None
    picked: bool  # True when the factor came from the factor tables, not a typed value


@dataclass(frozen=True)
class Resolved:
    """`resolveFactorInternal`'s answer, with the raw factor kept for its exact digits."""

    value: float  # Number(factor) || 0
    raw: Any
    source_key: Any  # payload.source || the first source key (may be UNDEFINED)
    source_label: Any
    unit_label: Any
    context_key: str
    unit_key: str


def column_value(js_text: Decimal) -> Decimal:
    """The stored column for an `info.emissions` value."""
    # Enough digits for any finite text, so quantize never runs out of precision.
    context = Context(prec=max(28, js_text.adjusted() + 12))
    column = js_text.quantize(COLUMN_PLACES, rounding=ROUND_HALF_UP, context=context)
    # A tiny negative rounds to -0, which the numeric column doesn't keep.
    return column.copy_abs() if column.is_zero() else column


def resolve_factor(
    config: Mapping[str, Any],
    payload: Mapping[str, Any],
    year: int | str,
    unit_field_id: str = "unit",
    depends_on_override: list[str] | None = None,
) -> Resolved:
    """`resolveFactorInternal` (calculate-ghg-emission.ts:14-66): four errors, in this order."""
    unit_value = get(payload, unit_field_id)
    if not truthy(unit_value):
        raise CalculationError("Unit must be selected for emission calculation")

    # The first field with that id: C6 has two `unit` fields and the air one comes first.
    fields = _prop(config, "fields")
    unit_field = next(
        (
            f
            for f in (fields if isinstance(fields, list) else [])
            if isinstance(f, Mapping) and f.get("id") == unit_field_id
        ),
        None,
    )
    depends_on = depends_on_override or _prop(_prop(unit_field, "options"), "dependsOn")
    if not truthy(depends_on):
        raise CalculationError("Unit field dependencies not found in configuration")

    deps = resolve_depends_on(depends_on, payload)
    key = _join_truthy([_prop(payload, dep) for dep in deps])
    if not key:
        raise CalculationError("Required fields for emission factor key are missing")

    entry = _factor_entry(config, key, str(year), unit_value)
    if not truthy(entry):
        raise CalculationError(f"Emission factor not found for key: {key}")

    sources = _prop(entry, "source")
    keys = list(sources) if isinstance(sources, Mapping) else []
    source_key = or_(get(payload, "source"), keys[0] if keys else UNDEFINED)
    source = _prop(sources, source_key)
    raw = get(source, "factor") if isinstance(source, Mapping) else UNDEFINED
    return Resolved(
        value=number_or(raw, 0.0),
        raw=raw,
        source_key=source_key,
        source_label=or_(get(source, "name") if isinstance(source, Mapping) else UNDEFINED, "-"),
        unit_label=or_(_prop(entry, "label"), unit_value),
        context_key=key,
        unit_key=jsnum.js_string(unit_value),
    )


def exact_factor(resolved: Resolved) -> Decimal:
    """The factor with the digits the config holds (JSON prints the same number)."""
    raw = resolved.raw
    if jsnum.truthy(resolved.value) and jsnum.is_finite(resolved.value):
        if isinstance(raw, Decimal) and raw.is_finite():
            return raw
        if isinstance(raw, int) and not isinstance(raw, bool):
            return Decimal(raw)
    return jsnum.result(resolved.value)


# Branches


@dataclass(frozen=True)
class _Row:
    p: Mapping[str, Any]
    config: Mapping[str, Any]
    year: str
    methodology: str

    def resolve(
        self,
        unit_field_id: str,
        override: list[str] | None = None,
        payload: Mapping[str, Any] | None = None,
    ) -> Resolved:
        return resolve_factor(
            self.config, self.p if payload is None else payload, self.year, unit_field_id, override
        )

    def get(self, key: str) -> Any:
        return get(self.p, key)

    def num(self, *keys: str, default: float) -> float:
        """`Number(p.a || p.b || ...) || default`."""
        return number_or(or_(*(self.get(k) for k in keys)), default)

    def num_raw(self, *keys: str, default: Any = 0) -> float:
        """`Number(p.a || ... || default)` (NaN stays NaN)."""
        return number(or_(*(self.get(k) for k in keys), default))

    def result(self, emission: float, **extra: Any) -> dict[str, Any]:
        return {"emissions": emission, f"emissions_{self.methodology}": emission, **extra}


Lookup = Callable[[_Row], Resolved | None]
Compute = Callable[[_Row, Resolved | None], dict[str, Any]]


@dataclass(frozen=True)
class _Branch:
    compute: Compute
    lookup: Lookup | None = None


def _kt(x: float) -> float:
    return jsnum.div(x, 1000.0)


def _picked(r: Resolved) -> dict[str, Any]:
    return {
        "emissionFactor": r.value,
        "source": r.source_key,
        "sourceLabel": r.source_label,
        "unitLabel": r.unit_label,
    }


def _must(r: Resolved | None) -> Resolved:
    if r is None:  # a branch with a required lookup either resolved or raised
        raise CalculationError(NOT_FINITE)
    return r


def _swallowed(lookup: Lookup) -> Lookup:
    """Today's try/catch around the lookup: any failure falls back to the typed values."""

    def run(row: _Row) -> Resolved | None:
        try:
            return lookup(row)
        except ValueError, LookupError, TypeError:
            return None

    return run


def _manual(compute: Callable[[_Row], dict[str, Any]]) -> _Branch:
    return _Branch(compute=lambda row, _: compute(row))


# C1


def _c1_average_lookup(row: _Row) -> Resolved:
    return row.resolve("unit")


def _c1_average(row: _Row, r: Resolved | None) -> dict[str, Any]:
    r = _must(r)
    q = row.num("consumption", "quantity", "ad_quantity", default=0.0)
    return row.result(_kt(mul(q, r.value)), **_picked(r))


def _c1_hybrid(row: _Row) -> dict[str, Any]:
    q = row.num("hb_quantity", "hb_quantity_purchased", "quantity", default=0.0)
    partial = row.num("hb_partial_supplier_emissions", default=0.0)
    average = row.num("hb_average_ef_missing_stages", default=0.0)
    emission = _kt(jsnum.add(mul(q, partial), mul(q, average)))
    return row.result(emission, unitLabel=or_(row.get("hb_unit"), "unit"))


def _spend_manual_factor(row: _Row) -> Any:
    return or_(row.get("sb_emission_factor"), row.get("emission_factor"))


def _c1_spend_lookup(row: _Row) -> Resolved | None:
    if truthy(_spend_manual_factor(row)):
        return None
    payload = {
        **row.p,
        "country": or_(row.get("sb_country"), row.get("country")),
        "product_name": or_(
            row.get("sb_product_name"), row.get("product_name"), row.get("product")
        ),
    }
    return row.resolve("sb_unit" if truthy(row.get("sb_unit")) else "unit", payload=payload)


def _c1_spend(row: _Row, r: Resolved | None) -> dict[str, Any]:
    pv = row.num("sb_purchase_value", "purchase_value", default=0.0)
    fx = row.num("sb_fx_rate", "fx_rate", default=1.0)
    if r is None:
        f = number_or(_spend_manual_factor(row), 0.0)
        label = or_(row.get("sb_currency"), row.get("currency"), "tCO2e")
        return row.result(_kt(mul(mul(pv, fx), f)), unitLabel=label)
    return row.result(_kt(mul(mul(pv, fx), r.value)), **_picked(r))


def _c1_supplier(row: _Row) -> dict[str, Any]:
    q = row.num("ss_quantity_purchased", "quantity_purchased", default=0.0)
    f = row.num("ss_supplier_pcf", "supplier_pcf", default=0.0)
    return row.result(_kt(mul(q, f)), unitLabel=or_(row.get("ss_unit"), "unit"))


# C2


def _c2_average_product(row: _Row) -> dict[str, Any]:
    q = row.num("ap_quantity", "quantity", default=0.0)
    f = row.num("ap_emission_factor", "emission_factor", default=0.0)
    return row.result(_kt(mul(q, f)), unitLabel=or_(row.get("ap_unit"), "unit"))


def _c2_spend_lookup(row: _Row) -> Resolved | None:
    if truthy(_spend_manual_factor(row)):
        return None
    payload = {
        **row.p,
        "country": or_(row.get("sb_country"), row.get("country")),
        "product_name": or_(
            row.get("sb_product_name"),
            row.get("product_name"),
            row.get("type"),
            row.get("activity"),
        ),
    }
    return row.resolve("sb_unit", ["country", "product_name"], payload=payload)


def _c2_spend(row: _Row, r: Resolved | None) -> dict[str, Any]:
    pv = row.num("sb_purchase_value", "purchase_value", default=0.0)
    fx = row.num("fx_rate", default=1.0)
    if r is None:
        f = number_or(_spend_manual_factor(row), 0.0)
        return row.result(_kt(mul(mul(pv, fx), f)), unitLabel=or_(row.get("sb_currency"), "tCO2e"))
    return row.result(_kt(mul(mul(pv, fx), r.value)), **_picked(r))


def _c2_hybrid(row: _Row) -> dict[str, Any]:
    se = row.num_raw("hb_supplier_emissions")
    sp = row.num_raw("hb_supplier_portion")
    sec = row.num_raw("hb_secondary_emissions")
    secp = row.num_raw("hb_secondary_portion")
    emission = _kt(jsnum.add(mul(se, sp), mul(sec, secp)))
    return row.result(emission, unitLabel=or_(row.get("hb_unit"), "unit"))


def _c2_supplier(row: _Row) -> dict[str, Any]:
    q = row.num_raw("ss_quantity")
    f = row.num_raw("ss_cradle_to_gate_emission_factor")
    # Today's branch has no /1000.
    return row.result(mul(q, f), unitLabel=or_(row.get("ss_unit"), "unit"))


# C3


def _c3_average_lookup(row: _Row) -> Resolved:
    payload = {**row.p, "source": row.get("ad_emission_factor_source")}
    return row.resolve("ad_unit", ["ad_fuel_energy_type"], payload=payload)


def _c3_average(row: _Row, r: Resolved | None) -> dict[str, Any]:
    q = row.num_raw("ad_quantity", "consumption", "quantity")
    if r is None:
        f = row.num_raw("ad_emission_factor", "emission_factor")
        source: Any = "Manual Entry"
        label = or_(row.get("ad_emission_factor_source"), "Average Data")
        unit_label = or_(row.get("ad_unit"), "unit")
    else:
        f, source, label, unit_label = r.value, r.source_key, r.source_label, r.unit_label
    return row.result(
        _kt(mul(q, f)),
        emissionFactor=f,
        source=source,
        sourceLabel=label,
        unitLabel=unit_label,
    )


def _c3_supplier(row: _Row) -> dict[str, Any]:
    q = row.num_raw("ss_quantity_purchased")
    f = row.num_raw("ss_ef")
    return row.result(_kt(mul(q, f)), unitLabel=or_(row.get("ss_unit"), "unit"))


# C4 and C9 (C9 reuses several of C4's branches as they are)


def _distance_lookup(row: _Row) -> Resolved:
    return row.resolve("db_unit")


def _c4_distance(row: _Row, r: Resolved | None) -> dict[str, Any]:
    r = _must(r)
    unit = row.get("db_unit")
    distance = row.num_raw("db_travel", "db_distance")
    weight = row.num_raw("db_no_of_tonne", "db_tonnes") if unit in ("tonne.km", "tonne_km") else 1.0
    return row.result(_kt(mul(mul(r.value, distance), weight)), **_picked(r))


def _fuel_lookup(row: _Row) -> Resolved:
    return row.resolve("fb_unit")


def _fuel_parts(row: _Row, r: Resolved | None) -> tuple[float, Any, Any, float]:
    if r is None:
        f = row.num_raw("fb_emission_factor")
        label = or_(row.get("fb_emission_factor_source"), "Fuel Based")
        unit_label = or_(row.get("fb_unit"), "tCO2e")
    else:
        f, label, unit_label = r.value, r.source_label, r.unit_label
    return f, label, unit_label, _kt(mul(row.num_raw("fb_fuel_consumed"), f))


def _fuel_without_factor(row: _Row, r: Resolved | None) -> dict[str, Any]:
    """C4 and C9: the result carries no emissionFactor and no source."""
    _, label, unit_label, emission = _fuel_parts(row, r)
    return row.result(emission, sourceLabel=label, unitLabel=unit_label)


def _fuel_with_factor(row: _Row, r: Resolved | None) -> dict[str, Any]:
    """C6 and C7: emissionFactor but still no source."""
    f, label, unit_label, emission = _fuel_parts(row, r)
    return row.result(emission, emissionFactor=f, sourceLabel=label, unitLabel=unit_label)


def _c4_spend_lookup(row: _Row) -> Resolved:
    return row.resolve("unit")


def _c4_spend(row: _Row, r: Resolved | None) -> dict[str, Any]:
    r = _must(r)
    value = row.num_raw("purchase_value", "sb_purchase_value")
    return row.result(_kt(mul(value, r.value)), **_picked(r))


def _site_specific(row: _Row) -> dict[str, Any]:
    s1 = row.num_raw("ss_total_scope_1")
    s2 = row.num_raw("ss_total_scope_2")
    company = row.num_raw("ss_company_volume")
    total = row.num_raw("ss_total_volume", default=1)
    share = jsnum.div(company, total)
    emission = _kt(jsnum.add(mul(s1, share), mul(s2, share)))
    return row.result(emission, unitLabel="tCO2e")


def _storage_average(row: _Row) -> dict[str, Any]:
    volume = row.num_raw("ad_volume_stored")
    duration = row.num_raw("ad_storage_duration")
    ef = row.num_raw("ad_storage_ef")
    return row.result(
        _kt(mul(mul(volume, duration), ef)),
        emissionFactor=ef,
        unitLabel=or_(row.get("ad_volume_unit"), "unit"),
    )


# C5 and C12


def _c5_average(row: _Row) -> dict[str, Any]:
    q = row.num_raw("ad_quantity_of_waste")
    raw_pct = row.get("ad_treatment_percentage")
    pct = number(raw_pct) if raw_pct is not UNDEFINED else 1.0
    f = row.num_raw("ad_emission_factor")
    return row.result(_kt(mul(mul(q, pct), f)), unitLabel="tCO2e")


def _c5_supplier(row: _Row) -> dict[str, Any]:
    s1 = row.num("ss_supplier_scope_1_waste_emissions", default=0.0)
    s2 = row.num("ss_supplier_scope_2_waste_emissions", default=0.0)
    return row.result(_kt(jsnum.add(s1, s2)), unitLabel="tCO2e")


def _waste_lookup(row: _Row) -> Resolved:
    return row.resolve("ws_unit", ["ws_type", "ws_loop"])


def _waste(row: _Row, r: Resolved | None) -> dict[str, Any]:
    r = _must(r)
    q = row.num_raw("ws_consumption")
    return row.result(_kt(mul(q, r.value)), **_picked(r))


# C6


_C6_UNIT_FIELD = {"air": "unit", "sea": "sea_unit", "land": "land_unit", "hotel": "hotel_unit"}


def _c6_distance_lookup(row: _Row) -> Resolved:
    category = row.get("travel_category")
    return row.resolve(
        _C6_UNIT_FIELD.get(category, "unit") if isinstance(category, str) else "unit"
    )


def _c6_distance(row: _Row, r: Resolved | None) -> dict[str, Any]:
    r = _must(r)
    category = row.get("travel_category")
    consumption = 0.0
    emission = 0.0
    if category == "air":
        consumption = mul(row.num_raw("travel"), row.num_raw("no_of_passenger", default=1))
        emission = _kt(mul(r.value, consumption))
    elif category == "sea":
        consumption = mul(row.num_raw("sea_travel"), row.num_raw("sea_passengers", default=1))
        emission = _kt(mul(r.value, consumption))
    elif category == "land":
        land = row.num_raw("land_consumption")
        passengers = row.num_raw("land_passengers", default=1)
        consumption = mul(land, passengers) if row.get("land_unit") == "passenger_km" else land
        emission = _kt(mul(r.value, consumption))
    elif category == "hotel":
        consumption = mul(
            row.num_raw("hotel_rooms", default=1), row.num_raw("hotel_nights", default=1)
        )
        emission = _kt(mul(r.value, consumption))
    return row.result(emission, consumption=consumption, **_picked(r))


def _country_product_lookup(row: _Row) -> Resolved:
    return row.resolve("unit", ["country", "product_name"])


def _purchase_value_spend(row: _Row, r: Resolved | None) -> dict[str, Any]:
    """C6 and C9 spend."""
    r = _must(r)
    return row.result(_kt(mul(row.num_raw("purchase_value"), r.value)), **_picked(r))


# C7


def _c7_average_lookup(row: _Row) -> Resolved:
    return row.resolve("ad_unit")


def _c7_average(row: _Row, r: Resolved | None) -> dict[str, Any]:
    r = _must(r)
    distance = row.num_raw("ad_monthly_passenger_distance")
    return row.result(
        _kt(mul(distance, r.value)),
        emissionFactor=r.value,
        ad_emission_factor=r.value,
        source=r.source_key,
        sourceLabel=r.source_label,
        unitLabel="tCO2e",
    )


def _c7_distance(row: _Row, r: Resolved | None) -> dict[str, Any]:
    r = _must(r)
    q = row.num_raw("db_consumption", "db_travel")
    if row.get("db_unit") == "passenger_km":
        q = mul(q, row.num_raw("db_no_of_passenger", default=1))
    return row.result(_kt(mul(r.value, q)), **_picked(r))


# C8 and C13 (same formulas, different field names)


def _asset_specific(s1_key: str, s2_key: str) -> Callable[[_Row], dict[str, Any]]:
    def compute(row: _Row) -> dict[str, Any]:
        s1, s2 = row.num_raw(s1_key), row.num_raw(s2_key)
        return row.result(_kt(jsnum.add(s1, s2)), unitLabel="tCO2e")

    return compute


def _floor_area(row: _Row) -> dict[str, Any]:
    area, f = row.num_raw("ad_floor_area"), row.num_raw("ad_emission_factor")
    return row.result(_kt(mul(area, f)), unitLabel="tCO2e")


def _lessor_specific(t1_key: str, t2_key: str) -> Callable[[_Row], dict[str, Any]]:
    def compute(row: _Row) -> dict[str, Any]:
        t1, t2 = row.num_raw(t1_key), row.num_raw(t2_key)
        share = row.num_raw("ls_company_share")
        s1 = mul(t1, jsnum.div(share, 100.0))
        s2 = mul(t2, jsnum.div(share, 100.0))
        return row.result(_kt(jsnum.add(s1, s2)), unitLabel="tCO2e")

    return compute


# C9


def _c9_distance(row: _Row, r: Resolved | None) -> dict[str, Any]:
    r = _must(r)
    distance = row.num_raw("db_travel")
    tonnes = row.num_raw("db_no_of_tonne", default=1)
    # Unlike C4, only "tonne.km" multiplies, and the tonnes default to 1.
    q = mul(distance, tonnes) if row.get("db_unit") == "tonne.km" else distance
    return row.result(_kt(mul(r.value, q)), **_picked(r))


# C10 and C11


def _product(
    *keys: str, defaults: Mapping[str, int] | None = None
) -> Callable[[_Row], dict[str, Any]]:
    """`(Number(a || 0) * Number(b || 0) * ...) / 1000`, left to right."""

    def compute(row: _Row) -> dict[str, Any]:
        values = [row.num_raw(k, default=(defaults or {}).get(k, 0)) for k in keys]
        total = values[0]
        for v in values[1:]:
            total = mul(total, v)
        return row.result(_kt(total), unitLabel="tCO2e")

    return compute


def _c10_site(row: _Row) -> dict[str, Any]:
    pairs = (
        ("electricity_quantity", "ef_electricity"),
        ("fuel_quantity", "ef_fuel"),
        ("waste_quantity", "ef_waste"),
    )
    e, f, w = (mul(row.num_raw(q), row.num_raw(ef)) for q, ef in pairs)
    return row.result(_kt(jsnum.add(jsnum.add(e, f), w)), unitLabel="tCO2e")


# C12


def _c12_average(row: _Row) -> dict[str, Any]:
    qty, weight = row.num_raw("ad_quantity_sold"), row.num_raw("ad_weight_per_unit")
    parts = (
        ("ad_avg_recycled", "ad_recycled_ef"),
        ("ad_avg_landfilled", "ad_landfilled_ef"),
        ("ad_avg_incinerated", "ad_incinerated_ef"),
    )
    r, lf, i = (mul(row.num_raw(share), row.num_raw(ef)) for share, ef in parts)
    ef = jsnum.div(jsnum.add(jsnum.add(r, lf), i), 100.0)
    return row.result(_kt(mul(mul(qty, weight), ef)), unitLabel="tCO2e")


def _split_numbers(value: Any) -> list[float]:
    """`(value || "").split("/").map((s) => Number(s.trim()) || 0)`."""
    text = or_(value, "")
    if not isinstance(text, str):
        # Today `.split` on a number or object throws, and the save fails.
        raise TypeError("split is not a function")
    return [number_or(part, 0.0) for part in text.split("/")]


def _c12_material(row: _Row) -> dict[str, Any]:
    qty, weight = row.num_raw("mc_quantity_sold"), row.num_raw("mc_weight_per_unit")
    weighted = 0.0
    if row.get("mc_plastic_perc") is not UNDEFINED or row.get("mc_paper_perc") is not UNDEFINED:
        for material in ("plastic", "paper", "metal", "other"):
            share = row.num(f"mc_{material}_perc", default=0.0)
            ef = row.num(f"mc_{material}_ef", default=0.0)
            weighted = jsnum.add(weighted, mul(share, ef))
    else:
        comp = _split_numbers(row.get("mc_composition_string"))
        efs = _split_numbers(row.get("mc_ef_string"))
        for i in range(max(len(comp), len(efs))):
            a = comp[i] if i < len(comp) else 0.0
            b = efs[i] if i < len(efs) else 0.0
            weighted = jsnum.add(weighted, mul(a, b))
    ef = jsnum.div(weighted, 100.0)
    return row.result(_kt(mul(mul(qty, weight), ef)), unitLabel="tCO2e")


def _c12_supplier(row: _Row) -> dict[str, Any]:
    return row.result(_kt(row.num_raw("ss_cradle_to_gate_emissions")), unitLabel="tCO2e")


# C14


def _c14_average(row: _Row) -> dict[str, Any]:
    method = or_(row.get("ad_method"), "Floor Area Method")
    area = row.num("ad_floor_area", default=0.0)
    f = row.num_raw("ad_emission_factor")
    estimate = f if method == "Franchise Number Method" else mul(area, f)
    # An allocation of 0 is falsy, so it becomes 100.
    allocation = row.num("ad_allocation_percent", default=100.0)
    emission = mul(estimate, jsnum.div(allocation, 100.0))
    return row.result(
        emission,
        ad_total_emissions=estimate,
        ad_allocated_emissions=emission,
        unitLabel="tCO2e",
    )


def _c14_franchise_specific(row: _Row) -> dict[str, Any]:
    total = row.num_raw("fsm_total_emissions")
    share = row.num_raw("fsm_allocation_percent")
    # The share is not divided by 100 and there is no /1000.
    emission = mul(total, share)
    return row.result(
        emission,
        total_emissions=total,
        fsm_total_emissions=total,
        fsm_allocated_emissions=emission,
        unitLabel="tCO2e",
    )


# C15


def _c15_average(row: _Row) -> dict[str, Any]:
    revenue = row.num_raw("ad_revenue")
    f = row.num_raw("ad_emission_factor")
    estimate = mul(jsnum.div(revenue, 100000000.0), f)
    if truthy(row.get("ad_share_investment")):
        share = jsnum.div(number(row.get("ad_share_investment")), 100.0)
    else:
        share = jsnum.div(
            number(row.get("ad_investment_amount")), row.num("ad_company_value", default=1.0)
        )
    allocated = mul(estimate, share)
    # The stored emission is the unallocated estimate.
    return row.result(
        estimate,
        ad_allocated_emissions=allocated,
        ad_estimated_total_emissions=estimate,
        total_emissions=allocated,
        unitLabel="tCO2e",
    )


def _c15_investment_specific(row: _Row) -> dict[str, Any]:
    total = jsnum.add(row.num_raw("is_investee_scope_1"), row.num_raw("is_investee_scope_2"))
    share = 1.0
    if truthy(row.get("is_share_investment")):
        share = number(row.get("is_share_investment"))
    elif truthy(row.get("is_investment_amount")) and truthy(row.get("is_total_value")):
        share = jsnum.div(
            number(row.get("is_investment_amount")), number(row.get("is_total_value"))
        )
    # Divided by the share, not multiplied; a NaN or 0 share gives 0.
    allocated = jsnum.div(total, share) if truthy(share) else 0.0
    return row.result(
        allocated, total_emissions=total, is_allocated_emissions=allocated, unitLabel="tCO2e"
    )


_FUEL = _Branch(_fuel_without_factor, _swallowed(_fuel_lookup))
_FUEL_WITH_FACTOR = _Branch(_fuel_with_factor, _swallowed(_fuel_lookup))
_WASTE = _Branch(_waste, _waste_lookup)

_CATEGORIES: dict[str, dict[str, _Branch]] = {
    "C1": {
        "average_data_method": _Branch(_c1_average, _c1_average_lookup),
        "hybrid_method": _manual(_c1_hybrid),
        "spend_based_method": _Branch(_c1_spend, _c1_spend_lookup),
        "supplier_specific_method": _manual(_c1_supplier),
    },
    "C2": {
        "average_product_based_method": _manual(_c2_average_product),
        "average_spend_based_method": _Branch(_c2_spend, _c2_spend_lookup),
        "hybrid_method": _manual(_c2_hybrid),
        "supplier_specific_method": _manual(_c2_supplier),
    },
    "C3": {
        "average_data_method": _Branch(_c3_average, _swallowed(_c3_average_lookup)),
        "supplier_specific_method": _manual(_c3_supplier),
    },
    "C4": {
        "distance_based_method": _Branch(_c4_distance, _distance_lookup),
        "fuel_based_method": _FUEL,
        "spend_based_method": _Branch(_c4_spend, _c4_spend_lookup),
        "site_specific_method": _manual(_site_specific),
        "average_data_method": _manual(_storage_average),
    },
    "C5": {
        "average_data_method": _manual(_c5_average),
        "supplier_specific_method": _manual(_c5_supplier),
        "waste_type_specific_method": _WASTE,
        "waste_specific_method": _WASTE,
    },
    "C6": {
        "distance_based_method": _Branch(_c6_distance, _c6_distance_lookup),
        "fuel_based_method": _FUEL_WITH_FACTOR,
        "spend_based_method": _Branch(_purchase_value_spend, _country_product_lookup),
    },
    "C7": {
        "average_data_method": _Branch(_c7_average, _c7_average_lookup),
        "distance_based_method": _Branch(_c7_distance, _distance_lookup),
        "fuel_based_method": _FUEL_WITH_FACTOR,
    },
    "C8": {
        "asset_specific_method": _manual(
            _asset_specific("as_scope1_emissions", "as_scope2_emissions")
        ),
        "average_data_method": _manual(_floor_area),
        "lesor_specific_method": _manual(_lessor_specific("ls_total_scope1", "ls_total_scope2")),
    },
    "C9": {
        "distance_based_method": _Branch(_c9_distance, _distance_lookup),
        "spend_based_method": _Branch(_purchase_value_spend, _country_product_lookup),
        "fuel_based_method": _FUEL,
        "site_specific_method": _manual(_site_specific),
        "average_data_method": _manual(_storage_average),
    },
    "C10": {
        "average_data_method": _manual(_product("ad_quantity_processed", "ad_emission_factor")),
        "site_specific_method": _manual(_c10_site),
    },
    "C11": {
        "average_data_method": _manual(
            _product(
                "ad_units_sold", "ad_avg_annual_energy_use", "ad_avg_lifetime", "ad_emission_factor"
            )
        ),
        "direct_use_phase_emissions": _manual(
            _product(
                "units_sold",
                "annual_energy_use",
                "avg_lifetime",
                "emission_factor",
                defaults={"avg_lifetime": 1},
            )
        ),
        "indirect_use_phase_method": _manual(_product("iu_units_sold", "iu_emission_factor")),
    },
    "C12": {
        "average_data_method": _manual(_c12_average),
        "material_composition_method": _manual(_c12_material),
        "supplier_specific_method": _manual(_c12_supplier),
        "waste_specific_method": _WASTE,
    },
    "C13": {
        "asset_specific_method": _manual(_asset_specific("as_scope_1", "as_scope_2")),
        "average_data_method": _manual(_floor_area),
        "lesor_specific_method": _manual(_lessor_specific("ls_total_scope_1", "ls_total_scope_2")),
    },
    "C14": {
        "average_data_method": _manual(_c14_average),
        "frenchises_specific_method": _manual(_c14_franchise_specific),
    },
    "C15": {
        "average_data_method": _manual(_c15_average),
        "investmentspecific_method": _manual(_c15_investment_specific),
    },
}


def _branch(
    code: str, year: int, payload: Mapping[str, Any], config: Mapping[str, Any]
) -> tuple[_Branch, _Row] | None:
    """The dispatcher (calculate-ghg-emission.ts:1032-1042): the upper-cased code, or a bare
    "1" to "15"; a methodology matched with ===. None is today's `{emissions: 0, ...}`."""
    upper = code.upper()
    category = _CATEGORIES.get(upper) or _CATEGORIES.get(f"C{upper}" if upper.isdecimal() else "")
    if category is None:
        return None
    methodology = get(payload, "methodology")
    if not isinstance(methodology, str) or methodology not in category:
        return None
    return category[methodology], _Row(payload, config, str(year), methodology)


def _json_value(value: Any) -> Any:
    """A result value as JSON.stringify writes it: numbers by their text, NaN and ±Infinity as
    null. Raw payload values pass through."""
    if isinstance(value, float):
        return jsnum.json_number(value)
    return value


def calculate_protocol(
    code: str, year: int, payload: Mapping[str, Any], config: Mapping[str, Any]
) -> ProtocolCalculation:
    """`calculateEmissionForGhg`: dispatch on the upper-cased code and `payload["methodology"]`."""
    found = _branch(code, year, payload, config)
    resolved: Resolved | None = None
    if found is None:
        raw: dict[str, Any] = {"emissions": 0.0, "emissionFactor": 0.0, "source": None}
    else:
        branch, row = found
        resolved = branch.lookup(row) if branch.lookup else None
        raw = branch.compute(row, resolved)

    try:
        emission_js = jsnum.result(raw["emissions"])
    except jsnum.NotFinite:
        raise CalculationError(NOT_FINITE) from None
    # JSON.stringify drops undefined values, so those keys are absent.
    result = {k: _json_value(v) for k, v in raw.items() if v is not UNDEFINED}

    factor = result.get("emissionFactor")
    return ProtocolCalculation(
        emission_js=emission_js,
        column=column_value(emission_js),
        result=result,
        factor=factor if isinstance(factor, Decimal) else None,
        source_key=_text(result.get("source")),
        source_label=_text(result.get("sourceLabel")),
        unit_label=_text(result.get("unitLabel")),
        context_key=resolved.context_key if resolved else None,
        unit_key=resolved.unit_key if resolved else None,
        picked=resolved is not None,
    )


def pick_protocol(
    code: str, year: int, payload: Mapping[str, Any], config: Mapping[str, Any]
) -> Pick | None:
    """The factor `calculate_protocol` would take from the tables, with the same errors; None
    when the branch uses typed values (a manual method, a typed spend factor, or a swallowed
    lookup that failed)."""
    found = _branch(code, year, payload, config)
    if found is None:
        return None
    branch, row = found
    resolved = branch.lookup(row) if branch.lookup else None
    if resolved is None:
        return None
    if not jsnum.is_finite(resolved.value):
        raise CalculationError(NOT_FINITE)
    return Pick(
        factor=exact_factor(resolved),
        source_key=_text(resolved.source_key),
        source_label=_text(resolved.source_label),
        unit_label=_text(resolved.unit_label),
        context_key=resolved.context_key,
        unit_key=resolved.unit_key,
        reused_stored_factor=False,
    )
