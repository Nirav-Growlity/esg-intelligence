# 0022 Report rendering, page sizes and report sums

- Status: accepted
- Date: 2026-12-16
- Decided by: the owner, before M8
- Settles: A5 and A40 (`v1-ghg-decisions.md`) for the dashboard PDF.

## Context

- Today's dashboard PDF opens the live screen in a headless browser with the caller's session cookies (S22), and any member of the organization can read an export's status by its id (S28).
- In `docs/build-plan.md`, "A4" and "A5" after the client-ready and dashboard PDFs are decision numbers. Today the client-ready PDF is 16:9 slides of 1920 × 1080 px and the dashboard PDF is one page 1440 px wide, as tall as the content.
- The build plan says every summary comes from the M7 totals engine. Three report figures today add up entries themselves and differ from the engine (`reports.md`, "Calculations" and "Edge cases and quirks"):
  1. The Excel question total sums each entry's `info.emissions`, else `emission`; for a GHG Protocol category it adds every methodology (200 in Excel where the PDF shows the month-wise minimum of 80). The PDF's own question and methodology totals add `info.emissions || emission` per entry (a GHG Protocol category's total is the engine's month-wise minimum).
  2. The client-ready Facility Contribution sums entry emissions by site name, Q19 excluded, and GHG Protocol rows excluded only when the selection is both.
  3. Scope 3 source rankings in the deck and the activity groups in the Word report sum per source.

## Options

| Choice | Option | Trade-off |
|---|---|---|
| Page sizes | **Today's sizes** | Deck matches the PPTX; neither is a paper size |
| | A4 deck, A5 dashboard | Paper sizes; changes the layout of both |
| Dashboard PDF | **Print bundle from server data** | The real dashboard components fed by server data, no credentials leave the server; a second small frontend build |
| | One-time print token | Shows the live screen, but a credential reaches the renderer and it needs network access |
| | Server-side template | No extra build; the dashboard exists twice |
| Report sums | **Keep today's three sums** | Excel and PDF can disagree on a GHG Protocol category, as today |
| | Engine everywhere | Excel matches the PDF; changes today's numbers |

## Decision

- **Page sizes stay as today:** the client-ready PDF is 16:9 slides of 1920 × 1080 px, the dashboard PDF one page 1440 px wide and as tall as the content, the GHG PDF A2 landscape.
- **The dashboard PDF is printed from a print bundle.** A second Vite entry renders the dashboard components from a JSON file. The server builds that file with the same code as the dashboard API, for the requesting user's sites and feature keys, and sends the built files with it to Gotenberg. The target is a fixed list of dashboards, not a URL. The job belongs to its requester, and the feature keys are checked again when the file is fetched.
- **Every Gotenberg render runs without network access**: all assets, fonts and data travel in the request, chart data is embedded as JSON, and text from the client is escaped. Gotenberg is reachable only inside the compose network.
- **The three sums above are kept exactly as today.** `reports/AGENTS.md` names them; every other report figure comes from `ghg.totals`, and each of the three has its own test.

## Consequences

- The production image builds the print entry with the SPA.
- ECharts renders with the SVG renderer in both the screen and the printed PDFs, from the same pinned version.
