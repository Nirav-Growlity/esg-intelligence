# 0031 Dashboard scope colours and added charts

- Status: accepted
- Date: 2026-12-21
- Decided by: the owner, from reference screenshots of the dashboard, the site list and the entry screen
- Overrides: ADR 0028 D1 (accent follows the largest) for exactly the points below: scopes take fixed hues, and inside a scope's charts the largest series leads in that scope's hue instead of brand blue. Amends `dashboard.md` C8 (a monthly line on each KPI card), C9 (monthly bars above the Scope 3 donut, slices split by a gap), S1 (two added charts) and S2 with "PDF of the dashboard" (the PDF takes the scope colours and the KPI lines). Changes no figure, rule or rounding. ADR 0028 D2 to D7 stand.

## Context

- The owner wants the dashboard to read like the reference: one colour per scope everywhere, a line in each KPI card, all scopes stacked by month, a flow from each scope to its sources, and Scope 3 by month.
- ADR 0028 D1 gives the accent to whatever is largest and greys to the rest. Asked how the two combine, the owner chose fixed scope hues, with D1's "largest leads" kept inside each scope.
- Today's dashboard has monthly cells for Q1 to Q5 and Q19 only (`dashboard.md` C5), so Scope 3 by month and the scope totals by month aren't in the response.
- `dashboard.md` marks the per-year FY charts as a FIX (the charts and the KPI cards disagree), so the charts that span the window (the stacked total and the KPI lines) don't split it by year. The Scope 3 bars sit beside the Scope 1 and 2 charts and read the picked year as they do, on purpose.
- The owner kept today's surfaces, inputs and tokens (ADR 0002, 0023, 0028) and asked for one screen at a time: dashboard first, then Measure, then Calculate.

## Decisions

| Choice | Decision | Why |
|---|---|---|
| Scope colours | Scope 1 amber, Scope 2 sky, Scope 3 violet. Light `#d97706`, `#0284c7`, `#7c3aed`; dark `#d98a0b`, `#0ea5e9`, `#8b5cf6` (`theme.scopes` in `components/charts/theme.ts`) | Passes the dataviz validator in that order on each card surface (`#ffffff`, `#131419`; colour-blind ΔE 9.2 light, 10.9 dark). Brand blue stays the app's accent and the total's colour |
| Inside a scope | `scopeTheme` makes the scope's hue the lead: on the Scope 1, 2 and 3 cards the largest series or category takes the scope's hue and the rest keep D1's neutral steps by size | D1's ranking survives; only the accent changes |
| KPI cards | Each scope's dot and its part of the split bar take its hue (the rank fills go). Every card gets a line of the window's months in order: the scope in its hue, the total (the shown Scope 3 method) in brand blue | The figure stays the value; the line shows its shape |
| Total GHG Emissions | Monthly bars of Scope 1, 2 and the shown Scope 3 method, stacked, over the window's months in order, with the month's total in the tooltip; no year picker | Each month's stack is the shown total for that month; no FY split (the C6 FIX) |
| Emission Breakdown | A Sankey from each scope above 0 to its questions (Q1 to Q3, Q4 and Q5 from the C5 cells) or Scope 3 categories (by the shown method); what the cells leave out flows into "Scope N, other"; parts at or below 0 are left out; each scope node is labelled with its real total; nodes are keyed by scope and code | Q19 stays out, as in every total. Node sizes can differ from the label only when negative rows exist |
| Scope 3 card | Monthly bars above the donut, reading the picked calendar year as the Scope 1 and 2 cards do (C6); the baseline's months matched by calendar month. Donut slices are split by a gap instead of a surface border | Same picker, same reading as its neighbours |
| Fills | Bars fade from the hue to 60 % at the axis, areas from 22 % to clear | The reference's depth without a new token |
| API | `scopeMonthly` on each `DashboardYear`: `scope1`, `scope2`, `scope3Defra`, `scope3Protocol`, twelve cells each, built as `totals` of each month's rows (`engine.scope_cells`) | Cells add up to the period's totals exactly; the protocol pick never spans two site-months, so picking per month changes nothing. `monthly` (C5) is unchanged |

**Amended 2026-12-22 (the owner): a colour for every question and category.** This replaces ADR 0028 D1's neutral steps and its grey "Other" slice, from the owner's reference.

- The largest still leads in its scope's hue. The others take one of 14 hues by size (`STEPS` in `charts/theme.ts`), enough for the 15 GHG Protocol categories, so nothing folds into "Other". It applies to the Scope 3 donut and list, the Scope 1 and 2 breakdowns, the Emission Breakdown chart and the PDF.
- Colours are ranked over the whole period, so a category keeps its colour in every year, in the baseline and in the Emission Breakdown chart, whose flows fade from the scope's hue into the category's.
- Slices have a minimum size, so a small category stays visible beside a dominant one. The list beside the donut has the exact figures.
- The order passes the dataviz validator for neighbours on both card surfaces (colour-blind ΔE 8.2 at worst, contrast at least 3:1). This many hues can't all differ from each other: some are close to another category's or another scope's, so the list, the legends and the labels name each one.

The new charts follow ADR 0028's merged updates: each series has an id, so it morphs when the filters change, and each builder sets every key it uses.

## Not changed

- No number, total, factor, rounding or stored value. The donut's list, the Scope 1 and 2 pickers, the change against the baseline and the folding of empty cards work as before.
- The dashboard PDF (ADR 0022) picks up the scope colours and the KPI lines, but not the stacked chart, the Sankey or the Scope 3 bars yet.
- No help text: the reference's info icons and helper lines stay out (`AGENTS.md`).
