# Review log: calculation.md

Reviewer: independent, not the writer. Spec reviewed: `D:/esgtech-rebuild/docs/spec/calculation.md`. Source root: `D:/esgtech-main-dev` (read only). No live requests, no secrets read.

## Selection method

Numbered 47 factual claims in the order they appear in the spec (operations first, then Q1-Q19, then C1-C15, CEA, aggregation, report/divergence claims) and drew 15 with `random.Random(20261212).sample(range(1, 48), 15)`. Drawn: 1, 6, 7, 9, 11, 15, 18, 19, 20, 24, 30, 32, 35, 41, 42. Extra checks beyond the 15 are listed afterwards.

Path shorthand used in this log only: IN = `src/app/api/assessment/v2/insert/route.ts`, UP = `src/app/api/assessment/v2/update/route.ts`, CE = `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts`, CG = `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts`. The corrected spec itself uses full paths everywhere.

## The 15 sampled claims

| # | Claim | Source read | Verdict |
|---|---|---|---|
| 1 | Code starting with `C` and length <= 3 goes to `ghg_protocol_entries`, else `entries`; bare `1`..`15` is calculated as a category | `src/app/api/assessment/v2/insert/route.ts:223-224`, `src/app/api/assessment/v2/update/route.ts:69-70`, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:839-840`, `src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:27` | Confirmed. Additional: `get.ts:27` applies the same rule to config loading. Bare numeric codes are also blocked earlier by the feature gate (`src/lib/feature-access/catalog.ts:227-233` returns null for them, so insert and update answer `Feature unavailable`). Resolves open question 2. |
| 6 | Q4 insert creates a Q17 row when `ghg.scope3.defra` is on; payload is type, unit, consumption, remark; linked by `entries_parent_id`; failure only skips Q17 | `src/app/api/assessment/v2/insert/route.ts:237-303,379-383` | Confirmed, with an omission: the Q17 payload carries no `emissionSource`, so Q17 always uses the first source key, never Q4's chosen source (`.../calculate-emission.ts:413,428-432,709`). Added. |
| 7 | `return_flight = "yes"` plus both airports creates a swapped second row with remark suffix | `src/app/api/assessment/v2/insert/route.ts:305-360` | Confirmed. Added: only the single insert route does this; `src/app/api/assessment/v2/bulk-insert/route.ts` has no return-flight code (searched `return_flight` under `src/app/api/assessment/v2`). |
| 9 | Q4 and Q17 stay in sync on update, writes in the same transaction | `src/app/api/assessment/v2/update/route.ts:274-370,408-444` | Confirmed. Omitted details added: the paired row is only written when its own payload changed (`:352-364`); the pair's calculation payload gets stored select/unit values layered over the new ones (`:337`, `:469-513`). |
| 11 | With maker-checker on, normal reads return approved rows only; direct monthly sum does not filter; example 3 vs 6 | `src/db/database.tsx:40-45`, `src/lib/maker-checker/predicate.ts:6-18`, `src/lib/maker-checker/registry.ts:5-12`, `src/lib/maker-checker/plugin.ts:31-52`, `src/models/summary-models/GetSummary.tsx:7-43` | Confirmed for the approval section. The totals matrix in the same file said `none` for approval in four rows, contradicting it. Fixed. |
| 15 | If the entry year has no factors for a context the nearest earlier year is used | `src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:72-98`, `src/app/(user)/sites/[siteId]/assessment/_form/server/emission-factor-loader.ts:33-48` | Partly wrong. DB rows are loaded only for the entry year, and the merge (`get.ts:80-83`) replaces a context wholesale, so the fallback can only act on contexts that exist solely in the static year JSON. Rewritten. |
| 18 | Q11 quantity is `no_of_passenger x travel`, `consumption` ignored | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:180-212` | Confirmed. |
| 19 | Q12 uses fuel `type` then `unit`; `passenger_km` multiplies passengers by travel; only `< 0` is checked | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:451-510` | Confirmed. Missing error text added (`Emission factor not found for fuel type: <type>`). |
| 20 | Q13 and Q18 share a handler; tonne-km units use tonnes x distance, others distance only; key from conditional dependsOn | `.../calculate-emission.ts:330-402,824-826`, `.../config/questions/2026/Q13.json:184-210`, `.../Q18.json:180-206` | Confirmed for the formula. The cited key lines (`Q13.json:111`, `Q18.json:109`) are the `class` field, not the `unit` field that builds the key. Fixed to the unit field lines. |
| 24 | Q17 throws when `consumption < 0`; key is country `type` | `.../calculate-emission.ts:404-449` | Confirmed. Added the distinct missing-factor message `Emission factor not found for country: <country>`. |
| 30 | CEA month defaults to 4 when the config is built without a month | `src/app/(user)/sites/[siteId]/assessment/_form/server/emission-factor-loader.ts:55,109` | Confirmed. |
| 32 | Scope 3 protocol total keeps the lowest non-zero method per site per month | `src/utils/ghgProtocolServerCalculator.ts:35-57,67-96`, `src/models/summary-models/GetGHGDashboardData.ts:300-337` | Confirmed. Added: methods with the same methodology name in one site-month are summed first (`:41`), missing methodology becomes `Default` (`GetGHGDashboardData.ts:283-289`), zero or negative method totals never win (`:50`). |
| 35 | Report summary drops rows with null info or emission, and protocol rows <= 0 | `src/models/report-models/GetReportSummary.tsx:68-71,143-148,386-387` | Confirmed. |
| 41 | Site custom CV overrides physical-unit energy; gross is null without a gross value | `src/utils/energyCalculator.ts:241-289`, `.../calculate-emission.ts:75-104` | Confirmed. Added the unit conversion rule: 0.0036 applies only to `litres` and `kg`; `tonnes` and `cubic_metres` use factor 1 (`energyCalculator.ts:269-270`); energy units ignore overrides (`:260-263`). |
| 42 | Q9 example: entry year 2027 with factors only for 2026 uses the 2026 factor | `src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:35-66`, glob of `.../config/questions/**/Q9.json` | Wrong example. No `2027` folder and no unversioned `Q9.json` exist, so a 2027 entry gets `Form config not found` unless a database schema exists. Example replaced. |

Result: 15 checked; 12 confirmed (1, 6, 7, 9, 11, 18, 19, 24, 30, 32, 35, 41), 1 partly wrong (15), 1 formula right but citation wrong (20), 1 wrong (42 example). All corrected in the spec.

## Additional checks (not counted)

- All 19 per-question sections: formula, key fields, error text and every worked example's arithmetic re-computed against `.../calculate-emission.ts`. All arithmetic correct. Q1 energy 43.2 and 17.64 GJ, Q4 36 GJ, Q5 2.88 GJ, Q19 18 GJ, C1 17.5, C5 2.32 and 232, C14 20,000 and 200, C15 100 and 10, AG1 13.5 vs 25.5 all re-derived.
- Q6 and Q7: config has a second unit, `million_litres` (`.../Q6.json:82-90`, `.../Q7.json:86-94`), not mentioned. Added.
- Q16: `consumption` has `min: 0` in config (`.../Q16.json:155`), so the negative example is reachable only past form validation. Clarified.
- Q19 is also excluded from totals in `src/models/entries-models/get.ts:310-322`, `src/app/api/esg-dashboard/environmental/environment/route.ts:347`, `src/models/summary-models/monthly-ghg-source.ts:123`, `src/server/docx/ghg-client-ready-docx-summary.ts:137-140`. The spec listed only dashboard and report. Added.
- Minimum rule is also used by `src/models/summary-models/GetGHGAirEmissionDashboardData.ts:193-196`, `src/app/api/esg-dashboard/environmental/environment/route.ts:396-420`, `src/models/admin-models/GetTotalDetail.tsx:53-57`, `src/models/entries-models/get.ts:343-362`, `src/app/(user)/report/TableData.tsx:48-51`, `src/app/(user)/report/SummaryFaqV2.tsx:81-85`, `src/models/decarbonisation-models/action-recommendations.ts:105-122`. Added.
- Dashboard totals include negative values (`val = parsed || 0`, only the validity flag checks `>= 0`, `src/models/summary-models/GetGHGDashboardData.ts:211-213`). Added.
- Site lock plugin hides locked-site rows (`is_deleted = 2`) from every Kysely select on `entries` and `ghg_protocol_entries` but not raw SQL (`src/lib/site-lock/plugin.ts:20-26,33-35,91`; `src/db/database.tsx:41-42`). Missing from the spec. Added.
- Update route: validation failure is not caught and surfaces as the generic `Error updating assessment` (`src/app/api/assessment/v2/update/route.ts:169,454-460`); the calculation year comes from the request body, not the stored entry (`:171-179`). Added.
- Bulk insert: citations were imprecise (e.g. `:141`, `:413`); extra gate `ghg.bulk_import` (`src/app/api/assessment/v2/bulk-insert/route.ts:76-79`), `importId` uuid check (`:55-59`), all rows validated before any write (`:203-263`). Rewritten.
- Per-question feature gate mapping (Q1-Q3 scope1, Q4-Q5 scope2, Q6-Q19 `ghg.scope3.defra`, C1-C15 `ghg.scope3.protocol`) at `src/lib/feature-access/catalog.ts:227-233`; note Q17 and Q19 gate on the Scope 3 DEFRA feature although config scope is 2. Added.
- Unknown code beginning with `C` (for example `C16`) returns 0 silently via `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:839-843` and `.../calculate-ghg-emission.ts:1038-1042`; any other unknown code throws (`calculate-emission.ts:845`). Added.
- C14 average: `Number(payload.ad_allocation_percent) || 100` turns an entered 0 into 100% (`.../calculate-ghg-emission.ts:949`). C15 investment-specific divides by the share, so a share of 0.1 multiplies by 10 (`:1016`). Added.
- `src/app/api/ghg-dashboard/route.ts:266-273` maps non-FY baselines differently from the server model (`GetGHGDashboardData.ts:454-459`). Added to D1.
- `cleanFloat` is defined in the file, not imported: 10 significant digits, NaN to 0 (`src/services/snapshot-service.ts:15-18`); DuckDB version rounds to 4 decimals (`src/services/duckdb-service.ts:25-28`). Open question closed.
- Question names seeded by `migrations/2026_10_29_upgrade_and_seed_ghg_questions_i18n.sql`: Q5 Purchased Heat and Steam (`:96-100`), Q6 Water Supply (`:102-106`), Q7 Water Treatment (`:108-112`), Q8 Purchased Goods (`:114-118`), Q13 Upstream Activities (`:144-148`), Q17 Transmission & Distribution Loss (`:168-172`), Q18 Downstream Activities (`:174-178`). Scope values are not set there, so scope stays open.

## Corrections applied to calculation.md

1. Totals matrix: approval column corrected for server dashboard, `/api/ghg-dashboard`, report summary and client-ready report; locked-site filter added; rows added for the other consumers of the minimum rule.
2. Approval section: states that default `db` carries both plugins and `workflowDb` only the lock plugin, raw SQL bypasses both, lists governed tables.
3. Operations: feature gate mapping; update validation/year behaviour; pinned inputs; bulk import rewritten; Q17 default source.
4. Factor resolution: Q19 added to the stored-factor path; year fallback rewritten.
5. Per-question: Q6, Q7, Q9, Q13, Q16, Q17, Q18, Q19 corrected or extended; error messages added; question names added.
6. Protocol: methodology string suffix, unknown `C` code, C14 and C15 edge cases with examples.
7. Aggregation: negatives, method summing, Q19 surfaces, other consumers, report-vs-dashboard differences (new D13), site lock (new D14), update input pinning (new D15).
8. Every shorthand citation (`:123`, `.../insert/route.ts`, `get.ts:`, `GetSummary.tsx:`) expanded to full relative path:line.
9. Open questions: closed 2 and 5, narrowed 1 and 8, added new ones.

## Residual gaps

Snapshot service, Redis cache and DuckDB claims (spec section "Snapshot, Redis, DuckDB") were not re-read beyond `cleanFloat`. `questions.scope` for Q6, Q7, Q8, Q17 is still only in the live database. Whether the form locks `type` and `unit` on edit (which decides how serious the update pinning is) was not traced into the UI components.

## main-dev update (d4a35ffd2)

Drift list: 12 of 66 cited files differ. `calculate-emission.ts`, `calculate-ghg-emission.ts`, `src/utils/ghgProtocolServerCalculator.ts` and the question configs are not in the list, so their citations were kept.

Re-verified against D:/esgtech-maindev:
- `src/models/summary-models/GetGHGDashboardData.ts` (+11 lines, 30 citations re-anchored by hunk: +2 from line 170, +4 from 228, +5 from 236, +9 from 437). Spot-checked: parse 213-215, Q19 skip 222, totals 223, scope 1/2 226-228, Scope 3 DEFRA 235-237, Q19 chart 265-270, protocol rule 327-328, protocol total 342, period type 199, baseline windows 451-471 and 463-468, skipped check 281. Behaviour unchanged except the new `nameClash` output.
- `src/lib/feature-access/catalog.ts` (+KPI features): question-to-feature rule moved to 236-242 (same mapping), `getEffectiveFeatureState` 225-233, Scope 3 DEFRA gate 241. `featureAccess.test.ts` basic-plan check now at 134,137.
- `src/db/db-types.ts`: `Entries` 841-868 (`emission` string at 850), `GhgProtocolEntries` 1243-1269 (`emission` decimal at 1252).
- `src/models/decarbonisation-models/target-baseline.ts`: skipped and placeholder checks now 18-29.
- `src/models/decarbonisation-models/action-source-evidence.server.ts`: CEA year-only query moved to 158-178 (still `valid_from_year <= year`, null or `>= year`, ordered by start; now only when `includeCea` is set, rows with invalid values skipped).
- `src/services/snapshot-service.ts` and `src/lib/cache/site-snapshot-cache.ts`: all snapshot, Redis and `cleanFloat` citations re-anchored. Removed `console.log` lines in the cache moved lines 91 to 90 and 121-137 to 125-126.
- `SummaryFaqV2.tsx`, `TableData.tsx`, `ScopeBreakdownTable.tsx`: class-name changes only; line numbers unchanged.

Changed or added in the spec:
1. New: `nameClash` flag and its effect (Aggregation bullet).
2. New: `isAverageField` is now whole-word, `scope_3_intensity` keeps 6 significant digits, snapshot save also writes `kpi_values` and `kpi_values_at`, empty compile deletes the stored row (Snapshot section).
3. New D16: the minimum rule and dashboard totals exist twice (`src/utils/ghgProtocolServerCalculator.ts` and `src/models/decarbonisation-models/ghg-protocol-calculator.ts`, with a second copy of the dashboard totals in `monthly-inventory.server.ts`). DECIDE.
4. Removed: `src/models/decarbonisation-models/action-recommendations.ts` is deleted on main-dev. Its citation as a minimum-rule consumer is replaced by `ghg-protocol-calculator.ts`, `monthly-inventory.server.ts` and `action-source-provenance.ts`.
5. New Edge case (DECIDE) and open question 10: Q12 `km` taxi rows with blank consumption recompute to 0 on re-save (golden-data finding). Line numbers confirmed: the Q12 branch is `calculate-emission.ts:487-495`; lines 156-163 are Q10, not Q12, so they are cited as the related Q10 rule. Q16 has the same `km` branch at 605-615.
6. New Edge case: baseline scope reason codes and the 5% significant-change threshold (`target-baseline.ts:6-16,50-75`).

Gaps: the Q12 golden-data finding was supplied by the orchestrating thread and was not reproduced against a database. Whether the Q12 form shows passengers and distance for taxis with unit `km` was not traced. `src/lib/redis.ts` and `src/services/analytics/*` still untraced. KPI Monitoring catalog entries were not documented here (out of scope for calculation).

## M4 port of the Q1 to Q19 calculator (2026-12-15)

Checked while rebuilding `calculate-emission.ts:42-849` and `src/utils/energyCalculator.ts:41-289` as `backend/ghg/calc/`. The rebuild reproduces all 26,389 matching golden Q1 to Q19 rows to the stored text, and gives today's recomputed value for the three golden mismatches (Q12 taxi 0; Q4 and Q17 around 10^50). The spec text was left as is; these are the corrections.

1. **Worked examples write the exact decimal, not the stored text.** The stored emission is `String((q * f) / 1000)` of a double (ADR 0016), so several examples store binary noise: calculation.md Q1 E1 `2.1951600000000004` (not 2.19516), Q2 E3 `0.0010500000000000002` (the spec says "stored as 0.00105"), Q9 E1 `0.06390000000000001`, Q14 E1 `0.37320000000000003`, Q14 E3 `0.031100000000000003`, Q16 E3 `-0.0017000000000000001`; entries.md Q3 #3 `0.00013000000000000002` (the spec says "0.00013 stored"), Q5 #1 `3.5058000000000002`, Q6 #3 `0.19130155999999998`, Q7 #2 `0.008543774500000002`, Q8 #1 `1.4256368400000001`, Q8 #2 `0.038687759999999995`, Q9 #1 `0.006321750000000001`, Q12 #1 `0.025813499999999996`, Q13 #2 and Q18 #2 `1.6673999999999998`, Q18 #1 `7.225560000000001`, Q14 #1 `0.062400000000000004`, Q4 #2 Q17 child `0.22560000000000002`. Computed with Node; `tests/test_calc_questions.py` asserts these texts.
2. **Q1 energy for energy units needs the fuel in the 2025 property table.** `calculateEnergyInGJ` looks the fuel up before the unit switch (`energyCalculator.ts:57-66`), so a fuel missing from the table gets no energy even for `kwh`, `kwh_net_cv` or `gj`. `kwh_gross_cv` never gives net energy (`:125-139`). In both cases the result carries `energy: null`, and because `insert/route.ts` spreads the whole result into `info`, `info.energy` is stored as null, not left out. Only the early exits (`calculate-emission.ts:59-67`: falsy type, unit or consumption, or a negative or NaN consumption) leave no `energy` key.
3. **Q4, Q5 and Q19 energy keys.** `{energy_gj, cv_factor_used: 0.0036, cv_type: "net"}` with `energy_gj` unrounded (`calculate-emission.ts:777-783`), e.g. 123 kWh gives `0.44279999999999997`.
4. **Custom calorific value.** A site override with `consumption <= 0` gives null net and gross energy (`energyCalculator.ts:251-258`), so `info.energy` is null; a gross value of 0 gives gross `gj: null` but keeps `cv_factor: 0` (`:274-286`).
5. **Q14 checks rooms and nights before the factor lookup, Q15 checks consumption before it** (`calculate-emission.ts:639-649`, `:523-529`); the spec lists the messages but not the order. A Q15 entry with a negative consumption and an unknown food type answers `Consumption cannot be negative`, not the factor message.
6. **The Q13 and Q18 key has no empty check.** Unlike the generic path (`:264-266`), an empty key goes straight to the lookup and answers `Emission factor not found for key="", year="<year>", unit="<unit>"`; a missing unit prints as `unit="undefined"` (`:356-380`).

Decided for the rebuild (not corrections): the Q15 null-consumption message is `Consumption is required` (AGENTS.md exception 2), and a NaN result (Q12, Q15, Q16, Q17 with a non-numeric input) is refused with `Emission could not be calculated from the inputs provided` (ADR 0016).
