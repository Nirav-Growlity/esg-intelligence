# 0028 Data-led dashboard and interface polish

- Status: accepted
- Date: 2026-12-21
- Decided by: the owner, after an unslop audit of the frontend
- Overrides: `dashboard.md` C8 (KPI card layout), C9 (the "No Data" ring on the screen), S1 (chart colours and layout), and S2 with "PDF of the dashboard" (the PDF gets D1, D2 and D5) for exactly the points below; ADR 0002 A1 and A3 (pill buttons, 10px inputs). Everything else in ADR 0002 and ADR 0023 stands: brand blue `#4186f3`, Inter, layered surfaces, the sidebar shell, compact density.

## Context

An audit against the unslop checklist found the interface mostly clean: no gradients, glows, emoji or hype copy. The remaining issues were craft: pill buttons beside 14px cards, weight 600 used for hierarchy, KPI figures without tabular digits, no shared easing, and a dashboard where every card and series had equal weight, so nothing led. The owner asked for the polish plus a dashboard that changes with its data.

## Decisions

| # | Decision | Choice |
|---|---|---|
| D1 | Accent follows the largest | On the KPI cards the largest scope takes brand blue and the others neutral steps (`RANK_FILL` in `kpi-cards.tsx`). In a chart the series or slice with the largest total takes brand blue and the others neutral steps ranked by size (`components/charts/theme.ts`). Nothing showing 0 takes the accent. Every chart of a card colours a series or category alike, ranked on the current chart (on screen, the chart's picked year; in the PDF, the whole window), or on the baseline when that is empty. Replaces the fixed categorical order (blue, orange, green, ...). |
| D2 | Change against the baseline | With a baseline year picked, each current-period KPI card shows its change, `±x.x% vs Baseline (year)`, from the figures as the cards show them (two decimals, 0 or below as 0; none when the baseline shows 0; a change that reads 0.0% is uncoloured). Down reads green, up red, since lower emissions are the goal. On screen and in the PDF. |
| D3 | Empty data folds away | A Scope 1, Scope 2 or Scope 3 card with nothing to draw in either period folds to its title, "No Data" and its pickers, and the other monthly chart takes the full width. On screen only: the PDF keeps today's rule of leaving out years with no data. |
| D4 | Figures move on change | When the filters change, KPI figures count to their new value and chart series morph from their old values (series keep an id). Values never change; reduced motion and the PDF jump straight to the result. |
| D5 | Lead total | The total card spans two columns and carries the scope split as one bar; the share bars inside the scope cards go, their percentages stay. |
| D6 | Controls and type | Buttons, inputs, selects and toggles share one 8px radius; cards stay 14px. Buttons scale to 0.97 on press. Weight 500 is the top weight (no 600); KPI figures use tabular digits. |
| D7 | Motion | One strong ease-out, `cubic-bezier(0.23, 1, 0.32, 1)`, is Tailwind's `ease-out` and the default for every transition, at 160ms; transitions name the properties they move. |

## Consequences

- The dashboard reads differently per organization: the lead colour lands on whatever drives its footprint.
- One new message, `dashboard.kpis.versus`, in all 14 locales.
- The ECharts wrapper merges updates (`replaceMerge: ['series', 'legend']`) instead of replacing the option, so builders must set every key they use (`legend.show` and the donut's `tooltip.show` are explicit; the value axis sets `max: null` to clear a previous bound). The legend is rebuilt on each update, so a series the reader hid shows again in a new view.
- The light `--success` token darkens from `#2f9450` to `#23793f`, so green text reaches 4.5:1 on white everywhere it is used.
