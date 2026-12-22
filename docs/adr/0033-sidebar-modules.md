# 0033 Sidebar grouped into modules

- Status: accepted
- Date: 2026-12-22
- Decided by: the owner
- Overrides: ADR 0023 G2, "the items, order", for the organization sidebar only, and `navigation.md` where Reports opens the Reports page. Route and server permissions, and the gates of the other links, are unchanged; the Reports link's gate changes as below. The admin sidebar is unchanged.

## Decisions

| Choice | Decision | Why |
|---|---|---|
| Modules | **GHG Emission** holds Dashboard, Measure and Intensity Metrics. **Reports** holds GHG Report. Agent proposals stays a link of its own below them | Later modules each get their own group |
| Folding | One module is open at a time: the one the page is in, until another is opened from its row | The owner's request; the list stays short as modules are added |
| Current module | Its row wears the brand colour, and the tint as well while it is folded | The place stays marked when its page row is hidden |
| GHG Report | Opens the report directly. It is hidden when `reports.ghg` is hidden and carries a lock unless `reports.ghg.preview` is enabled, the rule the Reports page applies to its row. The Reports page keeps its address and the report's back link | It is the only report, so the list in between was one extra click. An organization with `reports` on but `reports.ghg` hidden no longer sees an empty Reports page, and a locked report now shows its lock in the sidebar and opens the feature-unavailable page |
| Collapsed sidebar | The pages show as their own icons, without the module rows. The Growlity G, from the current app, takes the place of the full logo | Every page stays one click away, and the brand stays visible |
| Footer | The current app's footer is back under the organization's pages, as one slim row: copyright, Privacy Policy, Terms of Service and the four social links. A site's entry and approval pages and the report go without it, as today. The legal texts are the current app's, word for word | It was missing from the rebuild |
| Bottom bar and toasts | The entry pages' emission total stays at the bottom of the window, also on a short page (its layout: ADR 0034). Toasts open at the bottom centre, above it | The owner's request |
| Names | "GHG Emission" uses the current app's translations; "GHG Report" is new in the 14 languages | |
