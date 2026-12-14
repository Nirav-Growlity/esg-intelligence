# v1 GHG release: decisions for the product owner

The first release of the new platform covers GHG emissions only: Scope 1, Scope 2 and Scope 3 by both methods, DEFRA (Q1–Q19) and GHG Protocol (C1–C15). This file lists what the owner must answer before AI agents build it. Every item comes from [open-questions.md](open-questions.md) or [security-findings.md](security-findings.md) and links to the spec section it came from.

Answer by number, for example "A8: b". "Accept recommendation" is a valid answer for any item.

## Owner decision: keep the current logic (2026-12-12)

The new platform keeps the current platform's logic. That answers most items below without a separate decision:

- **Calculation, totals, factor selection, stored data and business rules:** keep current behaviour exactly, including items marked FIX or DECIDE in the specs. Historical entries keep their stored values.
- **Security (A32–A42 and security-findings.md):** not carried over. The new platform is secure from the ground up.
- **Defects that only crash, hang or show a wrong message** without changing any number or rule: fix them.
- **Form definitions and emission factor storage (A1, A23, A24):** this is the one area that changes on purpose, because the yearly JSON files are hard to maintain. See [../proposals/question-and-factor-data.md](../proposals/question-and-factor-data.md). Calculation results must stay identical.
- **Release boundary (A2–A7):** in, as today.

Where today's app behaves two ways, the default is the behaviour users see in the dashboard and report:

| Item | Default |
|---|---|
| A8 | DEFRA is the headline Scope 3 total when an organization uses both methods, as today. |
| A9, A10 | The dashboard and report path is the reference: approved rows only when maker-checker is on, locked sites hidden, negatives summed. Other summaries must give the same numbers. |
| A11 | Q17 is grouped under Scope 3 (DEFRA) in totals, as today. Q6–Q8 scope and titles come from the questions table, as today. |
| A14 | Use the current calculator: a `km` row uses the consumption field only. Stored historical values are kept as they are. |
| A21 | Keep the current GHG Protocol category formulas. |

The rest of this file remains as a reference for what "current behaviour" means in each area.

## Summary

### Release boundary

| Module or platform piece | v1 | Spec |
|---|---|---|
| Accounts and sign-in (sessions, passwords, reset, "login as") | IN | [accounts.md](accounts.md) |
| Organizations (tenant record, measurement year, Scope 3 method, maker-checker switch) | IN | [organizations.md](organizations.md) |
| Sites (create, edit, delete, lock, limits) | IN | [sites.md](sites.md) |
| Users, roles and feature access | IN | [permissions.md](permissions.md), [auth-and-permissions.md](_platform/auth-and-permissions.md) |
| Emission factors, incl. CEA and exceptional factors and the admin factor screen (edit, import, clone) | IN | [factors.md](factors.md) |
| GHG entries, Q1–Q19 and C1–C15 | IN | [entries.md](entries.md) |
| Calculation and aggregation | IN | [calculation.md](calculation.md) |
| Question catalog (field definitions per question and year) | IN | [question-catalog.md](question-catalog.md) |
| Approvals: maker-checker for GHG entries | IN | [approvals.md](approvals.md) |
| GHG dashboard | IN | [dashboard.md](dashboard.md) |
| GHG report (PDF, Excel) | IN | [reports.md](reports.md) |
| Attachments on entries | IN | [files.md](files.md), [files-and-storage.md](_platform/files-and-storage.md) |
| Audit log | IN | [audit.md](audit.md) |
| Notifications (account emails, in-app inbox) | IN | [notifications.md](notifications.md) |
| Tenancy, data model, glossary, JSON shapes | IN | [multi-tenancy.md](_platform/multi-tenancy.md), [data-model.md](_platform/data-model.md) |
| Question builder (admin editing of form versions) | BOUNDARY (A1) | [question-builder.md](question-builder.md) |
| Translations (14 locales, machine translation) | BOUNDARY (A2) | [translations.md](translations.md) |
| Site and organization intensity | BOUNDARY (A3) | [intensity.md](intensity.md) |
| GHG client-ready report (Word with AI-written text, PPTX, PDF deck) | BOUNDARY (A4) | [reports.md](reports.md) |
| Dashboard-to-PDF capture | BOUNDARY (A5) | [dashboard.md](dashboard.md#reports-and-exports) |
| Staff change requests and edit-access requests (Super Admin queue) | BOUNDARY (A6) | [approvals.md](approvals.md#admin-change-requests) |
| Staff landing with cross-organization totals | BOUNDARY (A7) | [navigation.md](navigation.md) |
| ESG data management, ESG score, BRSR, KPI, decarbonisation, materiality, suppliers, AI assistant, operational metrics, Growlity sync and developer tools, resources and help, remove candidates | OUT | see the end of this file |

Counts: 15 IN, 7 BOUNDARY, 12 OUT.

### Counts per tier

| Tier | Items | Meaning |
|---|---|---|
| A. Blocks the build | 42 (7 boundary, 24 GHG behaviour, 11 security "don't carry over") | Changes calculation results, stored data, permissions or totals |
| B. Before launch | 25 | Needed before real users; building can start |
| C. Can wait | 41 | Cosmetic, rare, or about code the new platform won't reproduce |

The items merge 328 register entries from IN and BOUNDARY specs; 45 of those concern OUT features (ESG snapshots, KPI, suppliers and so on) and are counted at the end, not listed.

### Top 10 decisions by impact

1. **A8**: which Scope 3 method the headline total uses when an organization has both.
2. **A9**: which rows count in totals (approval status, locked sites, negative values).
3. **A10**: one totals implementation, so dashboard, report and summaries agree.
4. **A11**: Q17 scope, and the live scope of Q6, Q7 and Q8.
5. **A15**: whether an edit keeps the factor stored on the entry or takes today's factor.
6. **A18**: CEA financial-year rules for India electricity.
7. **A14**: Q12/Q16 `km` rows with blank consumption.
8. **A27**: maker-checker rules carried into v1.
9. **A24**: which historical form years (2015–2025) the new platform must read and edit.
10. **A33/A34**: one staff authority model and tenancy enforced in the database, not per handler.

---

## A. Blocks the build

### Release boundary

**A1. Is the question builder (admin editing of form versions) in v1?**
- Now: staff edit form schemas and factors per question and year in a visual or code editor; forms are read from `formversions` first, then JSON files.
- Options: (a) in, rebuilt as today; (b) out: forms ship as versioned files in the repo, factors still editable on the factor screen.
- Recommend: (b), because v1 needs stable forms and the builder has its own open problems (option renames break saved entries, see B24).
- Links: [question-builder.md](question-builder.md#edge-cases-and-quirks), [question-builder.md](question-builder.md#open-questions)

**A2. Which languages does v1 ship?**
- Now: 14 UI locales, question labels translated by machine at run time, server messages English only.
- Options: (a) all 14 with machine translation; (b) English only; (c) English plus a short list with reviewed message files, no run-time machine translation.
- Recommend: (c), because GHG labels feed reports and must be stable; name the list.
- Links: [translations.md](translations.md#edge-cases-and-quirks), [translations.md](translations.md#open-questions)

**A3. Are site and organization intensity metrics in v1?**
- Now: intensities divide GHG totals by revenue, employees, area and similar figures; the site figures come from operational metrics (OUT) and the site dashboard lives inside the ESG site form (OUT).
- Options: (a) in, with org-level denominators only; (b) in, site and org; (c) out.
- Recommend: (a) if a customer needs intensity at launch, else (c); site denominators depend on an OUT module. If in, answer A31.
- Links: [intensity.md](intensity.md#purpose), [intensity.md](intensity.md#edge-cases-and-quirks)

**A4. Is the client-ready GHG report (Word with AI-written narrative, PPTX and PDF deck) in v1?**
- Now: three formats; Word text is written by an AI provider and translated; deck and PDF are fixed English with Growlity branding.
- Options: (a) all three; (b) Word only, AI text shown to a person for confirmation before it is saved; (c) out, GHG PDF and Excel only.
- Recommend: (c) for the first cut, (b) as the first follow-up, because the AI text and branding questions (B13) are not settled.
- Links: [reports.md](reports.md#ghg-client-ready-word-a4-portrait), [reports.md](reports.md#edge-cases-and-quirks)

**A5. Is dashboard-to-PDF capture in v1?**
- Now: a headless browser opens the dashboard with the caller's session cookies and prints it (security finding S22).
- Options: (a) keep capture, without cookie forwarding (A40); (b) out, the GHG report covers printing.
- Recommend: (b), because the GHG PDF report already exports the same numbers.
- Links: [dashboard.md](dashboard.md#pdf-of-the-dashboard), [reports.md](reports.md#edge-cases-and-quirks)

**A6. Are staff change requests and timed edit-access requests in v1?**
- Now: Admin staff changes to orgs, sites and users wait for Super Admin approval; Admin staff impersonate read-only unless granted 1–48 h edit access.
- Options: (a) in as today; (b) v1 has only Super Admin staff who apply changes directly, impersonation read-only for everyone else.
- Recommend: (b), because it removes a second approval system from v1; impersonation stays read-only (A41).
- Links: [approvals.md](approvals.md#admin-change-requests), [approvals.md](approvals.md#admin-access-requests), [organizations.md](organizations.md#open-questions) (OQ5), [auth-and-permissions.md](_platform/auth-and-permissions.md#open-questions) (OQ3)

**A7. Is the staff landing page with cross-organization totals in v1?**
- Now: staff see totals across all orgs that count only approved entries.
- Options: (a) in; (b) out, staff open an org to see its dashboard.
- Recommend: (b), because cross-org reads need extra RLS exceptions.
- Links: [navigation.md](navigation.md)

### Totals and scopes

**A8. When an organization uses both Scope 3 methods, which one is in the headline total?**
- Now: setting `both` (also used when the setting is missing) shows DEFRA in the main total, with a switch on the dashboard; reports print both totals; the deck headline uses DEFRA; a new org's default state for `ghg.scope3.defra` was not traced.
- Options: (a) keep: DEFRA is the headline, Protocol a second total; (b) the org picks a primary method, used for headline, deck and trend; (c) no single headline, always show both side by side.
- Recommend: (b) with DEFRA as default, because the two methods estimate the same emissions and must never be added.
- Links: [dashboard.md](dashboard.md#c2-defra-basis-totals-and-scope-sums), [reports.md](reports.md#ghg-client-ready-pptx-1609-1333--75-in), [calculation.md](calculation.md#open-questions) (OQ5), [organizations.md](organizations.md#calculations)

**A9. Which rows count in every total?**
- Now: with maker-checker on, normal reads return only approved rows (dashboard, report and platform admin totals included, through the database plugin); the raw site-month summaries count every status. Locked-site rows are hidden from dashboard and report but counted in the raw summaries. Negative emissions are added to totals and only flagged. The report skips rows with null info or emission; the dashboard counts them as 0.
- Options: (a) keep each path as is; (b) one rule: count only approved rows when maker-checker is on (all live rows when off), exclude locked sites and deleted orgs, refuse negative emissions at save so none reach totals, treat null emission as a skipped month.
- Recommend: (b), because the same month must give the same number on every screen.
- Links: [calculation.md](calculation.md#divergence-register) (D3, D6, D14), [calculation.md](calculation.md#edge-cases-and-quirks), [dashboard.md](dashboard.md#edge-cases-and-quirks) (item 3), [dashboard.md](dashboard.md#open-questions) (OQ2), [approvals.md](approvals.md#read-visibility)

**A10. Which totals path is the reference, so that dashboard, report and summaries agree?**
- Now: four paths disagree: the dashboard model (minimum per site-month for GHG Protocol), an older `/api/ghg-dashboard` (plain sum of all Protocol rows, different baseline window, no site filter), the report summary (groups by the question's scope, adds scopes 1–3 only) and the raw site-month SQL summaries (Q19 inside Scope 2, no org filter in one query). Rows with scope `3-ghg` or `4` reach the dashboard total but no scope card.
- Options: (a) keep each; (b) one calculation service: dashboard model rules, grouped by the question's scope, total = Scope 1 + 2 + 3 (chosen method), GHG Protocol categories by lowest non-zero method per site and month, Q19 outside totals; drop the old route and raw summaries.
- Recommend: (b), because the source comment says the minimum rule is intended and reports must match the dashboard.
- Links: [calculation.md](calculation.md#divergence-register) (D1, D2, D13, D16), [calculation.md](calculation.md#totals-matrix), [dashboard.md](dashboard.md#edge-cases-and-quirks) (items 1, 4), [dashboard.md](dashboard.md#open-questions) (OQ1, OQ4, OQ8), [calculation.md](calculation.md#open-questions) (OQ8)

**A11. Which scope and category does Q17 (T&D loss) belong to, and what are the live scope and titles of Q6, Q7 and Q8?**
- Now: Q17's form says Scope 2, the insert code and the feature bucket treat it as Scope 3 DEFRA, the stored value is only in the live `questions` table. Q6, Q7 and Q8 scope and titles exist only in that table; the glossary, slug labels and form JSON name them differently (water supply, water treatment, purchased goods per the forms).
- Options: (a) read the live table and keep whatever it says; (b) set Q17 = Scope 3 (fuel- and energy-related, GHG Protocol category 3), confirm Q6–Q8 from the forms, and migrate stored rows to match.
- Recommend: (b), because T&D loss on purchased electricity is Scope 3 under the GHG Protocol; pull the live `questions` rows first to see what moves.
- Links: [calculation.md](calculation.md#divergence-register) (D7), [calculation.md](calculation.md#open-questions) (OQ1), [glossary.md](_platform/glossary.md#open-questions) (OQ3, OQ4), [entries.md](entries.md#open-questions) (OQ2)

**A12. How is Q19 (renewable generation, avoided emissions) reported?**
- Now: form scope 2; excluded from dashboard totals but drawn in the Scope 2 chart; summed separately as "avoided" in reports; added into Scope 2 by the raw summaries; gated by the Scope 3 DEFRA feature; uses the Q4 CEA factors.
- Options: (a) keep the mix; (b) Q19 is its own "avoided emissions" line, never inside any scope or total, shown next to the totals; gated by its own feature or with Scope 2.
- Recommend: (b), because the GHG Protocol reports avoided emissions separately from the inventory. Factor question in A18.
- Links: [calculation.md](calculation.md#aggregation), [calculation.md](calculation.md#divergence-register) (D2), [entries.md](entries.md#q19-renewable-electricity-generation---avoided-emission)

**A13. Can an organization change its measurement year (calendar vs financial) after entries exist, and is the financial year always April–March?**
- Now: no guard on changing it; FY is fixed April–March; the setting decides dashboard and report windows.
- Options: (a) allow freely; (b) allow, but only an org admin, with an audit row and no data change; (c) lock once entries exist.
- Recommend: (b) and keep April–March for v1, because entries are monthly, so totals for either window can always be recomputed.
- Links: [organizations.md](organizations.md#open-questions) (OQ4), [organizations.md](organizations.md#change-measurement-year)

### Calculation

**A14. Q12 and Q16 rows with unit `km` and blank consumption: use passengers × distance?**
- Now: old stored values equal passengers × distance × factor (for example 2 × 1000 × 0.2 / 1000 = 0.4 t), but today's calculator reads only consumption, so a re-save silently turns them into 0. Q10 prefers consumption over passengers × distance, and the bulk importer writes distance into both fields.
- Options: (a) keep today's calculator (old values are a legacy artefact; re-saves drop to 0); (b) when consumption is blank, use passengers × distance; refuse a row that has neither.
- Recommend: (b), because it reproduces the stored golden values and stops silent zeros; verify the Q10 import path against golden data.
- Links: [calculation.md](calculation.md#edge-cases-and-quirks), [calculation.md](calculation.md#open-questions) (OQ10), [entries.md](entries.md#edge-cases-and-quirks) (item 21), [entries.md](entries.md#open-questions) (OQ6)

**A15. When an entry is edited, which factor applies: the one stored on it or today's?**
- Now: Q1–Q11 reuse the stored factor; Q12–Q18 and C1–C15 take today's factor on each save. The stored type, unit and selects override what the user submitted, while the submitted values are saved. Admin factor edits never recalculate old entries, though the import screen says they "instantly update all calculations". Insert trusts a factor sent by the client.
- Options: (a) keep the split; (b) freeze for all questions: an entry keeps its factor unless the user changes an input that selects the factor, then it takes the current one; the server ignores client-sent factors and refuses changes to locked fields; (c) always use today's factor.
- Recommend: (b), because historic totals must not move when a factor table is corrected; fix the import copy to match.
- Links: [calculation.md](calculation.md#divergence-register) (D4, D15), [calculation.md](calculation.md#open-questions) (OQ6), [factors.md](factors.md#edge-cases-and-quirks) (item 2), [entries.md](entries.md#edge-cases-and-quirks) (items 1, 2)

**A16. If a year has no factors, or only some, what does the form use?**
- Now: the form falls back silently to an earlier year's schema factors; the admin screen inherits a prior year only when a question has zero rows that year; the template uses the schema, not the prior year's database rows; a database context replaces the whole schema context. Rules for C1–C15 years were never written.
- Options: (a) keep; (b) one rule everywhere: use the latest year at or before the entry year, per context and unit, and show the year used on the entry; (c) no fallback: block entry until factors exist for that year.
- Recommend: (b), because users can't wait for the yearly factor release, and the entry records which year applied.
- Links: [calculation.md](calculation.md#edge-cases-and-quirks), [factors.md](factors.md#edge-cases-and-quirks) (items 4, 5, 9), [factors.md](factors.md#open-questions) (OQ7)

**A17. Which source is the default when the user picks none, and under which field name is the source sent?**
- Now: the default is the first key of a JSON map, whose order the database may change; most questions read `emissionSource`, Q16 and C1–C15 read `source`, and Q13's form resets a `source` field.
- Options: (a) keep; (b) store an explicit default source per question, context and year, and use one field name.
- Recommend: (b), because the default should not depend on how the database orders JSON keys.
- Links: [factors.md](factors.md#edge-cases-and-quirks) (item 10), [factors.md](factors.md#open-questions) (OQ3), [calculation.md](calculation.md#divergence-register) (D5), [calculation.md](calculation.md#open-questions) (OQ7)

**A18. CEA (India grid) financial-year rules.**
- Now: a CEA row matches month by month, inclusive at both ends, April–March. With no month the form assumes April. Overlapping periods are accepted, and the match is then undefined. When the next FY's row doesn't exist yet, a user who chose CEA gets "Emission source not found". CEA is never the default source. A matched CEA value overwrites any stored `cea` source. Q19 reuses the Q4 rows.
- Options, per sub-question: (1) reject overlapping periods: yes / no; (2) missing FY row: block with a clear message / use the latest earlier FY and say so on the entry; (3) CEA as the default source for India electricity: yes / no; (4) Q19 has its own CEA rows / shares Q4's.
- Recommend: (1) yes; (2) latest earlier FY, flagged, because CEA publishes late; (3) yes for Indian sites, because CEA is the national authority; (4) share Q4's, as the code comment says it was designed that way.
- Links: [calculation.md](calculation.md#cea-factors-india-electricity), [factors.md](factors.md#cea-india-grid-financial-year), [factors.md](factors.md#edge-cases-and-quirks) (items 6, 7), [factors.md](factors.md#open-questions) (OQ6), [calculation.md](calculation.md#open-questions) (OQ4)

**A19. How do Q4 (electricity) and its auto-created Q17 (T&D loss) stay paired?**
- Now: saving Q4 creates a Q17 row using the first source, not Q4's; if that fails it is skipped silently. Editing Q4 updates only the first Q17 child; editing Q17 rewrites Q4; deleting Q4 deletes all children.
- Options: (a) keep; (b) Q17 is derived only: same source as Q4, created in the same transaction (Q4 fails if Q17 fails), not editable on its own, one child per Q4.
- Recommend: (b), because Q17 has no inputs of its own.
- Links: [entries.md](entries.md#linked-entries), [entries.md](entries.md#edge-cases-and-quirks) (items 9, 10), [calculation.md](calculation.md#edge-cases-and-quirks)

**A20. Q13 and Q18 are duplicate freight forms with different units (`tonne.km` vs `tonne_km`) and very different factors. Which is correct?**
- Now: both exist; Q13 is upstream, Q18 downstream by title.
- Options: (a) keep both as they are; (b) keep both questions (upstream and downstream) on one factor set and one unit key; (c) merge into one question with a direction field.
- Recommend: (b), because the split matters for reporting but the factors for the same vehicle shouldn't differ; name the correct factor set.
- Links: [entries.md](entries.md#edge-cases-and-quirks) (item 19)

**A21. Confirm the fixes to GHG Protocol category formulas.**
- Now: C14 franchise-specific multiplies by the typed share without /100 while C14 average divides by 100; C14 average turns a 0 allocation into 100%; C15 average stores the unallocated estimate in the emission column; C15 investment-specific divides by the share; C2 supplier-specific lacks /1000; C5 share is a fraction, C12 a percent. Which C11 and C12 method set is canonical is unclear.
- Options: (a) keep for parity with stored data; (b) fix each, all shares as percent, store the allocated figure, recalculate existing rows in migration.
- Recommend: (b), because each item gives a wrong tonnage; list the affected stored rows before migrating. Name the C11/C12 method set (form values or totals labels).
- Links: [calculation.md](calculation.md#divergence-register) (D8), [entries.md](entries.md#edge-cases-and-quirks) (item 18), [glossary.md](_platform/glossary.md#open-questions) (OQ6)

**A22. Return flights: one doubled row or two linked rows?**
- Now: a return flight is stored as one row with doubled emission and no link to the outbound leg.
- Options: (a) keep one doubled row; (b) one row with a "return" flag and the doubling computed.
- Recommend: (b), because the stored data then says why the value is double.
- Links: [calculation.md](calculation.md#edge-cases-and-quirks)

### Stored data

**A23. Which is the source of truth for form schemas and factors?**
- Now: `formversions` rows win over `questions/{year}/{Q}.json`, which win over legacy `src/data/question` files; live `emission_factor_values` override the JSON; reports still read the legacy path in one place and merge differently from the form.
- Options: (a) keep three layers; (b) schemas as versioned files (or one table if A1 = in), factors only in the factor table, one loader for forms and reports.
- Recommend: (b), because two loaders already show different factors for the same year.
- Links: [factors.md](factors.md#open-questions) (OQ8, OQ9), [question-builder.md](question-builder.md#open-questions) (OQ4)

**A24. Which historical form years must the new platform read and edit?**
- Now: each year 2015–2026 has its own form and factors; 2016–2020 actually serve the 2015 schema once seeded; context keys use more than one encoding (dot- and underscore-joined).
- Options: (a) all years editable; (b) all years readable, edit only from a cut-off year (for example 2021); (c) only years with customer data.
- Recommend: (b), with the cut-off set from the golden data, because old schemas multiply the forms to build; all stored context key encodings must still read.
- Links: [entries.md](entries.md#open-questions) (OQ9), [question-builder.md](question-builder.md#open-questions) (OQ3), [glossary.md](_platform/glossary.md#open-questions) (OQ1)

**A25. What exactly is stored per entry?**
- Now: `entries.info` keys depend on which route last wrote the row (insert spreads the whole result, update and bulk store named keys); `entries.emission` is text, `ghg_protocol_entries.emission` is decimal.
- Options: (a) keep; (b) one defined set of info keys and one numeric emission type with fixed precision for both tables.
- Recommend: (b), with emission stored to at least 6 decimals of tCO2e, because totals and migration need a known shape.
- Links: [json-shapes.md](_platform/json-shapes.md#open-questions) (OQ1), [calculation.md](calculation.md#open-questions) (OQ2)

**A26. How is a user's site assignment stored, and what happens to it when a site is deleted or locked?**
- Now: a comma-separated string with sentinel values (`-1`, `NaN`, blank); how it changes on site delete or lock was not found.
- Options: (a) keep the string; (b) a user–site link table, "all sites" as an explicit flag, rows removed when a site is deleted.
- Recommend: (b), because row-level security needs a queryable assignment.
- Links: [multi-tenancy.md](_platform/multi-tenancy.md#edge-cases-and-quirks), [sites.md](sites.md#open-questions) (OQ2)

### Permissions and workflow

**A27. Confirm the maker-checker rules for GHG entries.**
- Now: with the flag on, writes by anyone except an org admin go to `review`; an org admin's own writes are approved. Only org admins decide, limited to their sites, in batches of up to 50 with a required comment. Entries in review are locked, as is the linked Q4/Q17. Turning the flag on approves everything pending. Turning it off is blocked while anything is in review, and rejected rows are then soft-deleted. Skipped questions from non-admins also go to review. Rejected rows can be decided again.
- Options: (a) keep all; (b) keep, but a skip is not reviewed; (c) keep, but switching off keeps rejected rows (marked) instead of deleting them.
- Recommend: (a) plus (c), because deleting user data on a settings change is surprising; the AI-agent confirmation step is separate from maker-checker and doesn't replace it.
- Links: [approvals.md](approvals.md#status-on-write-maker), [approvals.md](approvals.md#maker-checker-switch), [approvals.md](approvals.md#edge-cases-and-quirks), [entries.md](entries.md#open-questions) (OQ5)

**A28. Are entries of a locked site read-only?**
- Now: insert, skip and bulk refuse a locked site, but update and delete still work; locked rows are hidden from dashboard and report.
- Options: (a) keep; (b) a locked site is fully read-only until unlocked.
- Recommend: (b), because lock exists to freeze a site.
- Links: [entries.md](entries.md#edge-cases-and-quirks) (item 12), [sites.md](sites.md#enforcement-of-locks-on-reads)

**A29. How are GHG features switched on per organization in v1?**
- Now: a per-org feature matrix with plan presets (basic, pro, premium, enterprise); pro and premium are identical except limits; "locked" beats a deeper "hidden"; features not explicitly enabled are hidden.
- Options: (a) keep the full matrix and plans; (b) v1 toggles only Scope 1, Scope 2, Scope 3 DEFRA, Scope 3 GHG Protocol, maker-checker and reports, plus site and user limits; plans come later.
- Recommend: (b), because most of the matrix is for OUT modules.
- Links: [organizations.md](organizations.md#feature-matrix-and-plan-presets), [organizations.md](organizations.md#edge-cases-and-quirks) (item 4), [permissions.md](permissions.md#edge-cases-and-quirks) (item 6), [calculation.md](calculation.md#open-questions) (OQ5)

**A30. Which client roles exist and what may each do in GHG?**
- Now: org_admin, owner and manager are created; `user`, `viewer`, `site_contributor` and `auditor` appear in labels or checks but no path creates them; entry write routes check no role at all.
- Options: (a) keep three roles, no role checks on writes; (b) a closed list checked on the server, for example org admin (all, approves), contributor (enter data on assigned sites), viewer (read only).
- Recommend: (b), and name the roles, because agents need a role-by-action matrix to enforce.
- Links: [permissions.md](permissions.md#open-questions) (OQ2), [permissions.md](permissions.md#edge-cases-and-quirks) (item 7), [entries.md](entries.md#open-questions) (OQ3), [auth-and-permissions.md](_platform/auth-and-permissions.md#open-questions) (OQ1)

**A31. Intensity calculation details (only if A3 = in).**
- Now: the "water" metric divides Q6 emissions but labels them m³; fuel calorific overrides from different sites collide; revenue is stored in millions while the unit reads "tCO₂e/INR"; create and update have no role check; the site query has no org filter; whether energy includes Q2, Q5 and Q19 is unclear.
- Options: (a) keep; (b) water metric from a volume (or drop it), overrides per site, revenue unit stated as millions of the chosen currency, org admin only, org filter, and a stated energy list.
- Recommend: (b), because each item changes a published ratio. Name the energy questions.
- Links: [intensity.md](intensity.md#edge-cases-and-quirks) (E1, E3, E11, E13, E15), [intensity.md](intensity.md#open-questions) (OQ1, OQ2, OQ4)

### Security: confirm "don't carry over"

Each item below is a finding the new platform must not reproduce. The answer needed is "confirmed", or a reason to differ.

**A32. Files need a session, an org match and site access.** Now: `/file/*` and `/attachments/*` sign a storage link for any guessed key with no session (S1, Critical); the document viewer skips the feature check; download errors return raw text (S23). Recommend: every file read goes through an authorized endpoint with short-lived links and generic errors. Links: [security-findings.md](security-findings.md) (S1, S23), [files.md](files.md#edge-cases-and-quirks) (item 1), [files.md](files.md#open-questions) (OQ1), [files-and-storage.md](_platform/files-and-storage.md#open-questions) (OQ4)

**A33. One staff authority model, no raw `admin` role.** Now: raw stored role `admin` drops org filters and feature checks (S12); a client manager can create a user with role `admin` (S7); any staff context passes Super Admin-only gates (S13); staff are recognised by "growlity" in the email; staff can change any user's password across orgs (S15); client user, site and org routes deny only four role names. Recommend: staff permissions only from the staff permission model, Super Admin checked at the gate, client roles from a server-side list (A30). Links: [security-findings.md](security-findings.md) (S7, S12, S13, S15), [multi-tenancy.md](_platform/multi-tenancy.md#edge-cases-and-quirks) (item 3), [tenant-enforcement.md](_platform/tenant-enforcement.md#edge-cases-and-quirks), [permissions.md](permissions.md#edge-cases-and-quirks) (items 1, 3), [sites.md](sites.md#edge-cases-and-quirks) (item 1), [accounts.md](accounts.md#edge-cases-and-quirks) (item 1), [auth-and-permissions.md](_platform/auth-and-permissions.md#open-questions) (OQ2, OQ6), [multi-tenancy.md](_platform/multi-tenancy.md#open-questions) (OQ3), [tenant-enforcement.md](_platform/tenant-enforcement.md#open-questions) (OQ8)

**A34. Tenancy and site scope enforced by the database.** Now: org filters are repeated by hand in 401 handlers (S11); writes by id carry no org condition (S29); site assignment is not checked on revision history, the GHG dashboard and summary pages (S30). Recommend: Postgres row-level security on every org table plus a site-assignment check on every site-scoped read. Links: [security-findings.md](security-findings.md) (S11, S29, S30), [multi-tenancy.md](_platform/multi-tenancy.md#open-questions) (OQ4, OQ5, OQ6), [entries.md](entries.md#edge-cases-and-quirks) (item 14)

**A35. User administration pages.** Now: `/users` lists users of any org from a query value (S4); the org user list builds SQL by string concatenation (S6). Recommend: org from the session only, parameterised queries. Links: [security-findings.md](security-findings.md) (S4, S6), [permissions.md](permissions.md#open-questions) (OQ3), [tenant-enforcement.md](_platform/tenant-enforcement.md#open-questions) (OQ5)

**A36. Factor and form writes need a write permission.** Now: `emission_factors.view` and `question_builder.view` gate every write, including import and clone (S14); the question-structure route builds a file path from input (S31). Recommend: separate view and edit permissions; no file paths from input. Links: [security-findings.md](security-findings.md) (S14, S31), [factors.md](factors.md#edge-cases-and-quirks) (item 1), [auth-and-permissions.md](_platform/auth-and-permissions.md#edge-cases-and-quirks) (item 7), [question-builder.md](question-builder.md#edge-cases-and-quirks) (item 1)

**A37. Secrets and scheduled jobs.** Now: cleanup crons run unauthenticated when `CRON_SECRET` is unset (S8, S32); the site-token signing key falls back to a literal in source (S18); a service-account key file is tracked in git (S10). Recommend: jobs refuse to run without a configured secret, no in-source fallback keys, rotate the tracked key. Links: [security-findings.md](security-findings.md) (S8, S10, S18, S32), [tenant-enforcement.md](_platform/tenant-enforcement.md#open-questions) (OQ6)

**A38. Sessions and sign-in.** Now: the session status check answers "active" on any error (S33); expiry and deactivation are only noticed by a 10-second poll; there is no sign-in throttling, lockout or MFA, and sessions survive a password change (S26); passwords are emailed in clear and the mail body is logged (S21). Recommend: check session, active flag and org expiry on every request, fail closed, throttle sign-in, revoke sessions on password change, send set-password links instead of passwords, and never log mail bodies. MFA is a separate yes/no. Links: [security-findings.md](security-findings.md) (S21, S26, S33), [accounts.md](accounts.md#edge-cases-and-quirks) (items 3, 4, 7), [accounts.md](accounts.md#open-questions) (OQ4), [notifications.md](notifications.md#edge-cases-and-quirks) (item 7), [auth-and-permissions.md](_platform/auth-and-permissions.md#edge-cases-and-quirks) (item 2)

**A39. Routes with no session check.** Now: `/api/countries`, `/api/states` and `/api/organization/image` (S25), `/api/download-template` and `/form/[id]`, and test routes (S24) check no session. Recommend: everything behind sign-in except the sign-in and reset pages; test routes not rebuilt. Links: [security-findings.md](security-findings.md) (S24, S25), [organizations.md](organizations.md#edge-cases-and-quirks) (item 5), [entries.md](entries.md#open-questions) (OQ4)

**A40. Dashboard export (only if A5 = in).** Now: session cookies are forwarded to a headless browser whose origin can come from the request host (S22); export status is readable by anyone in the org who has the job id (S28); the target can be any dashboard path. Recommend: render server-side from data, no cookie forwarding, job owned by the requester. Links: [security-findings.md](security-findings.md) (S22, S28), [reports.md](reports.md#edge-cases-and-quirks) (item 4), [dashboard.md](dashboard.md#edge-cases-and-quirks) (item 6)

**A41. Impersonation is read-only on the server.** Now: impersonated sessions skip the inactive, deleted-org, expiry, site-assignment and site-limit checks; read-only is enforced on API paths, but server actions were not traced. Recommend: keep support access, enforce read-only in the write layer for every write, audit every impersonated read session. Links: [multi-tenancy.md](_platform/multi-tenancy.md#edge-cases-and-quirks) (item 2), [approvals.md](approvals.md#open-questions) (OQ3)

**A42. Audit log redaction.** Now: redaction matches exact keys only, so `accessToken`, `new_password` and `api_secret` are stored in full, and emails sit unmasked in `actor_email` and the summary. Recommend: redact by pattern before writing; decide whether emails are masked. Links: [audit.md](audit.md#edge-cases-and-quirks) (item 1), [audit.md](audit.md#open-questions) (OQ3)

---

## B. Before launch

**B1. Which clock defines "this month" and month boundaries?** Now: the future-date check uses server time, the page check Asia/Kolkata, login logs UTC, audit filters IST, and the report window converts dates in server local time. Options: keep mixed / one org time zone for every period test. Recommend: the org's time zone (default Asia/Kolkata), because months are the unit of every total. Links: [entries.md](entries.md#edge-cases-and-quirks) (item 6), [audit.md](audit.md#edge-cases-and-quirks) (item 6), [intensity.md](intensity.md#edge-cases-and-quirks) (E22), [calculation.md](calculation.md#reports-and-exports), [notifications.md](notifications.md#open-questions) (OQ3)

**B2. Is a zero quantity allowed?** Now: zero passes and stores 0 everywhere except Q14 (hotel stay), which rejects it. Options: keep / allow zero everywhere / reject zero everywhere. Recommend: allow everywhere, because a real month can have zero use. Links: [calculation.md](calculation.md#edge-cases-and-quirks)

**B3. Bulk import: per-row date checks and atomicity.** Now: rows with their own month or year are not date-checked; an upload commits in batches of 50. Options: keep / check every row and commit the whole upload or nothing. Recommend: check every row and commit all or nothing, with a per-row error report. Links: [calculation.md](calculation.md#edge-cases-and-quirks), [entries.md](entries.md#edge-cases-and-quirks) (items 7, 24)

**B4. One feature rule for deleting entries.** Now: single delete checks the entry's own feature; bulk delete also requires the Scope 3 DEFRA feature for Q4 and the Scope 2 feature for Q17. Options: keep / the entry's own feature for both. Recommend: the entry's own feature, with Q17 following Q4 (A19). Links: [entries.md](entries.md#edge-cases-and-quirks) (item 11)

**B5. Skipping a question.** Now: skip writes no audit row, succeeds when any row exists, and counts as attempted in the progress bar but not as filled. Options: keep / audited, counts as complete for progress. Recommend: audited and counted as complete. Links: [entries.md](entries.md#edge-cases-and-quirks) (item 13)

**B6. GHG Protocol category labels on DEFRA forms.** Now: Q forms carry category numbers that don't match the GHG Protocol (Q10 "Category 5" and others). Options: keep / correct mapping (or drop the labels). Recommend: the correct Q-to-category mapping, because the deck may show it. Links: [calculation.md](calculation.md#edge-cases-and-quirks)

**B7. Month stored as a name.** Now: an entry month can be stored as "march", and filters accept month names for these legacy rows. Options: keep accepting / normalise to 1–12 in migration. Recommend: normalise. Links: [entries.md](entries.md#edge-cases-and-quirks) (item 5), [approvals.md](approvals.md#edge-cases-and-quirks)

**B8. Factor admin tooling details.** Now: the year list stops at the current year; import accepts unknown context, unit and source keys; the template uses the schema for a new year; the 10% variance warning is a client constant; nobody approves factor changes although the copy says "Regulatory Guard". Options: keep / allow next year; reject unknown keys; template from inherited rows; variance threshold configurable; factor changes need a second person. Recommend: allow next year and reject unknown keys; keep the 10% warning; decide whether factor changes need a second approver. Links: [factors.md](factors.md#edge-cases-and-quirks) (items 3, 8, 9), [factors.md](factors.md#open-questions) (OQ10, OQ11)

**B9. Golden data export.** Now: live factors, CEA rows, `questions` rows, form versions, calorific overrides and `units_json` exist only in the database. Options: export once before build / export at cut-over. Recommend: export now into `D:\esgtech-rebuild-golden` and again at cut-over. Links: [entries.md](entries.md#open-questions) (OQ1), [factors.md](factors.md#open-questions) (OQ4), [calculation.md](calculation.md#open-questions) (OQ4), [question-builder.md](question-builder.md#open-questions) (OQ10)

**B10. Upload limits.** Now: the file is uploaded before validation (orphans); the 5 MB limit is client-only; GHG and ESG accept different types; link expiry is 300 s in one place and 3600 s in another. Options: keep / validate first, server-side size and type list, one expiry. Recommend: validate first, 10 MB, PDF, images and Office files, 5-minute links; confirm the numbers. Links: [entries.md](entries.md#edge-cases-and-quirks) (item 8), [files.md](files.md#edge-cases-and-quirks) (items 2, 4), [files.md](files.md#open-questions) (OQ5), [files-and-storage.md](_platform/files-and-storage.md#open-questions) (OQ1)

**B11. Do staff browse GHG entry attachments?** Now: the admin attachment browser can't show GHG entry attachments. Options: add / leave out. Recommend: leave out of v1. Links: [files.md](files.md#open-questions) (OQ2)

**B12. Dashboard period details.** Now: a baseline in the URL is honoured on a custom period with no future-month check; FY charts don't always span 12 months; the default period ignores the org's measurement year; two Scope 3 categories whose names normalise to the same text overwrite each other. Options: keep / no baseline on custom, 12-month FY charts, default from measurement year, flag name clashes. Recommend: all four fixes. Links: [dashboard.md](dashboard.md#edge-cases-and-quirks) (item 5), [dashboard.md](dashboard.md#open-questions) (OQ5, OQ6, OQ7)

**B13. Report branding and language.** Now: report footers and deck carry fixed Growlity branding and a hard-coded 2026 copyright; the deck is English-only while Word is translated. Options: keep / org's name and logo with a "prepared with ESGtech.ai" line, same languages as the UI. Recommend: org branding, copyright year from the report date. Links: [reports.md](reports.md#edge-cases-and-quirks) (items 1, 2), [reports.md](reports.md#open-questions) (OQ8)

**B14. Tell makers when their entry is decided?** Now: no notification on approve or reject; requesters of access are not told either. Options: keep / in-app notification (and optional email) to the maker. Recommend: in-app notification with the comment. Links: [approvals.md](approvals.md#edge-cases-and-quirks), [permissions.md](permissions.md#edge-cases-and-quirks) (item 8)

**B15. Notification operations.** Now: no retention or cap; a failed notification insert aborts the whole request; mail delivery failures reach callers inconsistently; the user inbox can include admin rows; titles are stored in English and translated by exact text match. Options: keep / retention (for example 180 days), notification failures never block the business write, store a message key plus parameters. Recommend: all three fixes; state the retention period. Links: [notifications.md](notifications.md#edge-cases-and-quirks) (items 3, 4, 5, 6, 8)

**B16. Audit retention and access.** Now: 3 financial years kept hot, archiving is a manual script, nothing deletes archives; rate limits live in process memory; the org detail view returns user agent and request id; before/after payloads differ per module. Options: keep / scheduled archiving, stated retention, shared rate limiting, one payload shape. Recommend: scheduled archive, retention set by contract (state it), one payload shape for GHG writes. Links: [audit.md](audit.md#edge-cases-and-quirks) (items 2, 3, 7), [audit.md](audit.md#open-questions) (OQ1, OQ5, OQ9)

**B17. Site limits and site screens.** Now: lowering a site limit below the live count blocks the whole org until the org admin locks sites; a staff lock can bring an org under its limit while org-admin locks are limited; completion percent divides by every question of the scope regardless of org settings; any assigned user can change facility area without an audit row (and the edit dialog wipes it). Options: keep / warn instead of block, completion over enabled questions only, area changes org-admin only and audited. Recommend: the fixes. Links: [sites.md](sites.md#edge-cases-and-quirks) (items 2, 3, 5, 7), [sites.md](sites.md#open-questions) (OQ7), [organizations.md](organizations.md#open-questions) (OQ3)

**B18. Organization record details.** Now: `expiry_date` is required, so the 90/365-day default is unreachable; deleted orgs can't be restored; `org_code` uniqueness is not enforced. Options: keep / optional expiry with plan default, restore within a grace period, unique `org_code`. Recommend: keep expiry required, add a unique `org_code`, restore by staff only. Links: [organizations.md](organizations.md#edge-cases-and-quirks) (item 1), [organizations.md](organizations.md#open-questions) (OQ7, OQ8)

**B19. Account migration and user creation.** Now: legacy users may hold SHA-256 or bcrypt hashes in two places that can drift; new staff get an emailed password with no forced change; adding an org user with an existing email reports success without creating anything; a user with an admin role id is treated as staff on `/login`. Options: keep / one password store, legacy hashes upgraded on sign-in or reset, set-password link on create, 409 for an existing email. Recommend: the fixes. Links: [accounts.md](accounts.md#open-questions) (OQ1, OQ2), [permissions.md](permissions.md#open-questions) (OQ5), [permissions.md](permissions.md#edge-cases-and-quirks) (item 4), [accounts.md](accounts.md#edge-cases-and-quirks) (item 1)

**B20. Data migration integrity.** Now: `questions` names and titles are JSON per locale after a 2026 migration but may still be plain text in production; many foreign keys are only inferred from names. Options: migrate as found / check and repair before migrating. Recommend: run integrity checks on the golden export and repair before cut-over. Links: [data-model.md](_platform/data-model.md#open-questions) (OQ2, OQ5), [json-shapes.md](_platform/json-shapes.md#open-questions) (OQ8)

**B21. Translation details (only if A2 includes more than English).** Now: fallback to English differs per content type; server messages are English only; the locale is not saved on the user; where Q1–Q19 labels are seeded is unknown; admin-edited labels are translated separately. Options: keep / English fallback everywhere, server messages translated, locale on the user, reviewed label files. Recommend: the fixes. Links: [translations.md](translations.md#edge-cases-and-quirks) (items 1, 2), [translations.md](translations.md#open-questions) (OQ2, OQ5), [question-builder.md](question-builder.md#open-questions) (OQ6)

**B22. Intensity screen details (only if A3 = in).** Now: the default year is the calendar year even for FY orgs; org ratios use the org row, not the sum of sites; USD and "Unit" are saved silently; small ratios show as 0.00; site area isn't read from the site; site dashboard gating and API parameters are unclear. Options: keep / fix each. Recommend: default to the FY in progress, show significant digits, read `sites.facility_area_sqm`. Links: [intensity.md](intensity.md#edge-cases-and-quirks) (E7, E8, E10, E16), [intensity.md](intensity.md#open-questions) (OQ3, OQ5, OQ7)

**B23. Staff change request details (only if A6 = in).** Now: a second request on the same record is refused, but what the caller then sees was not traced; Super Admin is enforced inside the decision, not at the gate. Options: keep / one open request per record with a clear message, Super Admin at the gate. Recommend: the fixes. Links: [organizations.md](organizations.md#open-questions) (OQ5), [auth-and-permissions.md](_platform/auth-and-permissions.md#open-questions) (OQ3)

**B24. Question builder details (only if A1 = in).** Now: renaming or deleting an option ignores saved entries; clone overwrites the target year without warning and accepts NaN multipliers; `isActive` is ignored; one context can hold several year keys; nothing creates new `formdefinitions` rows. Options: keep / block renames used by entries, confirm before overwrite, validate multipliers, honour `isActive`. Recommend: the fixes. Links: [question-builder.md](question-builder.md#edge-cases-and-quirks) (items 5, 7, 8, 9), [question-builder.md](question-builder.md#open-questions) (OQ1, OQ5, OQ8, OQ9)

**B25. Verify C1–C15 field lists.** Now: per-category fields, units and examples were not checked against the catalog. Options: verify before build / build from the catalog and test against golden data. Recommend: verify before build. Links: [entries.md](entries.md#open-questions) (OQ7)

---

## C. Can wait

1. Profile-menu "Stop Impersonating" leaves session storage behind. [accounts.md](accounts.md#edge-cases-and-quirks)
2. The no-sites page ignores feature state when redirecting. [accounts.md](accounts.md#edge-cases-and-quirks)
3. Name change writes twice. [accounts.md](accounts.md#edge-cases-and-quirks)
4. Unused `userDetail` lookup. [accounts.md](accounts.md#edge-cases-and-quirks)
5. `banned` and `banExpires` columns unused. [accounts.md](accounts.md#open-questions)
6. Non-English copy not transcribed (auth, GHG approval, report labels). [accounts.md](accounts.md#open-questions), [approvals.md](approvals.md#open-questions), [reports.md](reports.md#open-questions)
7. GHG decision has no snapshot rebuild; GHG reads are not cached. [approvals.md](approvals.md#edge-cases-and-quirks)
8. GHG queue year capped at current year. [approvals.md](approvals.md#edge-cases-and-quirks)
9. GHG approval toast text differs from the API text. [approvals.md](approvals.md#edge-cases-and-quirks)
10. Unknown site: 404 in GHG queue, empty list in ESG. [approvals.md](approvals.md#edge-cases-and-quirks)
11. Admin notification list and read-time behaviour. [approvals.md](approvals.md#open-questions), [notifications.md](_platform/notifications.md#edge-cases-and-quirks)
12. `src/lib/redis.ts` and analytics services not traced. [calculation.md](calculation.md#open-questions)
13. Two URL parameter vocabularies for the dashboard. [dashboard.md](dashboard.md#edge-cases-and-quirks)
14. Report cleanup schedule (closed). [dashboard.md](dashboard.md#open-questions)
15. Revision list hides history of deleted entries. [entries.md](entries.md#edge-cases-and-quirks)
16. Legacy v1 delete, skip and stub download routes: don't rebuild. [entries.md](entries.md#edge-cases-and-quirks)
17. Methodology page lacks the feature check (FIX already). [entries.md](entries.md#open-questions)
18. Default HTTP status of error responses. [entries.md](entries.md#open-questions), [factors.md](factors.md#open-questions), [reports.md](reports.md#open-questions), [audit.md](audit.md#open-questions)
19. Dev factor reset script truncates the table. [factors.md](factors.md#edge-cases-and-quirks)
20. The 50 manual factor tools. [factors.md](factors.md#open-questions)
21. Unused `other` factor type. [factors.md](factors.md#open-questions)
22. Document API doesn't normalise keys. [files.md](files.md#edge-cases-and-quirks)
23. `/attachments/*` redirect may 404. [files.md](files.md#open-questions)
24. Caller of PDF text extraction unknown. [files.md](files.md#open-questions)
25. Which screens link the download routes; `entries` vs `esg_entries` query. [files.md](files.md#open-questions)
26. Temp cleanup ignores continuation tokens. [files-and-storage.md](_platform/files-and-storage.md#open-questions)
27. Notification page type filter unused; no "mark all read". [notifications.md](notifications.md#edge-cases-and-quirks)
28. Per-user notification preferences, unlisted mail subjects, admin inbox org name. [notifications.md](notifications.md#open-questions)
29. Org create mail sends the role; legacy `access` column; org forms not traced. [organizations.md](organizations.md#edge-cases-and-quirks), [organizations.md](organizations.md#open-questions)
30. Staff search needs manage while the page needs view. [permissions.md](permissions.md#edge-cases-and-quirks)
31. Permission table column types, dashboard item table, approvals page coverage, form client validation. [permissions.md](permissions.md#open-questions)
32. Per-route permission matrix inside large modules. [auth-and-permissions.md](_platform/auth-and-permissions.md#open-questions)
33. Question builder: start without a version, changelog and created time, audit object id, visual editor's first source, cache key, dead question-structure route. [question-builder.md](question-builder.md#edge-cases-and-quirks), [question-builder.md](question-builder.md#open-questions)
34. Report date parsing differs between routes; client-ready PDF deadline; unused `/api/report/export`; other workbook writers; empty-state copy. [reports.md](reports.md#edge-cases-and-quirks), [reports.md](reports.md#open-questions)
35. Sites: inline rollup rebuild after delete, unused site routes, `canLock` props, closed questions, `board_members` column. [sites.md](sites.md#edge-cases-and-quirks), [sites.md](sites.md#open-questions)
36. Translations: `zh` mapping, `ENABLE_I18N_V2`, label source order, key collisions, glossary id. [translations.md](translations.md#edge-cases-and-quirks), [translations.md](translations.md#open-questions)
37. Audit: 100-row group expand, archived filter options, label catalog, read-time redaction history, IP lookup provider, detail drawer, dashboard recent lists. [audit.md](audit.md#edge-cases-and-quirks), [audit.md](audit.md#open-questions)
38. Data model: committed types behind migrations, JSON shapes owned by modules, apparently unused tables, two translation table generations, short table names. [data-model.md](_platform/data-model.md#open-questions)
39. Slug resolver mappings and clone-dialog labels. [glossary.md](_platform/glossary.md#open-questions)
40. Login logger writes `""` into a JSON column; stale `entries.form_payload` name. [json-shapes.md](_platform/json-shapes.md#open-questions)
41. Current-code reachability questions the new platform won't reproduce: test-schema route, unreviewed handlers, server action reachability, `sql_mode`, unread session helpers. [multi-tenancy.md](_platform/multi-tenancy.md#open-questions), [tenant-enforcement.md](_platform/tenant-enforcement.md#open-questions)

If A3 = in, two intensity items also wait: waste of 0 treated as "no data" (E5) and case-sensitive title matching (E17). [intensity.md](intensity.md#edge-cases-and-quirks)

---

## Left out

### Items inside IN and BOUNDARY specs that concern OUT features (45)

| Spec | Count | About |
|---|---|---|
| _platform/auth-and-permissions | 8 | KPI roles and report page, decarbonisation route map, supplier portal |
| permissions | 4 | KPI access, plan rules for translation and suppliers |
| translations | 4 | materiality, decarbonisation levers, KPI message files |
| _platform/data-model | 4 | decarbonisation and KPI migrations, BRSR snapshots |
| _platform/json-shapes | 4 | materiality, ESG values, supplier answers, KPI tables |
| approvals | 3 | ESG queue, ESG snapshots, KPI governance |
| _platform/files-and-storage | 3 | ESG references, AI knowledge files, help request |
| organizations | 2 | KPI plan access, ESG snapshots on maker-checker switch |
| reports | 2 | KPI and decarbonisation cards, ESG Word retention |
| sites | 2 | ESG snapshots and aggregations on unlock or delete |
| audit | 2 | materiality activity, KPI saves |
| accounts, calculation, files, intensity, _platform/notifications, _platform/multi-tenancy, _platform/tenant-enforcement | 1 each (7) | supplier sign-in, ESG snapshot approval filter, ESG score lookups, BRSR row choice, supplier notifications, help route, developer routes |

### OUT modules (191 register items)

| Module | Items |
|---|---|
| assistant | 21 |
| brsr | 21 |
| esg | 20 |
| decarbonisation | 18 |
| materiality | 18 |
| sync | 17 |
| resources | 16 |
| score | 15 |
| kpi | 14 |
| suppliers | 14 |
| operations | 7 |
| _platform/ai-features | 7 |
| remove | 3 |

Security findings left out with their modules: S2, S9, S19 (developer tools), S3 (help requests), S5 (ESG data), S16, S17, S27 (assistant), S20 (BRSR upload).
