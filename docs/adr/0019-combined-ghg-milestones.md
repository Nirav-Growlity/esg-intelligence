# 0019 Combined GHG milestones M5 to M7

- Status: accepted
- Date: 2026-12-16
- Decided by: the owner, after M4

## Context

The owner asked to build M5 (GHG Protocol C1 to C15), M6 (approvals) and M7 (dashboard and totals) together. Bridge task B2, the C1 to C15 replay, has not run, and the golden protocol totals are wrong: `tools/reports.mjs:34` groups protocol rows by a field the rows don't have, so every category falls into one key.

## Decisions

1. **Storage.** C1 to C15 rows live in `ghg_entry` beside Q1 to Q19 with scope `3-ghg` (today they have their own table, `ghg_protocol_entries`). Every read and total splits the two by code family (`Q*` or `C*`), never by scope. Audit rows and revisions keep today's object type `ghg_protocol_entries` for C rows, and the approval decision keeps accepting `sourceTable`. M11 maps each old (table, id) to the new id. A C row stores `info.emissions` as the JavaScript text and the `emission` column as that text rounded half up to 10 decimals, as today.
2. **Order.** M5 and M7 are built before B2 runs; their sign-off waits for B2. M6 can be signed off on its own. Each milestone keeps its own sign-off; the three share one commit, because their changes meet in the same files and the generated API client.
3. **B2 terms.** Read-only database access for orgs 2, 197 and 241; C1 to C15 field names and option codes left unhashed; output in a separate `protocol-run-*` folder so M4's 26,389-row check stays fixed; `reports.mjs` fixed and the totals run again; a synthetic corpus from today's calculator. The corpus holds no client data and may be committed as a CI fixture.
4. **Site intensity.** Shown on the GHG dashboard when one site is selected, with a small screen for a site's operating figures (today these sit inside the ESG site form, outside the first release).
5. **Golden totals match** when the relative difference is at most 1e-12 or the absolute difference at most 1e-9 tCO2e.
6. **Resending an invite** (new with ADR 0010) applies directly for anyone holding `users.update`; it is never held for Super Admin.

## Consequences

- `ghg.totals.rows.counted_entries` is the one rule for what counts; approvals, the site list, the dashboard, intensity and reports use it.
- The site list moves onto the totals engine, so Q19 leaves Scope 2 there and C rows use the lowest-method rule (A9, A10).
- Site fuel calorific value overrides get storage in M7.
