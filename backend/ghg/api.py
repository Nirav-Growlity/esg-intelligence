"""The entry forms for the GHG questions (proposal `question-and-factor-data.md`, 5.3): today's
getFormConfig and getGhgFormConfig result, and the validation and factor pick an entry runs
through. Reads only: nothing is saved and no audit row is written, so these are not operations.
Any signed-in user, client roles and staff alike."""

from typing import Annotated, Any, Final

import structlog
from django.http import HttpRequest
from ninja import Query, Router
from ninja.errors import HttpError
from pydantic import Field

from accounts.http_auth import SessionAuth
from agents.auth import agent_or_session
from core.locale import request_locale
from core.problems import Problem
from core.schema import Schema
from factors.lookup import Factors, Resolved, resolve
from factors.models import Method
from ghg import calc
from ghg.brief import brief
from ghg.entries_api import router as entries_router
from ghg.forms import load_form
from ghg.labels import translate_form_schema
from ghg.legacy_config import MissingFormData, join
from ghg.questions import CATEGORIES
from ghg.validation import (
    MONTH_MAP_TO_NUM,
    FactorLookupError,
    PickedFactor,
    pick_factor,
    validate,
)

log = structlog.get_logger(__name__)

# POST is a read here, but SessionAuth still checks CSRF on it like any unsafe method. Agents
# may read the forms with a token (agents.auth); the write block keys on operations, not on
# the HTTP method, so this POST is open to them.
router = Router(tags=["ghg"], by_alias=True, auth=SessionAuth())
router.add_router("", entries_router)

ERRORS: dict[int, Any] = {401: Problem, 403: Problem, 404: Problem, 409: Problem, 422: Problem}

# DEFRA questions that today's calculateEmission sends to their own handler instead of the generic
# resolveEmissionFactor (Q1 to Q11 and Q19 use that one; Q13 runs Q18's handler). Their pick is
# the calculation's own (`ghg.calc.pick`): own keys, source fields and messages.
OWN_HANDLER = frozenset({"Q12", "Q13", "Q14", "Q15", "Q16", "Q17", "Q18"})

Year = Annotated[int, Field(ge=1900, le=2200)]
Month = Annotated[int, Field(ge=1, le=12)]
# Flat scalars, as today's forms hold them; a list or object would crash the resolvers.
Scalar = str | int | float | bool | None


# A factor goes on the wire as a string with the stored digits: a JSON number would round it.
def _digits(value: Any) -> str:
    return format(value, "f")


class FormFactorUnit(Schema):
    label: str
    # {source key: {"name": str, "factor": str | null}}, plus `applicableMonths` on the CEA
    # sources of a bulk read. Plain dicts because Ninja drops attributes a schema doesn't name,
    # and `applicableMonths` must be absent, not null, where today's config has none.
    source: dict[str, dict[str, Any]]


class FormConfigOut(Schema):
    method: str
    code: str
    year: int
    # The year of the published set the factors came from; earlier than `year` for a DEFRA
    # year with no set of its own.
    factor_year: int
    # Today's config without factors: fields, options and resolver trees.
    form: dict[str, Any]
    # {context: {"<year>": {unit: ...}}}, keyed by the requested year as today's config is.
    emission_factors: dict[str, dict[str, dict[str, FormFactorUnit]]]


class FormValidateIn(Schema):
    year: Year
    month: Month | None = None
    bulk: bool = False
    values: dict[str, Scalar]


class FormBriefIn(Schema):
    year: Year
    month: Month | None = None
    values: dict[str, Scalar] = Field(default_factory=dict)
    # {field id: words}, for a list longer than one page of options.
    search: dict[str, str] = Field(default_factory=dict)


class PickedFactorOut(Schema):
    factor: str
    source_key: str | None
    source_label: str | None
    unit_label: str | None


class FormValidateOut(Schema):
    # Field id to message, in field order; empty when the values pass.
    errors: dict[str, str]
    # Only when `errors` is empty: the factor the entry would use, or why none can be picked.
    factor: PickedFactorOut | None
    factor_error: str | None


def _load(
    method: str, code: str, year: int, month: int | None, bulk: bool
) -> tuple[dict[str, Any], Resolved]:
    if method not in Method.values:
        raise HttpError(404, "Unknown method.")
    structure = load_form(method, code, year)
    if structure is None:
        raise HttpError(404, f"No {code} form for {year}.")
    resolved = resolve(method, code, year, month, bulk)
    if resolved is None:
        raise HttpError(404, f"No emission factors published for {code} in {year}.")
    try:
        form = join(structure, resolved.choice_lists, resolved.resolver_data)
    except MissingFormData as err:
        # The published set doesn't match the form file; no number is affected, but the form
        # can't be shown whole.
        raise HttpError(409, f"Incomplete form data: {err.reference}") from err
    return form, resolved


def _config(form: dict[str, Any], factors: Factors, year: int) -> dict[str, Any]:
    """The shape ghg.validation reads: factors under the requested year, exact Decimals."""
    return {
        **form,
        "emissionFactors": {ctx: {str(year): units} for ctx, units in factors.items()},
    }


def _emission_factors(
    factors: Factors, year: int
) -> dict[str, dict[str, dict[str, FormFactorUnit]]]:
    return {
        ctx: {
            str(year): {
                unit_key: FormFactorUnit(
                    label=unit["label"],
                    source={
                        key: {
                            **src,
                            "factor": None if src["factor"] is None else _digits(src["factor"]),
                        }
                        for key, src in unit["source"].items()
                    },
                )
                for unit_key, unit in units.items()
            }
        }
        for ctx, units in factors.items()
    }


@router.get(
    "/forms/{method}/{code}",
    response={200: FormConfigOut, **ERRORS},
    operation_id="ghg_form_config",
    auth=agent_or_session(),
)
def form_config(
    request: HttpRequest,
    method: str,
    code: str,
    year: Annotated[int, Query(ge=1900, le=2200)],
    month: Annotated[int | None, Query(ge=1, le=12)] = None,
    bulk: bool = False,
) -> FormConfigOut:
    """`month` and `bulk` only change the India CEA factor of Q4 and Q19. Labels come in the
    request's locale (today's translateFormSchema); factors and values never change."""
    form, resolved = _load(method, code, year, month, bulk)
    form = translate_form_schema(form, request_locale(request))
    return FormConfigOut(
        method=method,
        code=code,
        year=year,
        factor_year=resolved.year,
        form=form,
        emission_factors=_emission_factors(resolved.factors, year),
    )


@router.post(
    "/forms/{method}/{code}/validate",
    response={200: FormValidateOut, **ERRORS},
    operation_id="ghg_form_validate",
    auth=agent_or_session(),
)
def form_validate(
    request: HttpRequest, method: str, code: str, payload: FormValidateIn
) -> FormValidateOut:
    month = _entry_month(payload)
    form, resolved = _load(method, code, payload.year, month, payload.bulk)
    # Today's engine validated the translated config, so its messages name translated labels.
    form = translate_form_schema(form, request_locale(request))
    config = _config(form, resolved.factors, payload.year)
    errors = validate(config, payload.values, year=payload.year, bulk=payload.bulk)
    if errors:
        return FormValidateOut(errors=errors, factor=None, factor_error=None)
    try:
        if method == Method.GHGP:
            # The calculation's own pick: the unit field and dependencies per methodology and
            # travel category (calculate-ghg-emission.ts). A branch that uses typed values
            # has no factor to show.
            protocol = calc.pick_protocol(code, payload.year, payload.values, config)
            if protocol is None:
                return FormValidateOut(errors={}, factor=None, factor_error=None)
            picked = PickedFactor(
                protocol.factor, protocol.source_key, protocol.source_label, protocol.unit_label
            )
        elif code in OWN_HANDLER:
            own = calc.pick(code, payload.year, payload.values, config)
            picked = PickedFactor(own.factor, own.source_key, own.source_label, own.unit_label)
        else:
            picked = pick_factor(config, payload.values, year=payload.year)
    except (FactorLookupError, calc.CalculationError) as err:
        return FormValidateOut(errors={}, factor=None, factor_error=str(err))
    return FormValidateOut(errors={}, factor=_picked(picked), factor_error=None)


def form_brief(
    request: HttpRequest, method: str, code: str, payload: FormBriefIn
) -> dict[str, Any]:
    """The form for an agent, one step at a time (`ghg.brief`). Not a route: only the MCP tool
    reads it."""
    form, resolved = _load(method, code, payload.year, payload.month, bulk=False)
    form = translate_form_schema(form, request_locale(request))
    return brief(
        _config(form, resolved.factors, payload.year),
        payload.values,
        year=payload.year,
        search=payload.search,
    )


def _entry_month(payload: FormValidateIn) -> int | None:
    """The month the CEA factor follows: `month`, else the entry's own `month` value, which the
    form holds as a number, a short or a full name (bulk files send names)."""
    typed = payload.values.get("month")
    number = MONTH_MAP_TO_NUM.get(str(typed).strip().lower()) if typed is not None else None
    derived = int(number) if number else None
    if payload.month is not None and derived is not None and payload.month != derived:
        raise HttpError(422, "Month does not match the month in values.")
    return payload.month if payload.month is not None else derived


def _picked(picked: PickedFactor) -> PickedFactorOut:
    return PickedFactorOut(
        factor=_digits(picked.factor),
        source_key=picked.source_key,
        source_label=picked.source_label,
        unit_label=picked.unit_label,
    )


# GHG Protocol categories (E12, api/ghg-protocol/metadata)

# Today's route answers 2026 when no year is asked for.
DEFAULT_PROTOCOL_YEAR: Final = "2026"
NO_CATEGORIES: Final = "No categories found for this year"


class ProtocolCategory(Schema):
    id: str
    title: Any
    # The options of the form's `methodology` field for the year, as the menu lists them.
    methodologies: list[Any]


class ProtocolMetadataOut(Schema):
    # By category number.
    categories: list[ProtocolCategory]
    # Set only when the year has no categories.
    message: str | None


@router.get(
    "/protocol/metadata",
    response={200: ProtocolMetadataOut, 401: Problem},
    operation_id="ghg_protocol_metadata",
)
def protocol_metadata(
    request: HttpRequest, year: str = DEFAULT_PROTOCOL_YEAR
) -> ProtocolMetadataOut:
    """The categories with a form and a published set for the year. Today reads the year's
    folder of form files; options now come with the published set, which is exact-year for the
    GHG Protocol, so a year without sets has no categories, as a year without a folder had."""
    number = int(year) if year.isdigit() else None
    categories = []
    for category in sorted(CATEGORIES.values(), key=lambda c: c.number):
        form = _protocol_form(category.code, number) if number is not None else None
        if form is None:
            continue
        field = next(
            (
                f
                for f in form.get("fields") or []
                if isinstance(f, dict) and f.get("id") == "methodology"
            ),
            None,
        )
        options = (field or {}).get("options")
        static = options.get("static") if isinstance(options, dict) else None
        categories.append(
            ProtocolCategory(
                id=category.code,
                title=form.get("title"),
                methodologies=static if isinstance(static, list) else [],
            )
        )
    return ProtocolMetadataOut(categories=categories, message=None if categories else NO_CATEGORIES)


def _protocol_form(code: str, year: int) -> dict[str, Any] | None:
    structure = load_form(Method.GHGP, code, year)
    resolved = resolve(Method.GHGP, code, year) if structure is not None else None
    if structure is None or resolved is None:
        return None
    try:
        return join(structure, resolved.choice_lists, resolved.resolver_data)
    except MissingFormData as err:
        log.warning("ghg_protocol_form_incomplete", code=code, year=year, reference=err.reference)
        return None
