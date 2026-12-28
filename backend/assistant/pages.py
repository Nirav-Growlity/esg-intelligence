"""The pages an answer may link to, by key. The panel knows each one's address and name, so the
model never writes an address."""

from dataclasses import dataclass
from typing import Final

from accounts.models import ClientRole, User
from agents.auth import agents_enabled
from agents.builtin import DOCUMENTS_CLIENT
from assistant.parts import EmissionsResult, EntriesResult, GapsResult, LinkPart, Result
from orgs.features import effective_state, org_states
from orgs.models import Organization


@dataclass(frozen=True)
class Page:
    # What the page is for, in the model's instructions.
    about: str
    features: tuple[str, ...] = ()
    # Empty: every person of the organization.
    roles: tuple[str, ...] = ()
    maker_checker: bool = False
    # Needs the organization's switch for sending documents to Claude.
    documents: bool = False


# Not an address: the panel opens the window (frontend/src/lib/assistant/add-data.ts).
ADD_DATA: Final = "add-data"
_ADMIN: Final = (ClientRole.ORG_ADMIN,)
# The screens' own rules (frontend routes under _org, lib/access, lib/settings).
PAGES: Final[dict[str, Page]] = {
    "dashboard": Page(
        "totals and charts by period, scope and site", features=("ghg", "dashboards.ghg")
    ),
    ADD_DATA: Page(
        "a window that opens over the page and takes a bill, an invoice or a spreadsheet; the "
        "person checks the entries read from it before they are saved",
        documents=True,
    ),
    "sites": Page(
        "every site; from there a person opens a site's questions and adds or changes entries",
        features=("ghg",),
    ),
    "intensity": Page(
        "emissions per revenue, employee, area and other figures",
        features=("ghg.intensity",),
        roles=_ADMIN,
    ),
    "report": Page(
        "preview and download the GHG report", features=("reports.ghg", "reports.ghg.preview")
    ),
    "approvals": Page("entries waiting for approval", roles=_ADMIN, maker_checker=True),
    "notifications": Page("the person's notifications"),
    "settings-profile": Page("the person's name, password and sign-in"),
    "settings-organization": Page("the organization's details and reporting settings"),
    "settings-operational-data": Page(
        "revenue, employees and other figures that intensity uses", roles=_ADMIN
    ),
    "settings-sites-users": Page("adding and changing sites and people"),
    "settings-activity-logs": Page(
        "who changed what", roles=(ClientRole.ORG_ADMIN, ClientRole.OWNER)
    ),
}


def open_to(user: User, org: Organization) -> list[str]:
    """The pages this person can open, in menu order."""
    states = org_states(org)
    documents = agents_enabled(org.pk, DOCUMENTS_CLIENT)
    return [
        key
        for key, page in PAGES.items()
        if (not page.roles or user.role in page.roles)
        and (org.maker_checker_enabled or not page.maker_checker)
        and (documents or not page.documents)
        and all(effective_state(states, feature) == "enabled" for feature in page.features)
    ]


def link_to(result: Result, pages: list[str]) -> LinkPart | None:
    """The screen that shows a result's data, when one does."""
    site = result.sites[0] if len(result.sites) == 1 else None
    match result:
        case EmissionsResult():
            if "dashboard" in pages:
                return LinkPart(page="dashboard", site=site, start=result.start, end=result.end)
            page = "site-summary" if site else ""
            if not page:
                return None
            return LinkPart(page=page, site=site, start=result.start, end=result.end)
        case EntriesResult():
            places = {(row.site.id, row.question_code, row.methodology) for row in result.rows}
            if len(places) != 1:
                return None
            first = result.rows[0]
            return LinkPart(
                page="entries",
                site=first.site,
                question_code=first.question_code,
                methodology=first.methodology,
                start=first.month,
                end=first.month,
            )
        case GapsResult():
            return LinkPart(page="sites", start=result.start, end=result.end)
