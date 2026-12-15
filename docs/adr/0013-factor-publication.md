# 0013 Factor publication

- Status: accepted
- Date: 2026-12-15
- Decided by: the owner, during M3
- Overrides: factors.md "Actors and permissions" (one `emission_factors.view` key gates every write; writes take effect at once, with no approval) and Operations 3–6 (inline edit of live factors, template download and bulk import, clone a year). Nothing else in factors.md changes.

## Context

Today a staff member with `emission_factors.view` edits, imports or clones factors, and the change is live immediately. The import screen calls itself a "Regulatory Guard", but nobody approves anything (factors.md, open question 11; v1-ghg-decisions A36, B8). The new storage (proposal `question-and-factor-data.md`, sections 5.2 and 5.4) publishes factors as whole year sets, so a change needs a draft, a review and a publish step. The build plan's default for proposal section 7 is that only platform staff approve a factor set.

## Decision

- **Year sets are published whole.** A change to factors or choice lists starts as a draft of one (method, question, year): a copy of the last published set, with an optional multiplier rounded to 8 decimals (today's clone rule). Staff edit values and source names in the draft or import a DESNZ flat-file workbook into it. A published set never changes; a correction is a new revision of the same year, and publishing it supersedes the previous one.
- **Two new staff grants.** `emission_factors.manage` (start, edit, import into and discard drafts; CEA rows) and `emission_factors.approve` (approve and publish). New Admins get both by default, as they get `emission_factors.view` today; Super Admin holds every grant. `emission_factors.view` stays read-only.
- **The maker can't approve.** The person who made a draft can't approve it, so one staff member alone can never publish a set. An AI agent may prepare a draft only as a dry run, as with every write.
- **CEA rows stay immediate.** Creating, editing or deactivating a CEA financial-year row takes effect at once, as today, with the spec's FIX items applied (overlap rejected, values and months validated: factors.md, edge cases 12–15).
- **Entries keep their factor.** Publishing never changes a saved entry (the stored snapshot wins on update, factors.md "Historical freeze"). The screen copy says so, instead of today's "instantly update all calculations".

## Consequences

- The permission matrix and its tests gain the two grants (M3b).
- The old template download, bulk import, clone and inline edit of live rows are not rebuilt; drafts, workbook import and the diff replace them.
- Year sets are stored already merged, so C1 no longer reads another question's rows live (today's `emissionFactorSource`). A new C1 draft starts from that question's published set, so the two can't drift apart unnoticed.
