# Review log: esg.md

Reviewer: independent (not the writer). Method: the selection was NOT random (no seed was used, so this deviates from review.md). Claims were chosen by risk: bare `:1` citations, behaviours that other modules depend on, and claims that the task named (dashboards, weak citations). Each was checked by reading the source at the cited line, and all 18 dashboard handlers that the spec had not traced were read in full. The table lists 27 verified details, so the 15-claim minimum is met, but not by random sampling. Source paths are relative to `src/`.

## Claims checked

|#|Claim in esg.md|Citation read|Verdict|
|---|---|---|---|
|1|Save: org mismatch gives 403 "Forbidden: You are not authorized to save data for this organization"|`app/api/ESG_Data_Management/v1/submissions/save/route.ts:33-38`|Confirmed. No HTTP status is set on this or "Unauthorized" (the spec text implied 403).|
|2|Save: site must exist in org, not deleted, `userHasSiteAccess`, else 403 "You do not have access to this site."|`save/route.ts:41-52`, `utils/site-filter.ts:15-20`|Confirmed. Corporate is decided by `is_corporate===true \|\| site_id null/0` (`:41`).|
|3|Feature key `esg_data[.corporate].<pillar>.<category>`, "Feature unavailable"|`save/route.ts:74-81`, `lib/feature-access/catalog.ts:38`, `:87-99`|Confirmed. Save returns no 403 code here; delete and revisions do (`delete/route.ts:72`).|
|4|Schema validation: required, number, integer, table, matrix rules|`save/route.ts:111-186`|Partly wrong. Required is also triggered by `field.is_mandatory` (`:139`); an unreadable schema file is swallowed with `console.error` and validation is skipped (`:191-193`); corporate field filter uses `body.is_corporate===true` only (`:113`), unlike the context at `:74`.|
|5|`scope1_total`/`scope2_total` overwritten from defaults regardless of input|`save/route.ts:243-248`|Wrong. Overwritten only when the key is present in the submitted values (`if (key in rawData)`).|
|6|Cleaned payload drops UI keys, empty numeric becomes 0, empty text dropped|`config/metadata-registry.ts:1-59`|Confirmed, but the spec cited `services/question-packet/metadata-registry.ts` which does not exist. Numeric means `config.type === "number"` only; unknown empty keys are dropped.|
|7|Foreign keys kept out of merge: `p3_*`, `*_applicable`, `applicable_*`, revenue, turnover, production_output, ppp_adjusted_revenue|`models/ESG_Data_Management-models/SaveESG_Data_ManagementSubmission.tsx:335-341`, `save/route.ts:311-316`|Confirmed, with detail: the model list applies to merging old packet keys; the route list applies only when the section has no schema fields.|
|8|Status written `review` when maker-checker on and actor not org_admin; needs-review = changed or rejected-resaved; resubmission clears approver fields|`SaveESG_Data_ManagementSubmission.tsx:373-403`|Confirmed. Uses `actor.role` from the audit actor. Clearing only when `needsReview`.|
|9|Workforce cascade: corporate hard-delete; site without MC `resetWorkforceDependents`; with MC rejected deleted, review dependents rejected|`SaveESG_Data_ManagementSubmission.tsx:405-463`|Partly wrong. The MC branch runs only when `needsReview`, and only review dependents whose count mismatches are sent back. Helper paths in spec were wrong: `services/question-packet/workforce-reset.ts`, `config/esg-workforce-dependency-rules.ts`.|
|10|Applicability "No" cascade skipped when MC on|`SaveESG_Data_ManagementSubmission.tsx:465-504`|Confirmed. Module is `services/question-packet/applicability-cascade.ts` (spec had `utils/`). Only site, non-corporate saves; only on the anchor month.|
|11|Completion % = completed / applicable x 100, 2 dp|`SaveESG_Data_ManagementSubmission.tsx:506-593`|Confirmed. Runs only for non-corporate saves; value "0.00" when nothing completed.|
|12|Delete: missing record gives success "Record already deleted or not found"; without `question_code` all packets are deleted|`app/api/ESG_Data_Management/v1/submissions/delete/route.ts:43-49`, `:63-73`|Half wrong. Message is confirmed in the route (not the model). But `question_code` is required in practice: with none, the section lookup is null and the route returns 403 "Feature unavailable". The model's whole-submission branch is reachable only with a code whose packets are all gone.|
|13|Delete completion uses all pillar sections, default 25|`models/ESG_Data_Management-models/DeleteESG_Data_ManagementSubmission.tsx:262-331`|Confirmed. Runs only when other packets remain. Also missed: snapshot and BRSR regeneration after delete (`:334-343`, `:448-458`) and the site-level workforce delete also hard-deletes corporate `lm-freedom-association` and `p3-union-matrix` (`:188-216`), not only a Social submission delete (`:418-446`).|
|14|List route recomputes completion, capped at 100|`models/ESG_Data_Management-models/GetESG_Data_ManagementSubmissions.tsx:61-114`, `list/route.ts:25-31`|Confirmed. Missed: values are read with `includeUnapproved=true` (`:85`) so review and rejected packets count; with no `site_id` a restricted user gets every org submission (no site filter).|
|15|Detail returns packets whose question is feature-enabled, skips empty values|`app/api/ESG_Data_Management/v1/submissions/detail/route.ts:31-60`, `GetESG_Data_ManagementSubmissionDetail.tsx:34-69`|Confirmed. Missed: no `userHasSiteAccess` check, reads all approval states (`workflowDb`), flag off returns empty values.|
|16|"Only approved rows are visible through `db`; `workflowDb` sees all"|`db/database.tsx:40-45`, `services/question-packet/question-packet.service.ts:204-220`|Wrong as stated. Approved-only applies to maker-checker orgs; both instances hide locked sites. `fetchSubmissionValues(ids, isCorporate, includeUnapproved, excludeRejected)`.|
|17|Dashboards: "all 20 handlers share one shape", no role mention|all 20 files under `app/api/esg-dashboard/`|Wrong. Three families with different filters, and 11 handlers enforce `org_admin` (details in spec).|
|18|Diversity formulas|`app/api/esg-dashboard/social/diversity/route.ts:196-229`|Line numbers off (`:198`, `:222`, `:229`). Retention uses corporate-only averages (`getCorporateAvg`, `:201-202`); "median" values are means of entered medians (`:206-211`).|
|19|GHG, scope 3, combined, air formulas|`services/es_data_management_calculation/Environment/esg_data_management_Envrionment.tsx:17-118`|Confirmed including worked examples.|
|20|Energy totals use `total_ren` etc.|`...Envrionment.tsx:152-195`|Naming wrong: stored keys are `energy_matrix_total_{ren,non_ren,cons,elec,fuel,other}_value`. Dashboards read the canonical alias after stripping `energy_matrix_` and `_value`.|
|21|Water and waste formulas|`...Envrionment.tsx:404-439`, `:516-538`|Confirmed. Waste intensity cite was wrong (`:516-538`, not `:485`). `w_int_phys` uses non-zero test, custom uses > 0.|
|22|Plan limits and org-admin-only dashboards from catalog|`lib/feature-access/catalog.ts:273-281`, `:291-302`|Confirmed. Missed: route-level 403s in handlers (see spec).|
|23|Approver org_admin only|`app/api/approvals/esg-data-management/decision/route.ts:40-41`|Confirmed (403 "Unauthorized").|
|24|`ENABLE_JSON_QUESTION_PACKETS` read two ways|`GetESG_Data_ManagementSubmissionDetail.tsx:35`, `question-packet.service.ts:100`, `:215`|Confirmed.|
|25|Docx report route results and messages|`app/api/esg-data-report-docx/route.ts:29-31`, `:42`, `:53`, `:66-74`, `:82-91`|Confirmed with additions: attached result is `state:"processing"`; GET success message is the job state; read failure is 500 "Couldn't read the report status. Try again.".|
|26|Revisions by question|`v1/revisions/question/route.ts:19`, `:30`, `:36`, `:41`, `:87`, `:91`, `:127`, `:246`|Confirmed. Responses on success and empty are a bare JSON object `{revisions,total,page,limit}`, not the envelope.|
|27|Aggregation service path and caller (open question 5)|`services/ESG_Data_aggregation/aggregation.service.ts:92`|Path wrong in spec. Question closed: `runRealtimeAggregation` is called only by scripts; runtime calls are `calculateOrgYearlyTotal` (`lib/site-lock/refreshOrgRollups.ts:42`) and `cleanAllInactiveFrameworkAggregations` (`app/api/(admin)/organization/framework/route.ts:124-125`).|

27 details verified (15 required).

## Corrections applied to esg.md

1. Replaced the false "all 20 dashboards share one shape" with the three real families, a per-route table (role gate, feature key, pillar, period filter, corporate merge, KPI formulas) and removed the "18 undocumented" open question. Sources: every `app/api/esg-dashboard/**/route.ts`, `lib/feature-access/routes.ts:40-87`, `:146-150`.
2. Added route-level role gates (org_admin for decarbonization, materials, supplier-env, labour-mgmt, csr-local and five governance sub-routes; org_admin or admin for governance root).
3. Fixed scope-total overwrite, delete route behaviour, list/detail access and approval-state behaviour, completion scope, workforce cascade under maker-checker.
4. Fixed wrong source paths: metadata-registry, workforce rules, workforce-reset, applicability-cascade, submission-scope, esg-submission-service, aggregation service.
5. Replaced bare `:1` citations with line ranges where read.
6. Closed open question 5; narrowed open question 4.

## Residual gaps

- `getmethod.ts` and `getpreviousunit.ts` bodies, `GetESG_Data_ManagementDefaultValues.ts`, `CheckWaterBalance.ts`, `esg-autofetch-validator.ts`, `aggregation.service.ts` strategies and `snapshot-service.ts` were not re-read; their spec lines keep the writer's citations.
- Entry-form screens and field-type rendering are still undocumented.
- Dashboard facts keyed by the JSON field schemas (which field keys exist) were not cross-checked against the field JSON files.

## main-dev update (d4a35ffd2)

The drift list for esg.md said "0 of 0" because the doc cites paths without a `src/` prefix. I extracted the real citations and matched them against the name-status diff between the old branch tip (344299c81) and origin/main-dev.

Re-verified against D:/esgtech-maindev: save route anchors (Unauthorized, site access, feature gate, percentage check, autofetch, scope totals, merge, calc, array handling, water, negatives, required fields), save-model anchors (lock, conflict, approval wait, workforce reset, completion, audit), Environment/Social/Governance calculation anchors, getmethod/getpreviousunit anchors, catalog and routes anchors, the EUDR evidence JSON anchor.

Changed:
- Line numbers re-anchored for the save route, save model, Environment calculator, getmethod, getpreviousunit, catalog, routes, EUDR JSON.
- `scope_3_intensity` is now kept to 6 significant digits.
- `fossil_share_pct` no longer copies the non-renewable share.
- Default values: GHG Protocol uses the per-site-per-month minimum; `scope3_method` is org-wide; the scope totals defaults also apply to `fossil-energy-consumption` and `ttp-climate-targets`.
- Save: new Scope 3 method check, cross-field rules (`minColumn`, `matchesTotalOf`), linked-register option check, calculators run on parsed JSON-text tables, array values stored as JSON text.
- Form schema substitutes the reporting currency.
- Maker-checker: turning it on deletes stored snapshots when any ESG answer changed.
- KPI features hidden for roles other than admin and org_admin.

Removed: KPI supersession of manual historical actuals from the save model.

Added: "Additional derived values" subsection (Environment, Social, Governance); new files OrgScope3Method, getLinkedColumnOptions, getReportingCurrency, esg-cross-field-validation in Sources.

Gaps: about 70 field-definition JSON files under `config/fields/universal/` changed and were not enumerated (open question 11). Dark-mode-only page changes were not re-read beyond confirming no line shifts.
