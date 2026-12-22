# 0032 Measure list as site cards

- Status: accepted
- Date: 2026-12-21
- Decided by: the owner, from a reference screenshot of the site list (the same request as ADR 0031); the towers were picked from mockups on 2026-12-22
- Overrides: the presentation of the `/sites` list in `sites.md` (Screens, `/sites`, and the progress bar named under Calculations, scope completion % and scope columns) for exactly the points below: each site is a card, a tower per scope takes the place of the progress bars, and the expiry date moves from its own column to under the totals. Changes no figure, rule, rounding or permission, and adds no new figure except the answered and total counts on hover. The Settings-mode list (create, edit, delete, lock) is unchanged.

## Context

- The owner wants the Measure screen to read like the reference: one card per site with a type icon, completion at a glance in the dashboard's scope colours, and the totals beside it. The reference's completion ring was built and turned down for something of the product's own.
- ADR 0031 set the scope hues (Scope 1 amber, Scope 2 sky, Scope 3 violet) and asked for Measure and Calculate to follow, one screen at a time.
- Today's list shows a percentage bar and `<amount> tCO2e` per shown scope (`src/app/admin/organization/[sites]/SitesList.tsx:320` to `:365`), the two totals, and the organization's expiry date in a column of its own.

## Decisions

| Choice | Decision | Why |
|---|---|---|
| Card rows | The same table, its rows drawn as separate rounded cards (`SiteTable cards`) | Keeps the table's columns, headers, search and keyboard order; only the look changes |
| Site cell | A type icon tile (Head Quarter, Factory, Warehouse, Corporate Office, Sales Office, R&D / Analytical Lab, Branch Office; a plain building otherwise), then the name with its chips as today, the code, and the address with a pin icon, wrapping where it used to be cut off | Tells the sites apart at a glance, as in the reference |
| Scope towers | A tower per shown scope with a floor per question, coloured from the ground up as questions are answered, in the scope's ADR 0031 hue; both Scope 3 methods are violet. All towers are the same height, so fill compares across scopes. Hovering one gives its answered and total counts (`ScopeTowers`) | Shows what is left, question by question. It needs no averaged site percentage, which would count Scope 3 twice when both methods show |
| Scope figures | Beside the towers, a line per shown scope: its colour, name, amount and percentage (two decimals). Screen readers get these lines; the drawing is hidden from them | Same figures as today, lined up so they scan down the card |
| Totals | The totals keep today's labels and figures; the expiry date sits under them | One column fewer, so the card fits without scrolling sideways |

## Not changed

- No existing number, total, completion percentage, rounding or permission. Which scopes show still follows the organization's Scope 3 selection.
- The Calculate and Verify actions, the month and year picker, the search box and the pending review link work as before.
- No help text: the reference's helper lines stay out (`AGENTS.md`).
