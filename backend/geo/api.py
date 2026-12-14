"""The dropdown lists for country and state (ADR 0012). Signed-in users only."""

from django.http import HttpRequest
from ninja import Router

from accounts.http_auth import SessionAuth
from core.schema import Schema
from geo import catalog

router = Router(tags=["geo"], by_alias=True, auth=SessionAuth())


class Option(Schema):
    code: str
    name: str


@router.get("/countries", response=list[Option], operation_id="geo_countries")
def countries(request: HttpRequest, lang: str = "en") -> list[Option]:
    """Sorted by the name shown, in `lang` when the list has it, else English."""
    options = [Option(code=c.code, name=c.name_in(lang)) for c in catalog.countries()]
    return sorted(options, key=lambda o: o.name.casefold())


@router.get("/states", response=list[Option], operation_id="geo_states")
def states(request: HttpRequest, country: str) -> list[Option]:
    """Empty for a country with no states, or an unknown code."""
    options = [Option(code=s.code, name=s.name) for s in catalog.states_of(country)]
    return sorted(options, key=lambda o: o.name.casefold())
