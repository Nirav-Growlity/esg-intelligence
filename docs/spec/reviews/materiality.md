# Review: materiality.md

Reviewer: fresh independent reviewer (not the writer). Spec reviewed: `docs/spec/materiality.md`. Paths below are relative to the ESGtech.ai repository root unless prefixed `docs/spec/`. No live requests were made; no source file was changed.

Selection method: numbered the factual lines 17-398 of the spec and drew a seeded sample (`random.seed(20261212)`, `random.sample(range(17, 399), 30)`) giving lines 23, 59, 67, 83, 97, 135, 153, 155, 162, 167, 172, 187, 204, 209, 238, 254, 266, 268, 269, 277, 294, 298, 315, 332, 343, 348, 354, 369, 396, 397. Prose-only lines were skipped and the next factual claim on or after the drawn line was taken. Claims were then widened to the nearest sub-claims so that 15 distinct details were checked (21 were checked in total, listed below).

## Claims checked

| # | Spec line | Claim | Citation read | Verdict |
|---|---|---|---|---|
| 1 | `docs/spec/materiality.md:23` | Cron needs `Authorization: Bearer <CRON_SECRET>`, else 401 "Unauthorized" | `src/app/api/cron/materiality-auto-close/route.ts:6-9` | Correct. Also a missing `CRON_SECRET` env denies everyone. Gap: the 500 path (see C9). |
| 2 | `:59` | `isic_code`, `default_locale`, `threshold` are server-set on create; threshold always 5 | `src/app/api/materiality-assessment/assessments/route.ts:30-37`, `src/lib/materiality-assessment/codes.ts:55` | Correct. |
| 3 | `:97-102` | Success message empty; first Zod issue translated with `data.issues`; `MaError` status; 500 text; id regex `^[1-9]\d{0,9}$` | `src/app/api/materiality-assessment/_lib.ts:21`, `:26-30`; `src/lib/materiality-assessment/routeAuth.ts:38-53`; `src/messages/en/materialityAssessment.json:1131` | Correct. |
| 4 | `:135-137` | PATCH omits isicCode/defaultLocale/threshold; after launch only deadline and intro; 409 notDraft; CSRD rule re-applied | `src/app/api/materiality-assessment/assessments/[id]/route.ts:29`; `src/models/materiality-assessment/assessments.ts:238-272`; `src/messages/en/materialityAssessment.json:1122` | Correct but incomplete (C7). |
| 5 | `:140` | Delete allowed in draft or closed, active gives 409, audited with prior state | `src/models/materiality-assessment/assessments.ts:275-285`; `src/app/api/materiality-assessment/assessments/[id]/route.ts:39-59`; `src/messages/en/materialityAssessment.json:1138` | Correct. |
| 6 | `:145` | Set questions: duplicates dropped, must be draft, ids in org 0 or own, guarded UPDATE | `src/models/materiality-assessment/assessments.ts:298-333` | Correct. |
| 7 | `:150-155` | Launch validation order: notDraft, noQuestions, questions exist/not deleted, recipients, translation | `src/models/materiality-assessment/assessments.ts:461-474` | **Wrong order.** `loadRecipients` runs in the same `Promise.all` as the question read, before the question-exists and question-deleted checks (C1). |
| 8 | `:156` | Launch effects: status active, `launched_at`, deadline, group weights per recipient group, lock questions, insert invitations (pending, frozen group) | `src/models/materiality-assessment/assessments.ts:476-505`; `src/app/api/materiality-assessment/assessments/[id]/launch/route.ts:17` | Correct. Weights come from `recipient.weight` because the route forces `groupWeights: []`. |
| 9 | `:161`, `:164`, `:167` | Close, auto-close selection (UTC), reopen conditions and messages | `src/models/materiality-assessment/assessments.ts:508-568`; `src/messages/en/materialityAssessment.json:1123`, `:1142-1143` | Correct. |
| 10 | `:178` | Add invitations: skip live, merge group weight, revive revoked keeping answers and link version | `src/models/materiality-assessment/invitations.ts:163-196`; `src/models/materiality-assessment/assessments.ts:426-428`, `:430-438` | Correct. |
| 11 | `:182`, `:185`, `:188` | Remind counters written before send; resend increments `token_version` with compare-and-set; revoke refused if submitted | `src/models/materiality-assessment/invitations.ts:198-267` | Correct. |
| 12 | `:191` | Invitation list filters and paging (pageSize 1-100, default 25) | `src/app/api/materiality-assessment/assessments/[id]/invitations/route.ts:12-18`; `src/models/materiality-assessment/invitations.ts:94-160` | Correct. Also `page` default 1 and `q` ≤255. |
| 13 | `:236-242` | Survey state order (invalid, submitted, closed, open) and first-open status change | `src/models/materiality-assessment/survey.ts:81-86`, `:137-155` | Correct. |
| 14 | `:247-258` | Survey save rules 1-8 and the race note | `src/models/materiality-assessment/survey.ts:175-278` | Correct. Gap: the type check dereferences a missing question with `!` (C8). |
| 15 | `:324-334` | F1 `isPositive` table | `src/lib/materiality-assessment/scoring.ts:57-74` | Correct. |
| 16 | `:338-345` | F2 weighted score, groups with `invited > 0`, null when no weight, unanswered questions dropped | `src/lib/materiality-assessment/scoring.ts:84-90`, `:96-118` | Correct. |
| 17 | `:349-372`, worked examples 1-4 | F3 impact/financial/overall/priority/material/n/group breakdown | `src/lib/materiality-assessment/scoring.ts:76-82`, `:120-165`; `src/models/materiality-assessment/results.ts:44-117` | Correct. Worked examples recomputed: 5.833, 8.333, 1.667, 7.083, 5.278, 7.5 all match. Gaps in C11. |
| 18 | `:173`, `:223` | `results` route returns `{assessment, topics, groups, coverage}` from `getReportData`; `getResults` has no deleted filter | `src/app/api/materiality-assessment/assessments/[id]/results/route.ts:13`; `src/models/materiality-assessment/results.ts:141-175` | Correct. |
| 19 | `:271-272` | Topic and framework rules | `src/models/materiality-assessment/topics.ts:107-220`; `src/models/materiality-assessment/frameworks.ts:54-154`; `src/app/api/admin/materiality-assessment/_lib.ts:56-75` | Mostly correct. Missing validation limits and restore semantics (C3, C5). |
| 20 | `:282` | Translation coverage endpoint is `GET /translations?table` | `src/app/api/admin/materiality-assessment/translations/route.ts:11-19` | **Wrong.** The query parameter is `entity` (a table name), with `locale`, `state`, `page`, `pageSize` (C2). |
| 21 | `:284` | Manual translation limits (1-2000, names 255, short names 100) and `option_labels` map | `src/app/api/admin/materiality-assessment/translations/[table]/[id]/route.ts:12-29` | Correct, except option labels also use 2000, not the 255 used by the forms (C4). |
| 22 | `:230` | PDF route: 60 s, 20 MB, "PK" check, no network, readiness check | `src/app/api/materiality-assessment/assessments/[id]/report/pdf/route.ts:15-58` | Correct. `locale` query parameter missing from spec (C13). |
| 23 | `:451-456` | Report section order, AI timings, threshold printed as constant | `src/server/docx/materiality-report/sections/index.ts:33-52`; `src/server/docx/materiality-report/index.ts:107-123`; `src/server/ai/materiality-word-report/narratives.ts:138`; `src/server/ai/materiality-word-report/coverArtwork.ts:41` | Correct. |

Checked count: 23 (≥ 15 required). 20 verdicts correct or correct with additions, 2 wrong (7, 20), 1 correct with a missing limit (21).

## Corrections (applied to `docs/spec/materiality.md`)

- C1. Launch validation order. The spec listed recipients after the question checks. Actual: `notDraft`, `noQuestions`, then recipients (`noRecipients` 400 / `stakeholderNotFound` 404) are evaluated together with the question read, so a recipient error wins over `questionNotFound` / `questionDeleted`; then those two; then translation. Evidence: `src/models/materiality-assessment/assessments.ts:462-474`. A soft-deleted assessment answers 404 at the first step (`:371`).
- C2. Translation coverage query parameter is `entity`, not `table`. `state` requires `entity` and `locale` (`src/app/api/admin/materiality-assessment/translations/route.ts:19`). Without `entity` all five tables are returned. The admin page uses short names `questions, topics, frameworks, isic, groups` mapped to tables (`src/app/admin/materiality-assessment/_ui/translations/entities.ts:4-14`).
- C3. Framework create/update validation was missing: `code` `^[A-Z][A-Z0-9_]{1,15}$`, `name` 1-100 trimmed, `description` per locale 1-2000 (nullable; if present it must hold the source locale), `sortOrder` integer 0-32767 optional, default max+1; restore-on-create overwrites name, description, source locale, resets reviewed locales and `translated_hash`, keeps old sort order unless one is sent (`src/app/api/admin/materiality-assessment/_lib.ts:56-75`, `src/models/materiality-assessment/frameworks.ts:55-87`).
- C4. Manual translation labels: each option label 1-2000, keys must be digits, `fields` is a strict object (unknown column → 400) (`.../translations/[table]/[id]/route.ts:12-29`). Only live rows whose `source_locale` differs from the edited locale match (`src/models/materiality-assessment/translationCoverage.ts:150`).
- C5. Topic rules: update checks the code against every other topic including deleted ones (409 `topicCodeTaken`); update may change `pillar` (question codes keep their old pillar prefix); create on a deleted code restores that row, keeps `sort_order`, overwrites all fields, recomputes reviewed locales, returns `restored: true`; restore does not re-check frameworks (`src/models/materiality-assessment/topics.ts:138-220`).
- C6. Admin list parameters: `deleted` (bool, default false), `page` ≥1, `pageSize` 1-100 default 25 for questions, classifications, org-questions; topics and frameworks accept only `deleted` and are not paged (`src/app/api/admin/materiality-assessment/_lib.ts:22-26`, `.../topics/route.ts:12`, `.../frameworks/route.ts:11`).
- C7. `PATCH` returns the full assessment; after launch `deadline` may be set to null; the draft-only guard is a read followed by an unguarded UPDATE (not atomic) (`src/app/api/materiality-assessment/assessments/[id]/route.ts:32-33`, `src/models/materiality-assessment/assessments.ts:238-271`).
- C8. Survey answer check dereferences `questionById.get(key)!` (`src/models/materiality-assessment/survey.ts:218`); a question listed on the assessment but absent from `ma_questions` would raise a 500 instead of a 400. Not reachable with soft deletes.
- C9. Cron failure answers 500 "Materiality auto-close failed" and logs the error (`src/app/api/cron/materiality-auto-close/route.ts:14-17`).
- C10. Report preview pages, activity page and admin screens were underspecified; exact content added from `src/app/(user)/reports/materiality-assessment/page.tsx:11-26`, `.../[code]/page.tsx:18-65`, `src/app/(user)/materiality-assessment/activity/page.tsx:5-15` and the admin pages and components under `src/app/admin/materiality-assessment/`.
- C11. Scoring notes added: a double-approach topic with only financial questions has `impact = overall`; a topic with questions but no scorable answers is still stored with null scores, `priority` low, `n` 0, not material; soft-deleted questions still score (no `deleted_at` filter, `src/models/materiality-assessment/results.ts:64-71`); single approach removes financial questions so a topic with only financial questions has no result row (`src/lib/materiality-assessment/scoring.ts:94`, `:120`).
- C12. Admin audit entries are written with org 0; frameworks and classifications use `objectId` 0 and name the code in the summary (`src/app/api/admin/materiality-assessment/_lib.ts:49-54`, `.../frameworks/route.ts:32-38`).
- C13. PDF route also accepts the `locale` query parameter (footer language only) (`.../report/pdf/route.ts:36-37`, `:49-52`); the readiness check uses `getAssessment`, which does not filter deleted assessments (`:42`).
- C14. Report sections, narrative schema and checks, cover artwork parameters and SDG map were undocumented; added from `src/server/docx/materiality-report/sections/*.ts`, `src/server/ai/materiality-word-report/narratives.ts`, `.../coverArtwork.ts`, `src/lib/materiality-assessment/sdgs.ts`.

## Missing operations and rules found

- Admin classification update and restore details, admin question detail/restore, topic and framework restore routes: added (`src/app/api/admin/materiality-assessment/classifications/[code]/route.ts:12-17`, `.../classifications/route.ts:7-12`).
- `getOrgClassification` use on the org-questions page and copy popup default (`src/app/admin/materiality-assessment/org-questions/page.tsx:35-42`, `.../_ui/org-questions/CopyToLibraryPopup.tsx:22`).
- Report: framework mapping and gap statuses, category analysis, key findings, next steps, stakeholder priority heat colouring, appendix, contents numbering.

## Known incomplete sections and open questions

- Closed: open question 7 (admin routes read from source), open question 8 (report sections, narrative prompts, evidence and cover artwork now read), open question 5 (use of `group_weights`: written at launch and by add-invitations, returned by the overview stats, and read by the report only as a fallback when a group code is not one of the five tiers, `src/models/materiality-assessment/reports.ts:141`).
- Still open: question builder, client library form, stakeholder import and responses-table markup (`src/app/(user)/materiality-assessment/_ui/**` beyond what the spec cites), the admin question/topic/framework form field lists, legacy `materiality_*` tables (open question 9), the live cron schedule (10), and the unused `survey.deadlinePassed` string (4).

## main-dev update (d4a35ffd2)

Source now `D:/esgtech-maindev`. Drift list: 7 of 71 cited files.

Re-verified: `MaterialityMatrix.tsx` (theme hook only), `TopicTable.tsx` (`:26-41` sort and filter, `:31` display rounding), `activity/page.tsx` (`:5-15`), `library/page.tsx` (`:50`), `BankQuestionForm.tsx`, `survey/materiality/[token]/page.tsx`: class-name changes only, no behaviour change. `routes.ts` mapping of materiality APIs and pages is unchanged but moved.

Changed: route cites now `routes.ts:160-165`, `:198`, `:204-207`.

Removed or added: nothing. No materiality files added or removed on main-dev.

Gaps: markup-only screens flagged "not read" in the doc remain unread; open questions unchanged.
