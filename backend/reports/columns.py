"""The GHG report's detail tables: columns and cells from the question's form, as today's
`getConfigColumnMeta` and `mapConfigEntryToRow` build them (config-driven-export.ts).

- The form is the one for the report's start year (`getQuestionJSON(ques_code, entry_year)`,
  GetReportSummary.tsx:217), joined with its published set and factors keyed under that year
  (`ghg.config.entry_config`). A question without a form or set has no config: only the fixed
  columns, and it counts as neither Q19 nor a GHG Protocol form (today reads `config.id`).
- `unit_label` is the label GetReportSummary.tsx:224-296 writes into every row before the
  renderers read it.
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC
from decimal import Decimal
from typing import Any, Final

from ghg import validation
from ghg.config import ConfigNotFound, entry_config
from ghg.legacy_config import MissingFormData
from reports.numbers import DASH, format_report_number
from reports.summary import ReportEntry

MONTHS: Final = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
# What `getHiddenGridColumns(code, undefined)` hides: Source and Emission Factor. Only reached when
# a GHG Protocol form is read without entries (the Excel table width, export-excel/route.tsx:409).
_HIDDEN_WITHOUT_METHODOLOGY: Final = ("C8", "C10", "C11", "C13", "C14", "C15")

type Config = dict[str, Any]


@dataclass(frozen=True)
class Column:
    header: str
    is_numeric: bool


def load_config(code: str, year: int) -> Config | None:
    method = "ghgp" if code.startswith("C") and len(code) <= 3 else "defra"
    try:
        config, _ = entry_config(code, year, None, False, method=method)
    except ConfigNotFound, MissingFormData:
        return None
    return config


def configs_for(codes: Iterable[str], year: int) -> dict[str, Config | None]:
    return {code: load_config(code, year) for code in dict.fromkeys(codes)}


def is_protocol_form(code: str, config: Config | None) -> bool:
    """`config.id.startsWith("C")`."""
    return config is not None and code.startswith("C")


def _is_q19(code: str, config: Config | None) -> bool:
    return config is not None and code.startswith("Q19")


def emissions_header(code: str, config: Config | None) -> str:
    return "Avoided Emissions (TCO2Eq)" if _is_q19(code, config) else "GHG Emissions (TCO2Eq)"


def _js_text(value: Any) -> str:
    """`String(value)` for the scalars a payload holds."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return ",".join(_js_text(v) for v in value)
    if isinstance(value, dict):
        return "[object Object]"
    number = Decimal(str(value))
    if not number.is_finite():
        return str(number)
    if not number:
        return "0"
    if -6 <= number.adjusted() < 21:
        text = format(number, "f")
        return text.rstrip("0").rstrip(".") if "." in text else text
    mantissa, exponent = format(number, "e").split("e")
    return f"{mantissa.rstrip('0').rstrip('.')}e{exponent}"


def _truthy(value: Any) -> bool:
    """JavaScript truthiness for payload values."""
    if value is None or value is False or value == "":
        return False
    if isinstance(value, Decimal):
        return not value.is_nan() and value != 0
    if isinstance(value, int | float):
        return value == value and value != 0
    return True


def _unit_context(code: str, info: Mapping[str, Any], type_: Any) -> str | None:
    """The factor key per question (GetReportSummary.tsx:236-276)."""
    klass, air_type, fuel_type = info.get("class"), info.get("air_type"), info.get("fuel_type")
    t = _js_text(type_)
    if code == "Q10":
        if _truthy(klass) and _truthy(air_type):
            return f"{t}.{_js_text(klass)}.{_js_text(air_type)}"
        return None
    if code == "Q16":
        if type_ == "cars_by_size" and _truthy(klass) and _truthy(air_type):
            return f"{t}.{_js_text(klass)}.{_js_text(air_type)}"
        if _truthy(air_type):
            return f"{t}.{_js_text(air_type)}"
        return None
    if code in ("Q13", "Q18"):
        if type_ == "vans" and _truthy(fuel_type) and _truthy(klass):
            return f"{t}.{_js_text(fuel_type)}.{_js_text(klass)}"
        if type_ == "freight_flights" and _truthy(klass) and _truthy(air_type):
            return f"{t}.{_js_text(klass)}.{_js_text(air_type)}"
        if _truthy(klass):
            return f"{t}.{_js_text(klass)}"
        return None
    return t


def _label_in(context: Any, entry_year: int, unit: Any) -> Any:
    if not isinstance(context, Mapping):
        return None
    year_data = context.get(str(entry_year))
    if isinstance(year_data, Mapping):
        found = year_data.get(_js_text(unit))
        if isinstance(found, Mapping) and _truthy(found.get("label")):
            return found["label"]
    direct = context.get(_js_text(unit))
    if isinstance(direct, Mapping) and _truthy(direct.get("label")):
        return direct["label"]
    return None


def unit_label(code: str, info: Mapping[str, Any], config: Config | None, entry_year: int) -> Any:
    """`unitLabel || unit`: the factor table's label for the row's unit, else the unit itself.

    Factors sit under the report's start year only, so a row of another year finds no label
    (today's lookup by `entry.entry_year`)."""
    unit = info.get("unit")
    factors = config.get("emissionFactors") if config else None
    label = None
    if isinstance(factors, Mapping) and factors and _truthy(unit):
        type_ = info.get("type")
        if _truthy(type_):
            key = _unit_context(code, info, type_)
            if key and _truthy(factors.get(key)):
                label = _label_in(factors[key], entry_year, unit)
            if not _truthy(label) and _truthy(factors.get(_js_text(type_))):
                label = _label_in(factors[_js_text(type_)], entry_year, unit)
    return label if _truthy(label) else unit


def payload(entry: ReportEntry, config: Config | None) -> dict[str, Any]:
    """The row's `formPayload` as the renderers read it."""
    return {
        **entry.info,
        "unitLabel": unit_label(entry.question_code, entry.info, config, entry.year),
    }


def _is_remark(field: Mapping[str, Any]) -> bool:
    label = str(field.get("label") or "").lower()
    ident = str(field.get("id") or "").lower()
    return label in ("remarks", "remark") or ident.endswith(("remarks", "remark"))


def _shown_fields(code: str, config: Config | None, methodology: Any) -> list[dict[str, Any]]:
    """Fields with a column: not hidden or airport search, shown in the entry table, first of their
    id, of the methodology asked for (GHG Protocol), and not a remark (one Remarks column ends
    every table). config-driven-export.ts:58-96 and :221-252."""
    fields: list[dict[str, Any]] = []
    seen: set[str] = set()
    is_ghg = is_protocol_form(code, config)
    for field in (config or {}).get("fields") or []:
        if field.get("type") in ("hidden", "airport_autocomplete"):
            continue
        visibility = field.get("visibility") or {}
        if visibility.get("showInEntryTable") is False:
            continue
        if field.get("id") in seen:
            continue
        seen.add(field.get("id"))
        conditions = visibility.get("conditions")
        if is_ghg and _truthy(methodology) and conditions:
            condition = next(
                (
                    c
                    for c in conditions
                    if c.get("field") == "methodology" and c.get("operator") == "equals"
                ),
                None,
            )
            if condition is not None and condition.get("value") != methodology:
                continue
        if _is_remark(field):
            continue
        fields.append(field)
    return fields


def _header(field: Mapping[str, Any]) -> str:
    table = (field.get("visibility") or {}).get("table") or {}
    custom = table.get("columnHeaderLabel")
    custom = custom.strip() if isinstance(custom, str) else ""
    return custom or field.get("label") or field.get("id") or "Field"


def _has_value(value: Any) -> bool:
    return value is not None and value != "" and value != DASH


def _source_and_factor_shown(
    code: str, config: Config | None, entries: Sequence[ReportEntry] | None
) -> tuple[bool, bool]:
    """GHG Protocol tables show Source and Emission Factor only when some row has one
    (config-driven-export.ts:101-117)."""
    if not is_protocol_form(code, config):
        return True, True
    if entries:
        source = any(
            _has_value(e.info.get("emissionSourceLabel") or e.info.get("emissionSource"))
            for e in entries
        )
        factor = any(_has_value(e.info.get("emissionFactor")) for e in entries)
        return source, factor
    hidden = code.startswith(_HIDDEN_WITHOUT_METHODOLOGY)
    return not hidden, not hidden


def columns(
    code: str,
    config: Config | None,
    methodology: Any = None,
    entries: Sequence[ReportEntry] | None = None,
) -> list[Column]:
    """`getConfigColumnMeta(config, true, methodology, entries)`."""
    out = [Column("Date", False), Column("Entry Period", False), Column("Site Name", False)]
    out += [
        Column(_header(f), f.get("type") == "number")
        for f in _shown_fields(code, config, methodology)
    ]
    source, factor = _source_and_factor_shown(code, config, entries)
    if source:
        out.append(Column("Source", False))
    if factor:
        out.append(Column("Emission Factor", True))
    out.append(Column(emissions_header(code, config), True))
    out.append(Column("Remarks", False))
    return out


def _options(
    config: Config, field: Mapping[str, Any], values: Mapping[str, Any], year: int
) -> list[dict[str, Any]]:
    options = field.get("options") or {}
    depends_on = options.get("dependsOn") or []
    resolver = options.get("resolver")
    if resolver == "getAvailableUnits":
        return validation.get_available_units(config, values, year=year, depends_on=depends_on)
    if resolver == "getAvailableSources":
        return validation.get_available_sources(config, values, year=year, depends_on=depends_on)
    return validation.get_field_options(config, field, values, year=year)


def _field_value(
    field: Mapping[str, Any], values: Mapping[str, Any], config: Config, year: int, raw: bool
) -> Any:
    """`formatFieldValue` (config-driven-export.ts:318-358)."""
    value = values.get(field.get("id", ""))
    if value is None or value == "":
        return DASH
    if field.get("type") == "select":
        if field.get("id") == "unit" and _truthy(values.get("unitLabel")):
            return values["unitLabel"]
        match = next(
            (o for o in _options(config, field, values, year) if o.get("value") == value), None
        )
        if match is None:
            return value
        if _truthy(match.get("group")):
            return f"{_js_text(match['group'])} - {_js_text(match.get('label'))}"
        return match.get("label")
    if field.get("type") == "number":
        return value if raw else format_report_number(value)
    return value


def _date(entry: ReportEntry) -> str:
    created = entry.created_at.astimezone(UTC)
    return f"{created.day} - {MONTHS[created.month - 1]} - {created.year}"


def row(
    entry: ReportEntry,
    config: Config | None,
    methodology: Any = None,
    entries: Sequence[ReportEntry] | None = None,
    *,
    raw: bool = False,
) -> list[Any]:
    """`mapConfigEntryToRow({entry, config, year: entry_year, includeSiteName: true, ...})`.

    Cells are what today pushes: text, the stored values themselves when `raw` (Excel), and
    formatted numbers otherwise."""
    code = entry.question_code
    values = payload(entry, config)
    method = methodology if _truthy(methodology) else values.get("methodology")
    period = f"{MONTHS[entry.month - 1]} - {entry.year}" if 1 <= entry.month <= 12 else DASH
    cells: list[Any] = [_date(entry), period, entry.site_name or DASH]
    if config is not None:
        cells += [
            _field_value(f, values, config, entry.year, raw)
            for f in _shown_fields(code, config, method)
        ]
    source, factor = _source_and_factor_shown(code, config, entries)
    if source:
        label, key = values.get("emissionSourceLabel"), values.get("emissionSource")
        cells.append(label if _truthy(label) else key if _truthy(key) else DASH)
    if factor:
        value = values.get("emissionFactor")
        cells.append(value if raw else format_report_number(value))
    emissions = values.get("emissions")
    if emissions is None:
        emissions = entry.emission
    cells.append(emissions if raw else format_report_number(emissions))
    remarks = " ".join(
        _js_text(values[key])
        for key in values
        if key.lower().endswith(("remarks", "remark")) and _truthy(values[key])
    )
    cells.append(remarks or DASH)
    return cells


def text(cell: Any) -> str:
    """`c == null ? "" : String(c)`, how the PDF and the page show a cell."""
    return _js_text(cell)
