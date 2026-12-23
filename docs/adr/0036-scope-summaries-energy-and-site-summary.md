# 0036 Scope summaries, Energy Analytics and Site Summary

- Status: accepted
- Date: 2026-12-23
- Decided by: the owner, who asked for the three screens from pictures of today's and approved the choices below, the Data Completion figure among them
- Overrides: the release boundary in `docs/spec/v1-ghg-decisions.md`, which left the site's energy page out; the layout of today's screens (`Scope1Dashboard`, `Scope2Dashboard`, `Scope3Dashboard`, `ESGSummary`, `EnergyAnalytics` in the old app); and the figures named under "What differs from today"

## Decisions

| Choice | Decision | Why |
|---|---|---|
| Where they are | In the question list (ADR 0034): a Summary row under each open scope's questions, then Energy Analytics and Site Summary under the scopes | Where today's menus have them |
| Addresses | `/ghg-emission/<site>/<scope>/summary` with `scope-1`, `scope-2`, `scope-3` (DEFRA) and `scope-3-ghg`, `/ghg-emission/<site>/energy`, and `/ghg-emission/<site>/summary` | The first two are today's addresses. A link to today's energy page doesn't carry over: it holds a date range and an old site token |
| Period | A summary has the dashboard's period panel without the baseline: CY, FY or Timeframe. The address also holds the entry month (`entryMonth`, `entryYear`), so going back to a question opens the month the person came from. Energy is for one month, as today | One panel on every screen; the two periods are different things |
| Figures | Every emission comes from the totals engine (`ghg/totals/`), so a summary, the dashboard and the reports agree (A9, A10) | Today four paths disagree |
| Avoided emission | Q19 is in Scope 2's lists, count and chart with its share, marked Avoided, and never in a total | As today |
| Scope 3 | By the method in the address; an org on both switches between them. A GHG Protocol category opens to its methodologies, with the counted one marked. The site summary leads with DEFRA (A8) | As today |
| Energy colours | Brand blue for non-renewable, the green of the chart steps for renewable, in every part of the page | Checked with the dataviz validator on both card surfaces |

## What differs from today

| Figure | Today | Here |
|---|---|---|
| Data Completion | Reads December only. With no December data it shows 100% when any category has emissions, else 0% | The scope's questions with an entry in the period on show, skipped ones included, of all its questions. 100% only when every question has one |
| Emissions trend, months | For FY and Timeframe, loads whole calendar years | The months of the period on show, one after the other |
| Emissions trend, Q19 | Stacked with Scope 2's other questions, so the chart's total includes the avoided emission | The other questions are stacked into the scope's total; Q19 stands beside the stack, in no total |
| GHG Protocol categories | Every category opens, to methodologies at 0 where it has no entries | A category opens only when it has entries |
| Energy by month | Two bar charts by month. Opened from the menu, they hold only the one month the page is for | Left out |
| Access | The energy page and summaries don't check the site assignment (S30) | A person sees only the sites they are assigned to |

## Consequences

- Reads only: no new table, operation or stored value.
- `fuel_categories_2025.json` holds the category and kind (renewable or not) of today's 39 fuels.
