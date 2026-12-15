"""Form validation, option/unit/source resolution, and factor selection.

Pure Python port of the legacy TypeScript form engine (`validators.ts`, `resolvers.ts`,
`calculate-emission.ts`, `calculate-ghg-emission.ts`) with no Django or database dependencies.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any

# bulk-import-utils.ts:11-29
MONTH_MAP_TO_NUM: dict[str, str] = {
    "january": "1",
    "jan": "1",
    "1": "1",
    "01": "1",
    "february": "2",
    "feb": "2",
    "2": "2",
    "02": "2",
    "march": "3",
    "mar": "3",
    "3": "3",
    "03": "3",
    "april": "4",
    "apr": "4",
    "4": "4",
    "04": "4",
    "may": "5",
    "5": "5",
    "05": "5",
    "june": "6",
    "jun": "6",
    "6": "6",
    "06": "6",
    "july": "7",
    "jul": "7",
    "7": "7",
    "07": "7",
    "august": "8",
    "aug": "8",
    "8": "8",
    "08": "8",
    "september": "9",
    "sept": "9",
    "sep": "9",
    "9": "9",
    "09": "9",
    "october": "10",
    "oct": "10",
    "10": "10",
    "november": "11",
    "nov": "11",
    "11": "11",
    "december": "12",
    "dec": "12",
    "12": "12",
}

SHORT_MONTH_NAMES: tuple[str, ...] = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)

# resolvers.ts:257-262
_MONTH_NUM_TO_SHORT: dict[str, str] = {
    **{str(i): name for i, name in enumerate(SHORT_MONTH_NAMES, start=1)},
    **{name: name for name in SHORT_MONTH_NAMES},
}


class FactorLookupError(ValueError):
    """Raised when factor or source resolution fails with a legacy error message."""


@dataclass(frozen=True)
class PickedFactor:
    """Resolved emission factor and metadata for an entry."""

    factor: Decimal
    source_key: str | None
    source_label: str | None
    unit_label: str | None


def _is_empty(value: Any) -> bool:
    return value is None or value == ""


def _cast_number(value: Any) -> Decimal | None:
    """Yup 1.7.1 number() rejects NaN but lets infinities proceed to the max test."""
    if isinstance(value, str):
        # ECMAScript whitespace includes the BOM but excludes Python's extra controls.
        value = re.sub(
            r"[\t-\r \xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]", "", value
        )
        if re.fullmatch(r"0(?:[xX][0-9a-fA-F]+|[bB][01]+|[oO][0-7]+)", value):
            return Decimal(int(value, 0))
        if not re.fullmatch(
            r"[+-]?(?:Infinity|(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)", value
        ):
            return None
    elif isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        return None
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        return None
    return None if number.is_nan() else number


def _js_string(value: Any) -> str:
    """Stringify a non-null scalar for select tests and resolver keys."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return value
    number = Decimal(str(value))
    if not number.is_finite():
        return str(number)
    if not number:
        return "0"
    # JS switches to scientific notation outside [1e-6, 1e21).
    if -6 <= number.adjusted() < 21:
        text = format(number, "f")
        return text.rstrip("0").rstrip(".") if "." in text else text
    mantissa, exponent = format(number, "e").split("e")
    return f"{mantissa.rstrip('0').rstrip('.')}e{exponent}"


def _parse_decimal(value: Any) -> Decimal | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, Decimal):
        return value if value.is_finite() else None
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        d = Decimal(str(value))
        return d if d.is_finite() else None
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return None
        try:
            d = Decimal(stripped)
        except InvalidOperation:
            return None
        return d if d.is_finite() else None
    return None


def _lookup_year_bucket(
    emission_factors: Mapping[str, Any],
    key: str,
    year: int | str,
) -> Mapping[str, Any] | None:
    """Exact-then-case-insensitive context key lookup for the year (resolvers.ts:139-154)."""
    year_str = str(year)
    year_int = int(year) if str(year).isdigit() else None

    def _from_context(ctx_data: Any) -> Mapping[str, Any] | None:
        if not isinstance(ctx_data, Mapping):
            return None
        bucket = ctx_data.get(year_str)
        if bucket is None and year_int is not None:
            bucket = ctx_data.get(year_int)
        return bucket if isinstance(bucket, Mapping) else None

    bucket = _from_context(emission_factors.get(key))
    if bucket is not None:
        return bucket

    key_lower = key.lower()
    for candidate_key, ctx_data in emission_factors.items():
        if candidate_key.lower() == key_lower:
            return _from_context(ctx_data)
    return None


def _build_context_key(
    depends_on: Sequence[str],
    payload: Mapping[str, Any],
) -> str:
    """Join non-empty dependency values in order with dots (resolvers.ts:134-137)."""
    parts: list[str] = []
    for dep in depends_on:
        val = payload.get(dep)
        if val and val == val:  # NaN is falsy in JavaScript.
            parts.append(_js_string(val))
    return ".".join(parts)


def resolve_depends_on(
    depends_on: Sequence[str] | Mapping[str, Any],
    payload: Mapping[str, Any],
) -> list[str]:
    """Resolve static or conditional dependsOn list (resolvers.ts:54-71)."""
    if isinstance(depends_on, Sequence) and not isinstance(depends_on, (str, bytes)):
        return list(depends_on)
    if isinstance(depends_on, Mapping) and "conditional" in depends_on:
        conditional = depends_on["conditional"]
        field_value = payload.get(conditional["field"])
        cases: Mapping[str, Sequence[str]] = conditional["cases"]
        if field_value and field_value in cases:
            return list(cases[field_value])
        return list(cases["default"])
    return []


def _resolve_options(
    config: Mapping[str, Any],
    resolver_name: str,
    depends_on: Sequence[str],
    payload: Mapping[str, Any],
) -> list[dict[str, Any]]:
    """Walk resolver option tree by dependency values (resolvers.ts:74-124)."""
    resolver_root = config.get("resolver")
    if not isinstance(resolver_root, Mapping):
        return []
    result: Any = resolver_root.get(resolver_name)
    if not result:
        return []

    if depends_on and not all(not _is_empty(payload.get(dep)) for dep in depends_on):
        return []

    for dep in depends_on:
        value = payload.get(dep)
        if not value:
            return []
        if not isinstance(result, Mapping):
            return []
        if result.get(value):
            result = result[value]
            continue
        val_lower = str(value).lower()
        matched = next(
            (v for k, v in result.items() if k.lower() == val_lower),
            None,
        )
        if matched is not None:
            result = matched
            continue
        return []

    return list(result) if isinstance(result, list) else []


def get_available_units(
    config: Mapping[str, Any],
    payload: Mapping[str, Any],
    *,
    year: int | str,
    depends_on: Sequence[str] | Mapping[str, Any],
) -> list[dict[str, Any]]:
    """Return available unit options for context key and year (resolvers.ts:127-162)."""
    emission_factors = config.get("emissionFactors")
    if not isinstance(emission_factors, Mapping):
        return []

    resolved_deps = resolve_depends_on(depends_on, payload)
    key = _build_context_key(resolved_deps, payload)
    factor_data = _lookup_year_bucket(emission_factors, key, year)
    if not factor_data:
        return []

    return [
        {"value": unit, "label": (data.get("label") if isinstance(data, Mapping) else None) or unit}
        for unit, data in factor_data.items()
    ]


def _resolve_unit_bucket(
    config: Mapping[str, Any],
    payload: Mapping[str, Any],
    *,
    year: int | str,
    depends_on: Sequence[str] | Mapping[str, Any],
) -> Mapping[str, Any] | None:
    """Shared lookup for source helpers: exclude unit field from key (resolvers.ts:171-204)."""
    emission_factors = config.get("emissionFactors")
    if not isinstance(emission_factors, Mapping):
        return None

    resolved_deps = resolve_depends_on(depends_on, payload)
    unit_field_id = next(
        (dep for dep in resolved_deps if dep == "unit" or dep.endswith("_unit")),
        None,
    )
    unit = payload.get(unit_field_id) if unit_field_id else None
    if not unit:
        return None

    deps_without_unit = [dep for dep in resolved_deps if dep != unit_field_id]
    key_without_unit = _build_context_key(deps_without_unit, payload)
    factor_data = _lookup_year_bucket(emission_factors, key_without_unit, year)
    if not factor_data:
        return None

    unit_data = factor_data.get(unit)
    return unit_data if isinstance(unit_data, Mapping) else None


def has_multiple_sources(
    config: Mapping[str, Any],
    payload: Mapping[str, Any],
    *,
    year: int | str,
    depends_on: Sequence[str] | Mapping[str, Any],
) -> bool:
    """True when unit has >1 source, ignoring month filter (resolvers.ts:165-207)."""
    unit_data = _resolve_unit_bucket(config, payload, year=year, depends_on=depends_on)
    if not unit_data:
        return False
    sources = unit_data.get("source")
    return isinstance(sources, Mapping) and len(sources) > 1


def get_available_sources(
    config: Mapping[str, Any],
    payload: Mapping[str, Any],
    *,
    year: int | str,
    depends_on: Sequence[str] | Mapping[str, Any],
) -> list[dict[str, Any]]:
    """Return available sources for unit, filtered by month (resolvers.ts:210-285)."""
    unit_data = _resolve_unit_bucket(config, payload, year=year, depends_on=depends_on)
    raw_sources = unit_data.get("source") if unit_data else None
    sources: Mapping[str, Any] = raw_sources if isinstance(raw_sources, Mapping) else {}

    month_val = payload.get("month")
    month_name = _MONTH_NUM_TO_SHORT.get(str(month_val)) if month_val else None

    source_options: list[dict[str, Any]] = []
    for source_key, data in sources.items():
        if not isinstance(data, Mapping):
            continue
        applicable = data.get("applicableMonths")
        if month_name and isinstance(applicable, list) and month_name not in applicable:
            continue
        source_options.append({"value": source_key, "label": data.get("name") or source_key})

    # Fallback for India when specific lookup yields no sources (resolvers.ts:279-282).
    country = payload.get("country") or payload.get("sb_country") or payload.get("ad_country")
    if not source_options and country == "india":
        return [{"value": "exiobase_3", "label": "EXIOBASE 3"}]

    return source_options


def get_field_options(
    config: Mapping[str, Any],
    field: Mapping[str, Any],
    payload: Mapping[str, Any],
    *,
    year: int | str,
) -> list[dict[str, Any]]:
    """Resolve static or resolver-driven options for a field (resolvers.ts:34-51)."""
    options = field.get("options")
    if not isinstance(options, Mapping):
        return []
    static = options.get("static")
    if isinstance(static, list):
        return list(static)

    resolver_name = options.get("resolver")
    depends_on = options.get("dependsOn")
    if not resolver_name:
        return []
    if resolver_name == "getAvailableUnits":
        return (
            get_available_units(config, payload, year=year, depends_on=depends_on)
            if depends_on
            else []
        )
    # Source membership uses the config tree, even when month-filtered sources exist.
    if depends_on is not None:
        resolved_deps = resolve_depends_on(depends_on, payload)
        return _resolve_options(config, resolver_name, resolved_deps, payload)
    return []


def _evaluate_conditions(
    conditions: Sequence[Mapping[str, Any]],
    payload: Mapping[str, Any],
) -> bool:
    """Evaluate all conditions with AND semantics (validators.ts:215-249)."""
    for condition in conditions:
        field_name = condition.get("field", "")
        operator = condition.get("operator")
        target = condition.get("value")
        field_value = payload.get(field_name)

        if operator in ("equals", "==="):
            if field_name == "methodology":
                if str(field_value).lower() != str(target).lower():
                    return False
            elif field_value != target:
                return False
        elif operator == "in":
            if not isinstance(target, (list, tuple, set)) or field_value not in target:
                return False
        elif operator == "notIn":
            if not isinstance(target, (list, tuple, set)) or field_value in target:
                return False
        elif operator == "isNotEmpty":
            if _is_empty(field_value):
                return False
        elif operator == "notEquals":
            if field_value == target:
                return False
        else:
            return False
    return True


def _execute_resolver(
    config: Mapping[str, Any],
    resolver_name: str,
    payload: Mapping[str, Any],
    depends_on: Sequence[str] | Mapping[str, Any],
    *,
    year: int | str,
    context: Mapping[str, Any] | None = None,
) -> Any:
    """Dispatch named resolvers for visibility and required.when (resolvers.ts:313-339)."""
    default_values = (context or {}).get("defaultValues") or {}
    if resolver_name == "getAvailableUnits":
        return get_available_units(config, payload, year=year, depends_on=depends_on)
    if resolver_name == "hasMultipleSources":
        return has_multiple_sources(config, payload, year=year, depends_on=depends_on)
    if resolver_name == "getAvailableSources":
        return get_available_sources(config, payload, year=year, depends_on=depends_on)
    if resolver_name == "isNewEntry":
        return not default_values.get("id") or (
            not default_values.get("origin_airport") and not default_values.get("air_origin")
        )
    if resolver_name == "isEditingHistoricalEntry":
        return (
            bool(default_values.get("id"))
            and not default_values.get("origin_airport")
            and not default_values.get("air_origin")
        )
    if resolver_name == "hasAirportCodes":
        return bool(default_values) and bool(
            default_values.get("origin_airport") or default_values.get("air_origin")
        )
    if resolver_name == "showAirportFields":
        is_new = not default_values.get("id") or (
            not default_values.get("origin_airport") and not default_values.get("air_origin")
        )
        has_codes = bool(default_values) and bool(
            default_values.get("origin_airport") or default_values.get("air_origin")
        )
        return is_new or has_codes
    resolved_deps = resolve_depends_on(depends_on, payload)
    return _resolve_options(config, resolver_name, resolved_deps, payload)


def is_field_visible(
    config: Mapping[str, Any],
    field: Mapping[str, Any],
    payload: Mapping[str, Any],
    *,
    year: int | str,
    context: Mapping[str, Any] | None = None,
) -> bool:
    """Check whether a field is visible for the given payload (validators.ts:179-213)."""
    visibility = field.get("visibility")
    if not isinstance(visibility, Mapping):
        return True
    if visibility.get("hidden") is True:
        return False

    condition_result = True
    resolver_result = True

    conditions = visibility.get("conditions")
    if isinstance(conditions, Sequence):
        condition_result = _evaluate_conditions(conditions, payload)

    resolver_name = visibility.get("resolver")
    if resolver_name:
        depends_on = (field.get("options") or {}).get("dependsOn") or []
        resolver_result = bool(
            _execute_resolver(
                config,
                resolver_name,
                payload,
                depends_on,
                year=year,
                context=context,
            )
        )

    return condition_result and resolver_result


def _is_field_required(
    config: Mapping[str, Any],
    field: Mapping[str, Any],
    payload: Mapping[str, Any],
    *,
    year: int | str,
    context: Mapping[str, Any] | None = None,
) -> bool:
    """Evaluate static or conditional required rule (validators.ts:145-177)."""
    validation = field.get("validation")
    if not isinstance(validation, Mapping):
        return False
    required = validation.get("required")
    if not required:
        return False
    if isinstance(required, bool):
        return required
    if isinstance(required, Mapping):
        when = required.get("when")
        if not isinstance(when, Mapping):
            return False
        conditions = when.get("conditions")
        if isinstance(conditions, Sequence):
            return _evaluate_conditions(conditions, payload)
        resolver_name = when.get("resolver")
        if resolver_name:
            depends_on = (field.get("options") or {}).get("dependsOn") or []
            return bool(
                _execute_resolver(
                    config,
                    resolver_name,
                    payload,
                    depends_on,
                    year=year,
                    context=context,
                )
            )
    return False


def _is_valid_month_alias(value: Any, options: Sequence[Mapping[str, Any]]) -> bool:
    """Match month aliases ('January', '01', '1', 'Jan') to options (validators.ts:116-128)."""
    month_num = MONTH_MAP_TO_NUM.get(str(value).strip().lower())
    if not month_num:
        return False
    short_name = SHORT_MONTH_NAMES[int(month_num) - 1].lower()
    return any(
        str(opt.get("value", "")) == month_num
        or str(opt.get("label", "")).lower() == short_name
        or str(opt.get("value", "")).lower() == short_name
        for opt in options
    )


def validate(
    config: Mapping[str, Any],
    payload: Mapping[str, Any],
    *,
    year: int | str,
    bulk: bool = False,
    context: Mapping[str, Any] | None = None,
) -> dict[str, str]:
    """Validate a submitted answer against one question config (validators.ts:8-143).

    Returns a mapping of field id -> first error message in field order.
    """
    errors: dict[str, str] = {}
    fields = config.get("fields") or []

    for field in fields:
        field_id = field["id"]
        label = field.get("label") or field_id
        field_type = field.get("type")

        if not is_field_visible(config, field, payload, year=year, context=context):
            continue
        if bulk and field.get("hideInExcel"):
            continue

        value = payload.get(field_id)
        validation = field.get("validation")
        is_required = _is_field_required(config, field, payload, year=year, context=context)

        if field_type == "number":
            if value is None:
                if is_required:
                    msg = (validation or {}).get("requiredMessage") or f"{label} is required"
                    errors[field_id] = msg
                continue
            num = _cast_number(value)
            if num is None:
                errors[field_id] = f"{label} must be a number"
                continue
            # Minimum check is intentionally disabled to match validators.ts:61-67.
            if isinstance(validation, Mapping) and validation.get("max") is not None:
                max_val = Decimal(str(validation["max"]))
                if num > max_val:
                    msg = (
                        validation.get("maxMessage")
                        or f"{label} must be at most {validation['max']}"
                    )
                    errors[field_id] = msg
            continue

        if is_required and _is_empty(value):
            msg = (validation or {}).get("requiredMessage") or f"{label} is required"
            errors[field_id] = msg
            continue

        if _is_empty(value):
            continue

        if field_type == "text" and isinstance(validation, Mapping) and validation.get("pattern"):
            # JavaScript without the u flag matches ASCII only for \d and \w (its \s still matches
            # Unicode spaces, which re.ASCII drops; no form file has a pattern today).
            if not re.search(str(validation["pattern"]), str(value), re.ASCII):
                msg = validation.get("patternMessage") or f"{label} format is invalid"
                errors[field_id] = msg
            continue

        if field_type == "select":
            options = get_field_options(config, field, payload, year=year)
            if not options:
                continue
            value = _js_string(value)
            is_valid = any(
                opt.get("value") == value or opt.get("label") == value for opt in options
            )
            if not is_valid and (field_id in ("month", "_month") or str(label).lower() == "month"):
                is_valid = _is_valid_month_alias(value, options)
            if not is_valid:
                errors[field_id] = f'{label} is invalid: "{value}"'

    return errors


def _lookup_factor_entry(
    config: Mapping[str, Any],
    payload: Mapping[str, Any],
    *,
    year: int | str,
    unit_field_id: str = "unit",
    depends_on_override: Sequence[str] | Mapping[str, Any] | None = None,
    missing_entry_message: str = "Emission factor not found for provided inputs",
) -> tuple[Mapping[str, Any], str]:
    """Build context key and fetch exact year/unit entry (calculate-emission.ts:243-279)."""
    unit_value = payload.get(unit_field_id)
    if not unit_value:
        raise FactorLookupError("Unit must be selected for emission calculation")

    unit_field = next(
        (f for f in (config.get("fields") or []) if f.get("id") == unit_field_id),
        None,
    )
    depends_on = depends_on_override or (
        (unit_field.get("options") or {}).get("dependsOn") if unit_field else None
    )
    if not depends_on:
        raise FactorLookupError("Unit field dependencies not found in configuration")

    resolved_deps = resolve_depends_on(depends_on, payload)
    key = _build_context_key(resolved_deps, payload)
    if not key:
        raise FactorLookupError("Required fields for emission factor key are missing")

    emission_factors = config.get("emissionFactors") or {}
    year_str = str(year)
    ctx_years = emission_factors.get(key) or {}
    year_bucket = ctx_years.get(year_str)
    if year_bucket is None and year_str.isdigit():
        year_bucket = ctx_years.get(int(year_str))
    factor_entry = (year_bucket or {}).get(unit_value)

    if not isinstance(factor_entry, Mapping):
        if missing_entry_message == "__ghg__":
            raise FactorLookupError(f"Emission factor not found for key: {key}")
        raise FactorLookupError(missing_entry_message)

    return factor_entry, str(unit_value)


def pick_factor(
    config: Mapping[str, Any],
    payload: Mapping[str, Any],
    *,
    year: int | str,
    unit_field_id: str = "unit",
    depends_on_override: Sequence[str] | Mapping[str, Any] | None = None,
) -> PickedFactor:
    """Resolve and pick factor + source for Q1-Q19 (calculate-emission.ts:242-287, 681-745)."""
    factor_entry, unit_value = _lookup_factor_entry(
        config,
        payload,
        year=year,
        unit_field_id=unit_field_id,
        depends_on_override=depends_on_override,
    )

    requested_source = payload.get("emissionSource") or payload.get("source") or None
    sources = factor_entry.get("source")
    if isinstance(sources, Mapping) and len(sources) > 0:
        source_keys = list(sources.keys())
        source_key = requested_source

        # Bulk import sends display names; fall back to trimmed case-insensitive name/label match.
        if requested_source and requested_source not in sources:
            normalized = str(requested_source).strip().lower()
            matched = next(
                (
                    k
                    for k in source_keys
                    if str((sources[k] or {}).get("name") or "").strip().lower() == normalized
                    or str((sources[k] or {}).get("label") or "").strip().lower() == normalized
                ),
                None,
            )
            if matched is not None:
                source_key = matched

        source_key = source_key or source_keys[0]
        if not source_key or source_key not in sources:
            raise FactorLookupError("Emission source not found for provided inputs")

        source_data = sources[source_key]
        raw_factor = source_data.get("factor") if isinstance(source_data, Mapping) else None
        factor = Decimal("0") if raw_factor is None else _parse_decimal(raw_factor)
        if factor is None:
            raise FactorLookupError("Emission source not found for provided inputs")

        source_label = (
            (source_data.get("name") or source_data.get("label"))
            if isinstance(source_data, Mapping)
            else None
        )
        return PickedFactor(
            factor=factor,
            source_key=str(source_key),
            source_label=source_label,
            unit_label=factor_entry.get("label") or unit_value or None,
        )

    if "factor" in factor_entry and factor_entry["factor"] is not None:
        factor = _parse_decimal(factor_entry["factor"])
        if factor is None:
            raise FactorLookupError("Emission source not found for provided inputs")
        return PickedFactor(
            factor=factor,
            source_key=None,
            source_label="-",
            unit_label=factor_entry.get("label") or unit_value or None,
        )

    raise FactorLookupError("Emission source not found for provided inputs")


def pick_factor_ghg(
    config: Mapping[str, Any],
    payload: Mapping[str, Any],
    *,
    year: int | str,
    unit_field_id: str = "unit",
    depends_on_override: Sequence[str] | Mapping[str, Any] | None = None,
) -> PickedFactor:
    """Resolve factor + source for GHG Protocol C1-C15 (calculate-ghg-emission.ts:14-66).

    Uses payload.source or first key; missing source or non-numeric factor yields 0.
    """
    factor_entry, unit_value = _lookup_factor_entry(
        config,
        payload,
        year=year,
        unit_field_id=unit_field_id,
        depends_on_override=depends_on_override,
        missing_entry_message="__ghg__",
    )

    sources = factor_entry.get("source")
    source_map: Mapping[str, Any] = sources if isinstance(sources, Mapping) else {}
    source_keys = list(source_map.keys())
    source_key = payload.get("source") or (source_keys[0] if source_keys else None)
    source_data = source_map.get(source_key) if source_key else None

    raw_factor = source_data.get("factor") if isinstance(source_data, Mapping) else None
    parsed = _parse_decimal(raw_factor) if raw_factor is not None else None
    factor = parsed if parsed is not None else Decimal("0")

    source_label = (source_data.get("name") if isinstance(source_data, Mapping) else None) or "-"

    return PickedFactor(
        factor=factor,
        source_key=str(source_key) if source_key is not None else None,
        source_label=source_label,
        unit_label=factor_entry.get("label") or unit_value or None,
    )
