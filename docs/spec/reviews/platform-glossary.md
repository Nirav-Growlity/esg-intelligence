# Review: _platform/glossary.md

Method: not random. The glossary had about 10 claim groups, so every cited claim was split into sub-claims and the first 16 distinct details were verified in D:/esgtech-main-dev, in document order, then cross-checked against the 2026 form configs, `src/config.tsx` and the totals models. No seed was used. Compared against `inventory.md` and `calculation.md`.

|#|Claim (old glossary)|Citation|Verdict|
|---|---|---|---|
|1|Q1 is Stationary Combustion, Scope 1|src/utils/ghg-slug-resolver.ts:16, src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q1.json:5|Confirmed|
|2|Q3 is "Process & Fugitive Emissions"|src/utils/ghg-slug-resolver.ts:18|Wrong as a form name: the form title is "Fugitive Emissions" (src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q3.json:5). The resolver text is a route label. Fixed|
|3|Q4 is Purchased Electricity|src/utils/ghg-slug-resolver.ts:19|Incomplete: form title is "Imported Electricity" (Q4.json:5); "Purchased Electricity" is the totals label (src/models/entries-models/get.ts:225). Fixed|
|4|Q5 is Purchased Steam, Heat & Cooling|src/utils/ghg-slug-resolver.ts:20|Wrong as a form name: form title is "Imported Energy" (Q5.json:5). Fixed|
|5|Q6 is Purchased Goods & Services, Q7 is Capital Goods|src/utils/ghg-slug-resolver.ts:21, :22|Wrong: totals, factor dialog and decarbonisation catalogue call them Water Supply and Water Treatment (src/models/entries-models/get.ts:233, :234, src/models/decarbonisation-models/action-catalog.ts:290, :291). Config files carry no title. Fixed, open question added|
|6|Q9 is Upstream Transportation & Distribution|src/utils/ghg-slug-resolver.ts:24|Wrong as a form name: form is "Waste Disposal" (Q9.json:5). Fixed|
|7|Q10 is Waste Generated in Operations|src/utils/ghg-slug-resolver.ts:25|Wrong as a form name: form is "Business Travel (Air)" (Q10.json:5). Fixed|
|8|Q11 Business Travel, Q12 Employee Commuting|src/utils/ghg-slug-resolver.ts:26, :27|Wrong as form names: Q11 is Sea, Q12 is Land (Q11.json:5, Q12.json:5). Factor dialog uses a third naming (src/components/admin/CloneEfModal.tsx:27, :28). Fixed|
|9|Q13 is Upstream Transportation of Goods|src/utils/ghg-slug-resolver.ts:28|Incomplete: form title "Freighting Goods" (Q13.json:5), totals "Upstream Activities" (get.ts:240). Fixed|
|10|Q14 to Q16 are Downstream T&D, Processing, Use of Sold Products|src/utils/ghg-slug-resolver.ts:29, :30, :31|Wrong as form names: Hotel Stay, Food Consumption, Employee Commute (Q14.json:5, Q15.json:5, Q16.json:5). Fixed|
|11|Q17 is End-of-Life, Scope 3|src/utils/ghg-slug-resolver.ts:32|Wrong: form is Transmission & Distribution Loss, config scope 2 (Q17.json:3, :5), totals group it under Scope 3 (DEFRA) (get.ts:244). Fixed, open question added|
|12|Q19 is Scope 2; tracked separately from Q4 and Q5 in the annual breakdown|src/utils/ghg-slug-resolver.ts:34, src/models/entries-models/get.ts:614|Confirmed, incomplete: Q19 is also excluded from GHG totals (get.ts:310, :322). Fixed|
|13|C1 to C15 names and slugs|src/utils/ghg-slug-resolver.ts:39-53|Confirmed. Missing: methodology lists (:58-72), lesor spelling and slug gaps (:149-171). Added|
|14|Financial year label "does not establish the first month"|src/utils/format-year.ts:49|Wrong: FY is April to March (format-year.ts:36, :83, src/utils/questions-response/cea-fy-utils.tsx:5, :21). Label example 2031-32 is the plain string (:48). Rewritten with all label forms|
|15|CEA handled specially for country_india, separate start and end validity|src/utils/questions-response/emission-factor-utils.tsx:38, src/models/exceptional-emission-factors/create.ts:70|Confirmed, incomplete: entry path uses a JSON FY table, not the DB rows (cea-fy-utils.tsx:43, emission-factor-utils.tsx:37-53); end month and year are optional (create.ts:72). Fixed|
|16|Context key schema comment and BRSR principle labels|src/db/db-types.ts:1130, :1137, src/data/brsr-metrics.ts:945-953|Confirmed (comment says dot-joined, example uses underscores; nine labels match)|

## Corrections applied

- Rebuilt the Q table around the form title, with other names and the route label as separate columns. Route labels were previously presented as the activity, which was wrong for Q3 to Q18 except Q1, Q2, Q8, Q13 and Q19.
- Added the four code vocabularies (Q, C, form `category` string, route slug) and their traps.
- Added C-series methodology values, legacy slug redirects, fallback rules and the site-token and dashboard route facts.
- Replaced the financial-year note with the April to March rule, all label forms, month-to-FY conversion, reporting types CY, FY and CUSTOM and their query windows.
- Added measurement, scope-grouping (DEFRA vs GHG Protocol), avoided-emission, approval and platform vocabulary (roles, site types, tiers, ESG statuses).
- Open questions extended from one to six.

## Residual gaps

- Q6 to Q8 titles and scope live in the `questions` table, which is not in the repository.
- Navigation use of the Q6 to Q18 slugs was not traced.
- ESG maturity label thresholds not covered here.
- BRSR expansion and the CEA acronym are not spelled out in the source files read.

## main-dev update (d4a35ffd2)

Source now `D:/esgtech-maindev`. Drift list: 3 of 17 cited files.

Re-verified: `CloneEfModal.tsx` question labels (`:16`, `:24-32`) unchanged; edits start at `:109`. `action-supplemental-evidence.server.ts` FY month rule now `:278-279`, plus a legacy-packet branch at `:292-293`. `db-types.ts`: the old citations pointed at a locally regenerated file whose lines held unrelated columns, so they were re-pointed to the main-dev tables.

Changed: reporting-year-type columns now `:458`, `:885`, `:995`, `:1114`; approval status now `:843`, `:953`, `:1245`. `kpi_historical_actuals` is migrated into `kpi_custom_values` (no default) and has no code readers.

Removed or added: nothing else.

Gaps: `kpi_custom_values` is not in `db-types.ts`, so its column type is cited from the migration only.
