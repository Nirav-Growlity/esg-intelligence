"""The forms API: today's form config with factors as exact decimal strings, and validation with
the factor pick (proposal `question-and-factor-data.md`, 5.3), on small made-up published sets
and the real form files."""

from collections.abc import Callable, Iterator
from typing import Any

import pytest
from django.test import Client

from audit.models import AuditLog
from config.api import api as ninja_api
from factors.models import ChoiceItem, ChoiceList, FactorYearSet, Method, ResolverData
from ghg.forms import load_form
from tenancy.scope import Scope, scoped
from tests.conftest import post_json
from tests.factories import fy, make_org, make_set, make_user

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
INDIA = {"country_india": {"kwh": ("kWh", {"defra": ("Defra", "0.5")})}}
DIESEL = {"diesel": {"litres": ("Litres", {"defra": ("Defra 2025", "2.51233")})}}


def form_url(method: str, code: str, query: str = "") -> str:
    return f"/api/v1/ghg/forms/{method}/{code}{query}"


def validate_url(method: str, code: str) -> str:
    return f"{form_url(method, code)}/validate"


def add_choices(year_set: FactorYearSet, name: str, values: list[str]) -> None:
    choice_list = ChoiceList.objects.create(year_set=year_set, name=name, position=0)
    for position, value in enumerate(values):
        ChoiceItem.objects.create(
            choice_list=choice_list,
            position=position,
            value=value,
            option={"value": value, "label": value.title()},
        )


def publish(
    question: str,
    year: int,
    factors: Any,
    *,
    method: str = Method.DEFRA,
) -> FactorYearSet:
    """A published set that holds every list and data entry the form file refers to, all empty,
    so the form joins. Tests that need options on a list use `make_set` and `add_choices`."""
    year_set = make_set(question, year, factors, method=method)
    structure = load_form(method, question, year)

    def refs(node: Any) -> Iterator[tuple[str, str]]:
        if isinstance(node, dict):
            for key in ("choiceList", "resolverData"):
                if key in node:
                    yield key, node[key]
            for child in node.values():
                yield from refs(child)
        elif isinstance(node, list):
            for child in node:
                yield from refs(child)

    for position, (kind, name) in enumerate(sorted(set(refs(structure)))):
        if kind == "resolverData":
            ResolverData.objects.create(year_set=year_set, name=name, position=position, data={})
        else:
            ChoiceList.objects.create(year_set=year_set, name=name, position=position)
    return year_set


def client_user() -> Any:
    return make_user(make_org())


def staff_user() -> Any:
    return make_user(None, role="", platform_role="super_admin")


def q1_set(year: int = 2025) -> FactorYearSet:
    year_set = make_set("Q1", year, DIESEL)
    add_choices(year_set, "field:type", ["diesel", "petrol"])
    return year_set


# Who may read


def test_a_signed_out_read_is_401(api: Client) -> None:
    assert api.get(form_url("defra", "Q1", "?year=2025")).status_code == 401


def test_a_signed_out_validate_is_refused_before_anything_else(api: Client) -> None:
    body = {"year": 2025, "values": {}}

    no_token = api.post(validate_url("defra", "Q1"), body, content_type="application/json")
    api.get("/api/v1/csrf")
    signed_out = post_json(api, validate_url("defra", "Q1"), body)

    assert no_token.status_code == 403
    assert signed_out.status_code == 401


def test_validate_checks_csrf_for_a_signed_in_user(signed_in: SignIn) -> None:
    client = signed_in(client_user())

    response = client.post(
        validate_url("defra", "Q1"), {"year": 2025, "values": {}}, content_type="application/json"
    )

    assert response.status_code == 403


@pytest.mark.parametrize("who", [client_user, staff_user])
def test_client_roles_and_staff_both_read(signed_in: SignIn, who: Callable[[], Any]) -> None:
    q1_set()
    client = signed_in(who())

    assert client.get(form_url("defra", "Q1", "?year=2025")).status_code == 200
    assert (
        post_json(client, validate_url("defra", "Q1"), {"year": 2025, "values": {}}).status_code
        == 200
    )


# 404s, as problem+json


@pytest.mark.parametrize(
    ("method", "code", "year"),
    [
        ("nope", "Q1", 2025),
        ("defra", "Q99", 2025),
        ("ghgp", "Q1", 2025),
        ("defra", "Q1", 2014),  # before the first form version
        ("defra", "Q2", 2025),  # a form, but no published set
    ],
)
def test_a_missing_form_or_set_is_404(signed_in: SignIn, method: str, code: str, year: int) -> None:
    q1_set()
    client = signed_in(client_user())

    response = client.get(form_url(method, code, f"?year={year}"))
    posted = post_json(client, validate_url(method, code), {"year": year, "values": {}})

    for answer in (response, posted):
        assert answer.status_code == 404
        assert answer["Content-Type"] == "application/problem+json"
        assert answer.json()["status"] == 404


def test_a_draft_set_is_not_served(signed_in: SignIn) -> None:
    make_set("Q1", 2025, DIESEL, status="draft")

    response = signed_in(client_user()).get(form_url("defra", "Q1", "?year=2025"))

    assert response.status_code == 404


def test_ghg_protocol_has_no_fallback_year(signed_in: SignIn) -> None:
    publish("C1", 2026, {"t.l": {"kg": ("kg", {"epa": ("EPA", "0.5")})}}, method=Method.GHGP)
    client = signed_in(client_user())

    assert client.get(form_url("ghgp", "C1", "?year=2026")).status_code == 200
    assert client.get(form_url("ghgp", "C1", "?year=2027")).status_code == 404


@pytest.mark.parametrize("query", ["", "?year=1800", "?year=abc", "?year=2025&month=13"])
def test_bad_query_values_are_422(signed_in: SignIn, query: str) -> None:
    q1_set()

    response = signed_in(client_user()).get(form_url("defra", "Q1", query))

    assert response.status_code == 422
    assert response["Content-Type"] == "application/problem+json"


# The form config


def test_the_form_comes_back_joined_with_its_options(signed_in: SignIn) -> None:
    q1_set()

    body = signed_in(client_user()).get(form_url("defra", "Q1", "?year=2025")).json()

    assert (body["method"], body["code"], body["year"]) == ("defra", "Q1", 2025)
    fields = {f["id"]: f for f in body["form"]["fields"]}
    assert fields["type"]["options"]["static"] == [
        {"value": "diesel", "label": "Diesel"},
        {"value": "petrol", "label": "Petrol"},
    ]
    assert body["form"]["title"] == "Stationary Combustion"
    assert "emissionFactors" not in body["form"]


def test_factors_are_keyed_under_the_requested_year(signed_in: SignIn) -> None:
    q1_set()

    body = signed_in(client_user()).get(form_url("defra", "Q1", "?year=2025")).json()

    assert body["factorYear"] == 2025
    assert body["emissionFactors"] == {
        "diesel": {
            "2025": {
                "litres": {
                    "label": "Litres",
                    "source": {"defra": {"name": "Defra 2025", "factor": "2.51233"}},
                }
            }
        }
    }


def test_a_defra_year_without_a_set_reports_the_set_it_used(signed_in: SignIn) -> None:
    q1_set(2025)

    body = signed_in(client_user()).get(form_url("defra", "Q1", "?year=2027")).json()

    assert body["year"] == 2027
    assert body["factorYear"] == 2025
    assert list(body["emissionFactors"]["diesel"]) == ["2027"]
    assert body["emissionFactors"]["diesel"]["2027"]["litres"]["source"]["defra"]["factor"] == (
        "2.51233"
    )


def test_factors_keep_their_exact_digits_and_nulls(signed_in: SignIn) -> None:
    publish(
        "Q1",
        2025,
        {
            "fuel": {
                "litres": (
                    "Litres",
                    {
                        # str(Decimal("1E-7")) would print scientific notation; a float would
                        # lose the last digits of the long one.
                        "tiny": ("Tiny", "0.0000001"),
                        "long": ("Long", "123456789.123456789012"),
                        "zero": ("Zero", "0"),
                        "none": ("None", None),
                    },
                )
            }
        },
    )

    sources = (
        signed_in(client_user())
        .get(form_url("defra", "Q1", "?year=2025"))
        .json()["emissionFactors"]["fuel"]["2025"]["litres"]["source"]
    )

    assert {key: src["factor"] for key, src in sources.items()} == {
        "tiny": "0.0000001",
        "long": "123456789.123456789012",
        "zero": "0",
        "none": None,
    }
    assert list(sources) == ["tiny", "long", "zero", "none"]


def test_the_month_picks_the_cea_financial_year(signed_in: SignIn) -> None:
    publish("Q4", 2030, INDIA)
    fy(2029, "0.5")
    fy(2030, "0.6")
    client = signed_in(client_user())

    def cea_of(query: str) -> dict[str, Any]:
        body = client.get(form_url("defra", "Q4", f"?year=2030{query}")).json()
        cea: dict[str, Any] = body["emissionFactors"]["country_india"]["2030"]["kwh"]["source"][
            "cea"
        ]
        return cea

    assert cea_of("&month=2") == {"name": "CEA FY2029-30", "factor": "0.5"}
    assert cea_of("&month=5") == {"name": "CEA FY2030-31", "factor": "0.6"}
    assert cea_of("") == {"name": "CEA FY2030-31", "factor": "0.6"}  # April by default


def test_bulk_adds_the_applicable_months_to_the_cea_sources(signed_in: SignIn) -> None:
    publish("Q4", 2030, INDIA)
    fy(2029, "0.5")
    fy(2030, "0.6")

    sources = (
        signed_in(client_user())
        .get(form_url("defra", "Q4", "?year=2030&month=5&bulk=true"))
        .json()["emissionFactors"]["country_india"]["2030"]["kwh"]["source"]
    )

    assert sources["cea"]["applicableMonths"][0] == "Apr"
    assert sources["cea_0"] == {
        "name": "CEA FY2029-30",
        "factor": "0.5",
        "applicableMonths": ["Jan", "Feb", "Mar"],
    }


# Validation and the factor pick


def test_validate_returns_todays_messages_and_no_factor(signed_in: SignIn) -> None:
    q1_set()
    client = signed_in(client_user())

    empty = post_json(client, validate_url("defra", "Q1"), {"year": 2025, "values": {}}).json()
    wrong = post_json(
        client,
        validate_url("defra", "Q1"),
        {"year": 2025, "values": {"type": "coal", "unit": "litres", "consumption": 5}},
    ).json()

    assert empty == {
        "errors": {
            "type": "Please select a Type",
            "unit": "Please select a unit",
            "consumption": "Consumption is required",
        },
        "factor": None,
        "factorError": None,
    }
    assert wrong["errors"] == {"type": 'Type is invalid: "coal"'}
    assert wrong["factor"] is None


def test_validate_picks_the_factor_as_a_decimal_string(signed_in: SignIn) -> None:
    q1_set()
    values = {"type": "diesel", "unit": "litres", "consumption": "10"}

    body = post_json(
        signed_in(client_user()), validate_url("defra", "Q1"), {"year": 2025, "values": values}
    ).json()

    assert body == {
        "errors": {},
        "factor": {
            "factor": "2.51233",
            "sourceKey": "defra",
            "sourceLabel": "Defra 2025",
            "unitLabel": "Litres",
        },
        "factorError": None,
    }


def test_validate_follows_the_chosen_source(signed_in: SignIn) -> None:
    year_set = make_set(
        "Q1",
        2025,
        {"diesel": {"litres": ("Litres", {"a": ("Source A", "1.5"), "b": ("Source B", "2.5")})}},
    )
    add_choices(year_set, "field:type", ["diesel"])
    values = {"type": "diesel", "unit": "litres", "consumption": 1, "emissionSource": "b"}

    factor = post_json(
        signed_in(client_user()), validate_url("defra", "Q1"), {"year": 2025, "values": values}
    ).json()["factor"]

    assert (factor["factor"], factor["sourceKey"]) == ("2.5", "b")


def test_a_defra_year_without_a_set_validates_against_the_earlier_one(signed_in: SignIn) -> None:
    q1_set(2025)
    values = {"type": "diesel", "unit": "litres", "consumption": 3}

    body = post_json(
        signed_in(client_user()), validate_url("defra", "Q1"), {"year": 2027, "values": values}
    ).json()

    assert body["factor"]["factor"] == "2.51233"


def test_validate_reports_why_no_factor_can_be_picked(signed_in: SignIn) -> None:
    # Petrol is a valid type but has no factors, so the unit list is empty and the unit passes.
    q1_set()
    values = {"type": "petrol", "unit": "litres", "consumption": 3}

    body = post_json(
        signed_in(client_user()), validate_url("defra", "Q1"), {"year": 2025, "values": values}
    ).json()

    assert body == {
        "errors": {},
        "factor": None,
        "factorError": "Emission factor not found for provided inputs",
    }


def test_validate_uses_the_month_for_the_cea_factor(signed_in: SignIn) -> None:
    make_set("Q4", 2030, INDIA)
    fy(2029, "0.5")
    fy(2030, "0.6")
    year_set = FactorYearSet.objects.get(question_code="Q4")
    add_choices(year_set, "field:type", ["country_india"])
    values = {"type": "country_india", "unit": "kwh", "source": "cea", "consumption": 100}
    client = signed_in(client_user())

    def picked(month: int) -> Any:
        body = {"year": 2030, "month": month, "values": values}
        return post_json(client, validate_url("defra", "Q4"), body).json()["factor"]

    assert (picked(2)["factor"], picked(2)["sourceLabel"]) == ("0.5", "CEA FY2029-30")
    assert picked(6)["factor"] == "0.6"


def q15_set() -> None:
    year_set = make_set("Q15", 2025, {"meat": {"kg": ("Kilograms", {"defra": ("Defra", "3.5")})}})
    add_choices(year_set, "field:type", ["meat"])


def test_a_question_with_its_own_handler_gets_the_calculations_pick(signed_in: SignIn) -> None:
    # Q12 to Q18 pick their factor with their own keys, source fields and messages in today's
    # calculateEmission; validate uses that same pick (ghg.calc.pick), so preview and save agree.
    q15_set()
    values = {"type": "meat", "unit": "kg", "consumption": 2}

    body = post_json(
        signed_in(client_user()), validate_url("defra", "Q15"), {"year": 2025, "values": values}
    ).json()

    assert body == {
        "errors": {},
        "factor": {
            "factor": "3.5",
            "sourceKey": "defra",
            "sourceLabel": "Defra",
            "unitLabel": "Kilograms",
        },
        "factorError": None,
    }


def test_an_own_handler_reports_its_own_message(signed_in: SignIn) -> None:
    year_set = make_set("Q12", 2025, {"car": {"km": ("Km", {"defra": ("Defra", "0.17")})}})
    add_choices(year_set, "field:type", ["car", "taxi"])
    values = {"type": "taxi", "unit": "km", "consumption": 5}

    body = post_json(
        signed_in(client_user()), validate_url("defra", "Q12"), {"year": 2025, "values": values}
    ).json()

    assert body == {
        "errors": {},
        "factor": None,
        "factorError": "Emission factor not found for fuel type: taxi",
    }


def test_q14_picks_under_hotel_stay(signed_in: SignIn) -> None:
    year_set = make_set(
        "Q14", 2025, {"hotel_stay_uk": {"hotel_stay": ("Hotel stay", {"defra": ("Defra", "10.4")})}}
    )
    add_choices(year_set, "field:type", ["hotel_stay_uk"])
    values = {"type": "hotel_stay_uk", "no_of_rooms": 3, "no_of_nights": 2}

    body = post_json(
        signed_in(client_user()), validate_url("defra", "Q14"), {"year": 2025, "values": values}
    ).json()

    assert body["errors"] == {}
    assert (body["factor"]["factor"], body["factor"]["unitLabel"]) == ("10.4", "Hotel stay")


def test_a_question_with_its_own_handler_still_reports_field_errors(signed_in: SignIn) -> None:
    q15_set()

    body = post_json(
        signed_in(client_user()), validate_url("defra", "Q15"), {"year": 2025, "values": {}}
    ).json()

    assert body["errors"]["type"] == "Please select a food type"
    assert (body["factor"], body["factorError"]) == (None, None)


def test_q11_still_uses_the_generic_pick(signed_in: SignIn) -> None:
    # Today's Q10 and Q11 call the same resolveEmissionFactor as Q1 to Q9.
    year_set = make_set("Q11", 2025, {"taxi": {"km": ("Km", {"defra": ("Defra", "0.25")})}})
    add_choices(year_set, "field:type", ["taxi"])
    values = {"type": "taxi", "unit": "km", "no_of_passenger": 1, "travel": 4}

    body = post_json(
        signed_in(client_user()), validate_url("defra", "Q11"), {"year": 2025, "values": values}
    ).json()

    assert body["errors"] == {}
    assert body["factor"]["factor"] == "0.25"


def cea_sets() -> None:
    year_set = make_set("Q4", 2030, INDIA)
    fy(2029, "0.5")
    fy(2030, "0.6")
    add_choices(year_set, "field:type", ["country_india"])


def cea_pick(client: Client, body: dict[str, Any], **values: Any) -> Any:
    base = {"type": "country_india", "unit": "kwh", "source": "cea", "consumption": 100}
    return post_json(
        client, validate_url("defra", "Q4"), {"year": 2030, "values": {**base, **values}, **body}
    )


@pytest.mark.parametrize(
    ("month_value", "factor"),
    [
        ("February", "0.5"),
        ("feb", "0.5"),
        ("02", "0.5"),
        (2, "0.5"),
        ("May", "0.6"),
        ("sept", "0.6"),
    ],
)
def test_validate_takes_the_cea_month_from_the_values_when_none_is_given(
    signed_in: SignIn, month_value: Any, factor: str
) -> None:
    cea_sets()

    answer = cea_pick(signed_in(client_user()), {}, month=month_value)

    assert answer.json()["factor"]["factor"] == factor


def test_validate_with_an_unrecognised_month_value_falls_back_to_april(signed_in: SignIn) -> None:
    cea_sets()

    answer = cea_pick(signed_in(client_user()), {}, month="smarch")

    assert answer.json()["factor"]["factor"] == "0.6"


def test_the_month_and_the_values_month_may_name_the_same_month(signed_in: SignIn) -> None:
    cea_sets()

    answer = cea_pick(signed_in(client_user()), {"month": 2}, month="Feb")

    assert answer.json()["factor"]["factor"] == "0.5"


def test_a_month_that_disagrees_with_the_values_month_is_422(signed_in: SignIn) -> None:
    cea_sets()

    answer = cea_pick(signed_in(client_user()), {"month": 5}, month="February")

    assert answer.status_code == 422
    assert answer["Content-Type"] == "application/problem+json"


def test_a_form_missing_its_published_choice_list_is_409(signed_in: SignIn) -> None:
    make_set("Q1", 2025, DIESEL)  # no field:type list
    client = signed_in(client_user())

    got = client.get(form_url("defra", "Q1", "?year=2025"))
    posted = post_json(client, validate_url("defra", "Q1"), {"year": 2025, "values": {}})

    for answer in (got, posted):
        assert answer.status_code == 409
        assert answer["Content-Type"] == "application/problem+json"
        assert "field:type" in answer.json()["detail"]


def test_validate_ghg_protocol_checks_fields_for_the_exact_year_only(signed_in: SignIn) -> None:
    publish("C1", 2026, {"t.l": {"kg": ("kg", {"epa": ("EPA", "0.5")})}}, method=Method.GHGP)
    values = {
        "methodology": "average_data_method",
        "type": "t",
        "loop": "l",
        "unit": "kg",
        "consumption": 5,
    }
    client = signed_in(client_user())

    found = post_json(client, validate_url("ghgp", "C1"), {"year": 2026, "values": values})
    other_year = post_json(client, validate_url("ghgp", "C1"), {"year": 2027, "values": values})

    assert found.json() == {
        "errors": {},
        "factor": {"factor": "0.5", "sourceKey": "epa", "sourceLabel": "EPA", "unitLabel": "kg"},
        "factorError": None,
    }
    assert other_year.status_code == 404


@pytest.mark.parametrize(
    "body",
    [
        {"year": 2025},
        {"year": 2025, "values": []},
        {"year": 2025, "values": {"type": ["diesel"]}},
        {"year": 2025, "month": 0, "values": {}},
        {"year": 3000, "values": {}},
    ],
)
def test_a_malformed_validate_body_is_422(signed_in: SignIn, body: dict[str, Any]) -> None:
    q1_set()

    response = post_json(signed_in(client_user()), validate_url("defra", "Q1"), body)

    assert response.status_code == 422


def test_validate_saves_and_audits_nothing(signed_in: SignIn) -> None:
    q1_set()
    client = signed_in(client_user())

    def audit_rows() -> int:
        with scoped(Scope(kind="platform")):
            return AuditLog.objects.count()

    before = audit_rows()
    values = {"type": "diesel", "unit": "litres", "consumption": 1}
    post_json(client, validate_url("defra", "Q1"), {"year": 2025, "values": values})

    assert audit_rows() == before


def test_the_openapi_schema_lists_both_routes() -> None:
    paths = ninja_api.get_openapi_schema()["paths"]

    assert "/api/v1/ghg/forms/{method}/{code}" in paths
    assert "/api/v1/ghg/forms/{method}/{code}/validate" in paths


# Labels in the request's locale (today's translateFormSchema; ADR 0024)


def test_the_form_comes_back_in_the_cookie_locale(signed_in: SignIn) -> None:
    q1_set()
    client = signed_in(client_user())
    client.cookies["app_locale"] = "de"

    body = client.get(form_url("defra", "Q1", "?year=2025")).json()

    fields = {f["id"]: f for f in body["form"]["fields"]}
    assert body["form"]["title"] == "Stationäre Verbrennung"
    assert fields["type"]["label"] == "Typ"
    assert fields["type"]["options"]["static"] == [
        {"value": "diesel", "label": "Diesel"},
        {"value": "petrol", "label": "Benzin"},
    ]
    assert body["emissionFactors"]["diesel"]["2025"]["litres"]["label"] == "Litres"


def test_next_locale_wins_and_an_unknown_one_is_skipped(signed_in: SignIn) -> None:
    q1_set()
    client = signed_in(client_user())
    client.cookies["NEXT_LOCALE"] = "fr"
    client.cookies["app_locale"] = "de"
    french = client.get(form_url("defra", "Q1", "?year=2025")).json()["form"]["title"]
    client.cookies["NEXT_LOCALE"] = "xx"
    german = client.get(form_url("defra", "Q1", "?year=2025")).json()["form"]["title"]
    client.cookies["app_locale"] = " DE "
    trimmed = client.get(form_url("defra", "Q1", "?year=2025")).json()["form"]["title"]

    assert french not in ("Stationary Combustion", "Stationäre Verbrennung")
    assert german == trimmed == "Stationäre Verbrennung"


def test_without_a_locale_the_form_stays_english(signed_in: SignIn) -> None:
    q1_set()

    body = signed_in(client_user()).get(form_url("defra", "Q1", "?year=2025")).json()

    assert body["form"]["title"] == "Stationary Combustion"


def test_validation_messages_use_the_translated_label(signed_in: SignIn) -> None:
    q1_set()
    client = signed_in(client_user())
    client.cookies["app_locale"] = "de"

    values = {"type": "coal"}
    body = post_json(client, validate_url("defra", "Q1"), {"year": 2025, "values": values}).json()

    # `requiredMessage` sits under `validation`, which today's translator skips.
    assert body["errors"]["type"] == 'Typ is invalid: "coal"'
    assert body["errors"]["unit"] == "Please select a unit"
