import json
from functools import cache
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

FORMS_DIR = Path(__file__).with_name("forms")


class FormModel(BaseModel):
    model_config = ConfigDict(extra="forbid", alias_generator=to_camel, strict=True)


class ChoiceListRef(FormModel):
    choice_list: str


class ResolverDataRef(FormModel):
    resolver_data: str


class Condition(FormModel):
    field: str
    cases: dict[str, list[str]]


class ConditionalDependencies(FormModel):
    conditional: Condition


class StaticOptions(FormModel):
    static: ChoiceListRef
    depends_on: list[str] | ConditionalDependencies | None = None


class DynamicOptions(FormModel):
    resolver: str
    depends_on: list[str] | ConditionalDependencies


class FileOptions(FormModel):
    accept: str
    max_size: int
    max_size_message: str


class Widget(FormModel):
    type: str


class Calculation(FormModel):
    operator: str
    fields: list[str]
    formula: str | None = None


class FormField(FormModel):
    id: str
    type: Literal[
        "airport_autocomplete",
        "file",
        "hidden",
        "number",
        "select",
        "text",
        "textarea",
        "url",
        "widget",
    ]
    label: str | None = None
    options: StaticOptions | DynamicOptions | None = None
    validation: dict[str, Any] | None = None
    reset_on_change: list[str] | None = None
    help_text: str | None = None
    visibility: dict[str, Any] | None = None
    file: FileOptions | None = None
    hide_in_excel: bool | None = None
    widget: Widget | None = None
    placeholder: str | None = None
    render_key: str | None = Field(default=None, alias="_renderKey")
    class_name: str | None = None
    default_value: str | int | None = None
    disabled: bool | None = None
    calculate: Calculation | None = None


class Form(FormModel):
    fields: list[FormField]
    icon: str | None = None
    scope: int | None = None
    title: str | None = None
    category: str | None = None
    resolver: dict[str, ChoiceListRef | ResolverDataRef] | None = None
    description: str | None = None
    emission_factor_source: str | None = None


def form_schema() -> dict[str, Any]:
    return Form.model_json_schema()


@cache
def _versions() -> dict[tuple[str, str], dict[int, Path]]:
    versions: dict[tuple[str, str], dict[int, Path]] = {}
    for path in FORMS_DIR.glob("*/*/????.json"):
        key = (path.parent.parent.name, path.parent.name)
        versions.setdefault(key, {})[int(path.stem)] = path
    return versions


@cache
def _read_form(path: Path) -> dict[str, Any]:
    form: dict[str, Any] = json.loads(path.read_bytes())
    return form


def load_form(method: str, code: str, year: int) -> dict[str, Any] | None:
    """Return the shared, read-only structure in effect for this year."""
    versions = _versions().get((method, code), {})
    start = max((v for v in versions if v <= year), default=None)
    return _read_form(versions[start]) if start is not None else None
