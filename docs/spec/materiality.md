# Materiality

Citations are paths relative to the ESGtech.ai repository root, as `path:line`. Platform topics are in `_platform/*.md`; this file does not repeat them.

## Purpose

An organisation runs a stakeholder survey to decide which sustainability topics are "material". The org admin builds an assessment, picks questions from a library, invites stakeholders by email, collects anonymous-link answers, and receives scored topics. The scores drive a matrix, a dashboard, a gap analysis against reporting frameworks and a generated Word report (exportable to PDF). Growlity staff curate the shared content: topics, frameworks, question bank, industry classifications and translations.

The module is separate from the Q1-Q19 carbon module. It has its own tables (`ma_*`, see `_platform/data-model.md:109-117`). The older `materiality_*` and `org_materiality_*` tables are the previous version and are not used by the current code (`_platform/data-model.md:118-131`).

## Actors and permissions

Matrix source: `_platform/auth-and-permissions.md:40` and `:108`.

| Actor | How identified | Can do | Source |
|---|---|---|---|
| Org admin (OA) | Signed-in user with role `org_admin` and an `org_id` | Everything on the client side: assessments, questions, stakeholders, invitations, results, report. | `src/lib/materiality-assessment/routeAuth.ts:25-30` |
| Any other client role | Signed in | Nothing. API answers 403 "Only the organisation admin can use Materiality Assessment". Pages redirect to `/`. | `src/lib/materiality-assessment/routeAuth.ts:28`, `src/app/(user)/materiality-assessment/_ui/orgAdmin.ts:8-12` |
| Not signed in | No session | API 401 "Please sign in again". | `src/lib/materiality-assessment/routeAuth.ts:27` |
| Growlity staff (ST) with `materiality_assessment.view` | Admin-side session | Read the admin screens and GET admin APIs. | `src/lib/materiality-assessment/routeAuth.ts:33`, `src/lib/admin-access/routes.ts:27-28`, `src/app/admin/materiality-assessment/layout.tsx:6` |
| Growlity staff with `materiality_assessment.manage` | Admin-side session | Every write to the shared content (POST/PATCH/PUT/DELETE under `/api/admin/materiality-assessment`). Failure text: "You don't have access to manage Materiality Assessment". | `src/lib/admin-access/routes.ts:27-28`, `src/messages/en/materialityAssessment.json:1144` |
| Stakeholder (survey respondent) | Possession of a personal link token; no login | Open the survey, autosave, submit once. | `src/models/materiality-assessment/survey.ts:50-78` |
| Cron | `Authorization: Bearer <CRON_SECRET>` | Close expired assessments. 401 "Unauthorized" without the secret. | `src/app/api/cron/materiality-auto-close/route.ts:6-9` |

Feature gates (plan features) are resolved from the request path:

- `/api/materiality-assessment/stakeholders*` → feature `materiality.stakeholders`.
- `/api/materiality-assessment/assessments/{id}/report*` → `reports.materiality.download`.
- Questions, topics and assessments APIs → `materiality.survey`.
- Everything else under the module → `materiality`.
- Pages: `/materiality-assessment/stakeholders*` → `materiality.stakeholders`; `/materiality-assessment/assessments/{id}/report*` → `reports.materiality`; `/materiality-assessment/assessments*` and `/library*` → `materiality.survey`; the rest → `materiality`; `/reports/materiality-assessment*` → `reports.materiality.preview`.
- Source: `src/lib/feature-access/routes.ts:160-165`, `:198`, `:204-207`.
- Automatic translation of an org's own questions runs only when the org has feature `translation`. Source: `src/app/api/materiality-assessment/questions/route.ts:49`, `src/app/api/materiality-assessment/questions/[id]/route.ts:24`.

Org scoping: every client-side query filters on the OA's `org_id`. Shared content (org 0) is readable by every org. Source: `src/models/materiality-assessment/assessments.ts:186-188`, `src/models/materiality-assessment/questions.ts:73`.

Page links carry opaque "refs" instead of ids. The ref encodes a kind tag (assessment 1, question 2, invitation 3) and the id with Sqids, minimum length 8, alphabet shuffled from a seed derived from `MA_SURVEY_TOKEN_SECRET`. A ref is accepted only if re-encoding the decoded pair gives the same string. Refs are obfuscation only; org scoping is the protection. Source: `src/lib/materiality-assessment/refs.ts:5-36`.

## Data

Link to `_platform/data-model.md:109-117` and the per-table sections from `:2179`. Fields the module logic depends on:

**Shared enums** (`src/lib/materiality-assessment/codes.ts:2-13`):

| Enum | Values |
|---|---|
| Pillar | `E`, `S`, `G`, `EC` |
| Dimension | `impact`, `financial` |
| Question type | `rating`, `boolean`, `single_choice`, `multi_choice`, `text` |
| Approach | `single`, `double` |
| Assessment status | `draft`, `active`, `closed` |
| Invitation status | `pending`, `sent`, `opened`, `in_progress`, `submitted` |
| Priority | `critical`, `high`, `medium`, `low` |
| Group category | `internal`, `external` |
| Rating values | 1, 2, 3, 4, 5 |

New questions (typed or imported) can only be type `boolean` (Yes/No); older questions of other types keep working. Source: `src/lib/materiality-assessment/codes.ts:5-6`. Note the question schema itself still accepts all five types (`src/lib/materiality-assessment/schemas.ts:33`); see Open questions.

**Assessment** (`ma_assessments`): `title` (1-255), `financial_year` (`FY YYYY-YY`), `approach`, `isic_code` (set by server), `default_locale` (set by server), `threshold` (set by server, always 5), `frameworks` (JSON list of framework codes), `deadline` (DATE, UTC day), `intro_message` (≤2000), `status` (default draft), `questions` (JSON list of `{id, required}` in survey order), `group_weights` (JSON, group id → weight), `results` (JSON), `results_at`, `launched_at`, `closed_at`, `deleted_at`, audit columns. Sources: `src/lib/materiality-assessment/schemas.ts:55-66`, `src/models/materiality-assessment/assessments.ts:36-56`, `src/app/api/materiality-assessment/assessments/route.ts:31-37`.

**Invitation** (`ma_invitations`): one per assessment × stakeholder (duplicate key on that pair is how re-invites work). Fields: `group_id` (frozen at invite time), `token_hash` (SHA-256 hex), `token_version` (starts 1), `locale`, `status`, `answers` (JSON: question id → value), `sent_at`, `send_error` (≤255), `reminded_at`, `reminder_count`, `submitted_at`, `revoked_at`. Sources: `src/models/materiality-assessment/assessments.ts:413-428`, `src/models/materiality-assessment/invitations.ts:20-37`.

**Question** (`ma_questions`): `org_id` (0 = Growlity bank, >0 = client's own), `code` (`G-ENV-001` bank, `C-SOC-014` client; prefix by pillar ENV/SOC/GOV/ECO), `topic_id`, `dimension` (derived), `type`, `text` / `help_text` (JSON per locale, ≤2000), `options` (JSON `[{id, score|null}]`), `option_labels` (JSON locale → {optionId: label}, ≤255), `frameworks` (JSON `[{code, ref}]`), `is_universal`, `source_question_id` (set on bank copies), `source_locale`, `reviewed_locales` (comma list), `translated_hash`, `locked_at`, `deleted_at`. Sector links in `ma_question_classifications` (question → ISIC code). Sources: `src/models/materiality-assessment/questions.ts:61`, `:320-362`, `src/lib/materiality-assessment/schemas.ts:30-53`.

**Topic** (`ma_topics`, global): `code` (`^[a-z0-9_]{2,64}$`, unique including deleted), `pillar`, `name` (≤255), `short_name` (≤100), `description` (≤2000), `frameworks`, `sort_order`. Source: `src/lib/materiality-assessment/schemas.ts:75-85`, `src/models/materiality-assessment/topics.ts:138-166`.

**Framework** (`ma_frameworks`, global, key = `code` ≤16): `name` (plain text, never translated), `description` (translated), `sort_order`. Source: `src/models/materiality-assessment/frameworks.ts:17-87`.

**Stakeholder** (`ma_stakeholders`): `full_name` (1-255), `email` (trimmed, lowercased, valid; unique per org including deleted rows), `group_id`. Source: `src/lib/materiality-assessment/schemas.ts:68-73`, `src/models/materiality-assessment/stakeholders.ts:121-146`.

**Stakeholder groups** (`ma_stakeholder_groups`, org 0 only, fixed five tiers):

| Code | Name | Weight | Influence |
|---|---|---|---|
| leadership | Leadership Team | 5 | very_high |
| senior | Senior Team | 4 | high |
| middle | Middle Managers | 3 | medium |
| lower | Lower Management | 2 | low |
| junior | Junior Employee | 1 | very_low |

Orgs cannot add groups or change weights. Source: `src/lib/materiality-assessment/codes.ts:41-49`, `src/models/materiality-assessment/stakeholderGroups.ts:16-51`.

**ISIC classifications** (`ma_isic_classifications`, global): `code`, `level` (sector, sub_sector, industry_group, industry_class), `parent_code`, `name` (translated), `sort_order`. Source: `src/models/materiality-assessment/classifications.ts:22-31`, `:133-167`.

**Constants**: material threshold 5 out of 10 (`src/lib/materiality-assessment/codes.ts:55`). Financial dimension is signalled by framework code `CSRD` (`:28-33`).

**Soft delete and history**: every `ma_*` entity is soft-deleted (`deleted_at`) except invitations (`revoked_at`) and question-classification links (hard-deleted and re-inserted on every question save, `src/models/materiality-assessment/questions.ts:497`). Old assessments, reports and invitations read deleted topics, questions, groups and frameworks by id, so history never breaks. Source: `src/models/materiality-assessment/results.ts:151-153`, `src/models/materiality-assessment/reports.ts:91`.

**Question locking**: launching an assessment sets `locked_at` on every question it uses. A locked question cannot change type, dimension or option scores (`questionLocked`). Source: `src/models/materiality-assessment/assessments.ts:495-502`, `src/models/materiality-assessment/questions.ts:475-478`.

**Option ids**: a new option gets `max(existing ids) + 1`; existing ids are kept so saved answers keep pointing at the same option. Imported questions number options from 1. Source: `src/models/materiality-assessment/questions.ts:466-473`, `src/models/materiality-assessment/questionImport.ts:88`.

**Languages**: 14 supported locales (`SUPPORTED_LOCALES`). Text columns store one string per locale. Source: `src/lib/materiality-assessment/schemas.ts:7-11`, `src/lib/materiality-assessment/translation.ts:11-17`.

## Operations

Conventions that apply to every operation:

- Responses use `commonResponse({data, message, status})`. Success messages are empty strings; the UI shows its own toast. Source: `src/app/api/materiality-assessment/_lib.ts:20-21`.
- Validation errors answer 400 with the first Zod issue translated, `data.issues` holding all issues. Source: `src/lib/materiality-assessment/routeAuth.ts:38-44`.
- Business-rule failures (`MaError`) answer with the error's HTTP status (400, 404 or 409) and a translated message. Any other exception is logged and answers 500 "Could not save your changes. Please try again." Source: `src/lib/materiality-assessment/routeAuth.ts:46-53`, `src/lib/materiality-assessment/errors.ts:7-16`.
- A path id that is not `^[1-9]\d{0,9}$` answers 404 as if the row did not exist. Source: `src/app/api/materiality-assessment/_lib.ts:26-30`.
- Messages are translated to the request locale (UI language), except the survey and its emails, which use the invitation's own locale. Source: `src/app/api/materiality-survey/[token]/answers/route.ts:17`.
- Audit entries (module `materiality`) are written for: launch, close, reopen, restore and delete of assessments; revoke of invitations; create, update, delete, restore, import of client questions; create, update, delete, restore, import of stakeholders; every admin create/update/delete/restore/import/copy/translate; and survey submission. Not audited: create or update of an assessment, setting its questions, add/remind/resend of invitations, recalculate. Source: `src/app/api/materiality-assessment/_lib.ts:54-56` and the `action:` lines in `src/app/api/materiality-assessment/**/route.ts` and `src/app/api/admin/materiality-assessment/**/route.ts`; submission at `src/models/materiality-assessment/survey.ts:259-266`.

Assessment lifecycle:

```
draft --launch--> active --close / cron--> closed
                    ^                         |
                    +--------reopen-----------+   (only if deadline not passed)
draft or closed --delete--> deleted --restore--> same status
```

Source: `src/models/materiality-assessment/assessments.ts:275-285`, `:461-506`, `:508-521`, `:547-568`.

### Client operations (all require OA)

#### List assessments
- Trigger: `GET /api/materiality-assessment/assessments?deleted=` (`src/app/api/materiality-assessment/assessments/route.ts:13-24`).
- Returns, newest first: id, title, financialYear, approach, status, deadline (YYYY-MM-DD), questionCount (length of `questions`), invitedCount (live invitations, `revoked_at` null), submittedCount, launchedAt, closedAt, createdAt, deletedAt. `deleted=true` returns only deleted rows. Source: `src/models/materiality-assessment/assessments.ts:112-159`.

#### Create assessment
- Trigger: `POST /api/materiality-assessment/assessments` (`.../assessments/route.ts:26-46`).
- Inputs: title, financialYear, approach, frameworks (≥1 code), deadline (nullable), introMessage (nullable). Server adds `isicCode` = the org's most specific classification (industry, else sub-sector, else sector), `defaultLocale` = UI locale, `threshold` = 5.
- Validations and messages: title required/≤255; financialYear matches `^FY \d{4}-\d{2}$` ("Choose a financial year"); frameworks ≥1 ("Select at least one framework"); deadline must be today (UTC) or later ("The deadline must be in the future") unless `APP_ENV` is `development` or `local`; introMessage ≤2000. Source: `src/lib/materiality-assessment/schemas.ts:13-21`, `:55-66`.
- Rules in order:
  1. Framework list is rewritten: `single` drops `CSRD`; `double` forces `CSRD` first. Source: `src/lib/materiality-assessment/codes.ts:35-39`.
  2. Every resulting code must be a live framework; the list must not be empty (single + only CSRD → empty). Else 400 "This framework isn't in the Growlity list." Source: `src/models/materiality-assessment/assessments.ts:99-110`.
  3. Insert with status draft, `created_by`/`updated_by` = user.
- Result: `{id, ref}`.

#### Read / update assessment
- `GET .../assessments/{id}` returns the full assessment, including deleted ones (so they can be viewed and restored). Source: `src/models/materiality-assessment/assessments.ts:161-212`.
- `PATCH .../assessments/{id}`: body is the assessment schema minus isicCode, defaultLocale, threshold, all optional. Source: `src/app/api/materiality-assessment/assessments/[id]/route.ts:29`.
- Rules: the assessment must exist, belong to the org and not be deleted (404 "Assessment not found"). After launch (status ≠ draft) only `deadline` and `introMessage` may change; any other key answers 409 "Only draft assessments can be changed this way". If approach or frameworks change, the CSRD rule is re-applied to the pair and re-validated. Source: `src/models/materiality-assessment/assessments.ts:238-272`.
- A new deadline must satisfy the same "today or later" rule (not in development/local). A deadline of `null` is accepted even after launch and means the survey never expires on its own; the report is then ready as soon as the assessment is closed (`src/lib/materiality-assessment/reportReady.ts:5-7`).
- The response of `PATCH` is the full assessment (same shape as `GET`). The draft-only check reads the status first and the UPDATE has no status guard, so a launch racing with a PATCH could let a draft-only field through. Source: `src/app/api/materiality-assessment/assessments/[id]/route.ts:32-33`, `src/models/materiality-assessment/assessments.ts:238-271`.

#### Delete / restore assessment
- `DELETE .../assessments/{id}`: allowed in draft or closed. Active → 409 "An assessment can't be deleted while it is collecting responses. Close it first." Missing → 404. Sets `deleted_at`; invitations, answers and results stay. Audited with the prior state. Source: `src/models/materiality-assessment/assessments.ts:274-285`, `src/app/api/materiality-assessment/assessments/[id]/route.ts:39-59`.
- `POST .../assessments/{id}/restore`: clears `deleted_at`; not-deleted or foreign → 404. Source: `src/models/materiality-assessment/assessments.ts:287-296`.

#### Set assessment questions
- `PUT .../assessments/{id}/questions`, body `{items: [{questionId, isRequired}]}` in survey order. Source: `src/app/api/materiality-assessment/assessments/[id]/questions/route.ts:8-26`.
- Rules: duplicates are dropped (first wins). Assessment must exist and be draft (else 409 "This assessment has been launched and its questions can no longer change"). Every id must exist with `org_id` in (0, org) else 400 "Question not found". The write is also guarded by `status = draft`. Result `{count}`. Source: `src/models/materiality-assessment/assessments.ts:298-333`.
- Deleted questions are not rejected here; they are caught at launch.

#### Launch
- `POST .../assessments/{id}/launch`; body `{locale?, deadline, stakeholderIds[≥1]}`. The server overrides `locale` with the UI language and sets `groupWeights` to `[]`, so any client-sent weights are ignored. Source: `src/app/api/materiality-assessment/assessments/[id]/launch/route.ts:14-17`, `src/lib/materiality-assessment/schemas.ts:87-98`.
- Validations in order (`src/models/materiality-assessment/assessments.ts:461-477`):
  1. Status must be draft, else 409 notDraft.
  2. At least one question, else 400 "Add at least one question before launching".
  3. Recipients are loaded at the same time as the question rows, so their errors win over the question errors below: empty list 400 "Select at least one stakeholder"; any id missing, in another org or soft-deleted 404 "Stakeholder not found". Duplicate ids are collapsed first. Source: `:467-470`, `:389-404`.
  4. All questions still exist (400 questionNotFound); none soft-deleted (409 "{n} question(s) in this assessment was/were deleted. Remove them before launching.", with `questionIds`).
  A soft-deleted assessment answers 404 before step 1 (`getInviteContext`, `:364-373`).
  5. Every question, its topic name, help text and option labels must exist in the launch locale, else 409 "{n} question(s) … not yet translated into {language}. Translate them before sending, so the whole survey is in one language." with `questionIds`. Source: `:335-362`.
- Ordered effects in one transaction (`:479-505`): set status active, `launched_at` = now, `deadline` = given day, `group_weights` = for each recipient group, the group's weight (from the group row); lock all the assessment's questions; insert one invitation per recipient (status pending, locale, token hash for version 1, group frozen).
- After commit: emails are sent after the response (see Communications). Result `{invited}`. Audit "Launched materiality assessment "…" to N stakeholders".
- The launch deadline is required (non-null) and must be today or later (not in dev/local), even if the draft had none.

#### Close
- `POST .../assessments/{id}/close`: status must be active (404 if missing, 409 "This assessment is not collecting responses" otherwise). Sets closed, `closed_at` = now, then recalculates results in the same transaction. Source: `src/models/materiality-assessment/assessments.ts:508-521`.

#### Auto-close (cron)
- `GET /api/cron/materiality-auto-close`, daily at 00:05 (`5 0 * * *`, per `inventory.md:741`). Selects every active, non-deleted assessment in all orgs whose deadline is before the current UTC date and closes each with the same routine. An assessment already closed or deleted in the meantime is skipped; other errors abort the run. Response message "Closed N materiality assessments past their deadline"; any thrown error is logged and answers 500 "Materiality auto-close failed" (an unset `CRON_SECRET` denies every caller). Source: `src/models/materiality-assessment/assessments.ts:523-544`, `src/app/api/cron/materiality-auto-close/route.ts:5-18`.

#### Reopen
- `POST .../assessments/{id}/reopen`: only closed, non-deleted, and deadline not passed (null deadline counts as not passed). Sets active, clears `closed_at`. Errors: missing 404; closed with past deadline 409 "The deadline has passed. Extend it in Settings before reopening."; not closed 409 "Only a closed assessment can be reopened". Results are not recalculated on reopen. Source: `src/models/materiality-assessment/assessments.ts:546-568`.

#### Recalculate results
- `POST .../assessments/{id}/recalculate` (UI: "Recalculate" in the actions menu for non-draft assessments). Requires a non-deleted assessment of the org; runs the scoring routine (see Calculations) and stores `results` and `results_at`. Result `{resultsAt}`. Source: `src/models/materiality-assessment/results.ts:119-139`, `src/app/(user)/materiality-assessment/_ui/assessment/AssessmentStateActions.tsx:70`.

#### Results and overview data
- Model `getResults` returns status, approach, threshold (from the column), `resultsAt`, and the stored topic scores joined with topic code, name (UI locale) and pillar, with no deleted filter on the assessment. The `results` API route does not use it; it returns the report data (see Report data below). Source: `src/models/materiality-assessment/results.ts:141-175`, `src/app/api/materiality-assessment/assessments/[id]/results/route.ts:6-17`.
- Overview stats: counts of live invitations by status plus the assessment fields. Source: `:177-229`.

#### Add invitations (after launch)
- `POST .../assessments/{id}/invitations`, body `{stakeholderIds[≥1], locale}` (locale defaulted to the UI language). Result `{invited}`. Source: `src/app/api/materiality-assessment/assessments/[id]/invitations/route.ts:20-56`.
- Rules (`src/models/materiality-assessment/invitations.ts:163-196`): assessment must be active (409 notActive) and its deadline not passed (409 "The deadline has passed. Extend it before sending invitations or reminders."); recipients must exist and be live; the translation check for the chosen locale applies. Stakeholders who already hold a live invitation (not revoked) are skipped silently. If a recipient's group has no entry in the assessment's frozen `group_weights`, the group's weight is merged in. Then invitations are inserted exactly as at launch. A previously revoked invitation of the same stakeholder is revived (same row, `revoked_at` cleared, locale updated, `send_error` cleared) and keeps its answers and its link version. Source: `src/models/materiality-assessment/assessments.ts:407-459`.

#### Remind
- `POST .../invitations/remind`, body either `{invitationIds[≥1]}` or `{pending: true}`. Result `{reminded}`. Source: `src/app/api/materiality-assessment/assessments/[id]/invitations/remind/route.ts:9-29`.
- Same active/deadline checks. Targets are live invitations whose status is not submitted (`pending: true` = all of them). For each: `reminder_count` + 1 and `reminded_at` = now are written immediately, then the reminder mail with the same link as the invitation is queued. Empty list returns nothing. Source: `src/models/materiality-assessment/invitations.ts:198-225`.

#### Resend with a new link
- `POST /api/materiality-assessment/invitations/{id}/resend`: invitation must be live (not revoked) else 404; assessment must be active and before deadline. `token_version` + 1, new `token_hash`, `send_error` cleared (compare-and-set on the old version; a concurrent resend gives 404). The old link stops working. An "invite" mail is sent. Source: `src/models/materiality-assessment/invitations.ts:227-254`. Status is not checked, so a submitted invitation can also be resent (see quirks).

#### Revoke
- `DELETE /api/materiality-assessment/invitations/{id}`: allowed only if not submitted and not already revoked, else 404 "Invitation not found". Sets `revoked_at`. Answers already saved stay in the row. Revoked invitations drop out of counts and of the scoring denominator. Source: `src/models/materiality-assessment/invitations.ts:256-267`, `src/models/materiality-assessment/results.ts:53-61`.

#### List invitations / view one stakeholder's answers
- `GET .../assessments/{id}/invitations?status&groupId&q&page&pageSize` (pageSize 1-100, default 25; `q` matches name or email by `LIKE`), ordered by stakeholder name; includes revoked rows, and flags a deleted stakeholder. Source: `src/app/api/materiality-assessment/assessments/[id]/invitations/route.ts:12-38`, `src/models/materiality-assessment/invitations.ts:94-160`.
- Answers view (page `/materiality-assessment/responses/[invitation]`): returns each assessment question in survey order with topic, dimension, type, text, options (label and score) and the stored answer; questions missing from the library are skipped. Source: `src/models/materiality-assessment/invitations.ts:269-338`.

#### Client question library
- `GET /api/materiality-assessment/questions?pillar&topicId&frameworkId&q&scope(all|growlity|custom)&deleted&page&pageSize(≤100, default 20)`. An org sees only questions that are universal or linked to one of its ISIC "ancestors" (see Calculations), from org 0 and its own org. A bank question that is a copy of one of the org's own live questions is hidden so the org sees it once. Ordered by topic sort order then id. Source: `src/app/api/materiality-assessment/questions/route.ts:12-36`, `src/models/materiality-assessment/questions.ts:63-192`.
- Frameworks shown for a question are the union of the topic's and the question's references.

#### Create / update / delete / restore a client question
- Create `POST .../questions`; update `PATCH .../questions/{id}`; delete `DELETE`; restore `POST .../questions/{id}/restore`. Source: `src/app/api/materiality-assessment/questions/route.ts:38-62`, `src/app/api/materiality-assessment/questions/[id]/route.ts:11-60`.
- Inputs (`src/lib/materiality-assessment/schemas.ts:30-53`): topicId, type, text (per locale, 1-2000 each), helpText (nullable), frameworks `[{code, ref}]` (code ≤16, ref ≤100 or null), options `[{id?, label per locale ≤255, score 0-10 or null}]`. Server forces `sourceLocale` = UI locale, `isUniversal` = true, `isicCodes` = [].
- Validations: text must exist in the source locale ("Enter the text in its original language"); choice types need ≥2 options ("Add at least two options"); non-choice types must have none ("Only choice questions can have answer options"); score 0-10 ("Score must be between 0 and 10"); a non-universal question needs ≥1 ISIC code. Model checks: topic exists and is live (400 "This topic isn't in the Growlity list."), frameworks live (400), ISIC codes exist (400 "Sector or industry not found"). Source: `src/models/materiality-assessment/questions.ts:430-450`.
- Ordered rules on save (one transaction, row locked FOR UPDATE on edit): unknown id → 404; option ids assigned (see Data); if the question is locked and type, dimension or option scores changed → 409 "This question is used in a launched assessment. Turn it off and add a new one to change its type, dimension or scores."; `dimension` is recomputed (financial iff the question's own framework refs include `CSRD`, else impact); `reviewed_locales` updated (see Translation); `translated_hash` reset to null; classification links deleted and re-inserted; on create a code is generated (see below). Source: `:452-515`, `:333-362`.
- Code generation: prefix `C-` (client) or `G-` (bank) + pillar code (ENV, SOC, GOV, ECO) + `-`; number = highest existing number with that prefix for that org, counting deleted rows, + 1, zero-padded to 3. Source: `:318-330`.
- Delete sets `deleted_at` (kept if already set); unknown → 404. It does not remove the question from draft assessments (caught at launch). Restore fails with 409 `Restore "{topic}" first.` if the topic is deleted. Source: `:518-540`.
- After create/update, if the org has `translation` feature, machine translation to other languages runs after the response. Result includes `translationPending: true`.

#### Import client questions
- `POST /api/materiality-assessment/questions/import`, body `{rows: [...]}`: 1 to 1000 rows (else 400 "The file has no rows to import" / "The file has more than 1000 rows"). Each row is validated with the question schema, forced to org-own settings (universal, source locale = UI locale). Invalid rows are skipped with a reason; rows whose topic, framework or ISIC code is unknown are skipped with reason `unknownCode`. Valid rows are inserted in one transaction with generated codes per pillar and sector links. Result `{created, ids, skipped:[{row, reason}]}` (row = index in the file). Source: `src/models/materiality-assessment/questionImport.ts:18-110`, `src/app/api/materiality-assessment/_lib.ts:14-52`.

#### Stakeholders
- List `GET .../stakeholders?groupId&q&deleted`: live (or deleted) stakeholders of the org, ordered by name, with group name and number of invitations. Source: `src/models/materiality-assessment/stakeholders.ts:59-100`.
- Create `POST`: group must be a live Growlity group or the org's (404 "Stakeholder group not found"); email already live in the org → 409 "A stakeholder with this email already exists"; if a deleted row with that email exists it is restored with the new name and group (audit action restore). Source: `:121-146`, `src/app/api/materiality-assessment/stakeholders/route.ts:27-47`.
- Update `PATCH /stakeholders/{id}`: group check as above; email may not equal any other row's email, deleted rows included (409); only live rows can be edited (404). Source: `:148-170`.
- Delete: sets `deleted_at` and, in the same transaction, revokes every unsubmitted, unrevoked invitation of that stakeholder. Submitted answers keep counting. Source: `:172-193`.
- Restore: 404 if not deleted; 409 `Restore "{group}" first.` if the group is deleted. Source: `:195-208`.
- Import `POST /stakeholders/import`: 1-1000 rows; each validated alone; duplicate email within the file → skipped `duplicateInFile`; unknown group → `required`; email already live → `emailTaken`; accepted rows inserted in one statement, with a duplicate key (a deleted row) restoring it with the new name and group. Result `{created, skipped}`. Audited only if something was created. Source: `:215-285`, `src/app/api/materiality-assessment/stakeholders/import/route.ts:6-29`.
- History `getStakeholderHistory`: every invitation of the stakeholder (all assessments), newest first. Source: `:287-326`.

#### Reference lookups
- `GET .../frameworks`, `.../topics`, `.../stakeholder-groups`, `.../classifications` (children of a parent, or sectors when no parent) feed the client pickers. Source: `src/models/materiality-assessment/classifications.ts:22-31`, `inventory.md:215-228`.

#### Report data, Word report and PDF
- `GET .../assessments/{id}/results` returns JSON `{assessment, topics, groups, coverage}` built by `getReportData` (the same data the report uses). Source: `src/app/api/materiality-assessment/assessments/[id]/results/route.ts:6-17`.
- `GET .../assessments/{id}/report` returns the Word file (max 150 s). Source: `src/app/api/materiality-assessment/assessments/[id]/report/route.ts:25-50`. Rules:
  1. `locale` query param if supported, else UI locale.
  2. Not ready → 409 "The report is available once the survey is closed and its deadline has passed." (`reportReady`: status closed and (no deadline or deadline strictly before today UTC)). Source: `src/lib/materiality-assessment/reportReady.ts:5-7`.
  3. No submitted response or no scored topics → 409 "The report is available once the assessment has received at least one response."
  4. Build the document and answer with a `.docx` attachment named `Materiality-Report-{org}-{financialYear}-{locale}.docx`, whitespace and `\/:*?"<>|` replaced by `-`.
  5. Any other failure → 500 "The report could not be generated. Please try again."
- PDF `POST .../assessments/{id}/report/pdf` (max 60 s): body is the Word file the browser already holds. An optional `locale` query parameter (supported value, else UI language) chooses the footer language only. Ready check as above (409 reportNotReady), using `getAssessment`, which does not filter deleted assessments; the body must be ≤ 20 MB and start with "PK" else 400 "The PDF could not be created. Please try again."; the file is rendered to A4 pages in a headless browser (no network access), with the footer text "Confidential · Page x of y", and returned as `application/pdf`. It never rebuilds the report or calls AI again. Source: `src/app/api/materiality-assessment/assessments/[id]/report/pdf/route.ts:18-94`.

### Survey operations (stakeholder, token link)

#### Open survey
- Page `/survey/materiality/{token}`; model `getSurveyByToken`. Token is hashed (SHA-256) and matched against `ma_invitations.token_hash`. Source: `src/models/materiality-assessment/survey.ts:50-78`, `src/lib/materiality-assessment/tokens.ts:12-14`.
- State rules (`:81-86`), checked in this order:
  1. Revoked invitation or deleted assessment → `invalid` ("Link not valid").
  2. Invitation submitted → `submitted` ("Already submitted"), shown even after the assessment is closed.
  3. Assessment not active, or deadline passed → `closed` ("Survey closed", "{org} has closed this survey. Thank you for your interest.").
  4. Otherwise `open`.
  Unknown or replaced tokens give `invalid` too.
- On first open, status moves pending/sent → opened. Returns org name, stakeholder name, title, intro message, deadline, saved answers, and the questions in the invitation's locale with required flag, text, help, topic, pillar and options (labels only; scores are never sent). A question missing from the library is left out. Source: `src/models/materiality-assessment/survey.ts:137-173`, `:89-135`.

#### Save draft / submit
- `PUT /api/materiality-survey/{token}/answers`, body `{answers: {questionId: value|null}, submit: boolean}`; request body ≤ 256 KB (413 "This is too long" by content-length). Source: `src/app/api/materiality-survey/[token]/answers/route.ts:11-13`, `:18-71`.
- Value shapes: number (rating, boolean, single choice), array of ≥1 integers (multi choice; "Select at least one option"), string ≤5000 (text), or null to clear. Keys must be digits. Source: `src/lib/materiality-assessment/schemas.ts:100-110`.
- Rules in order (`src/models/materiality-assessment/survey.ts:191-278`):
  1. Token unknown → `invalid` (404 "This survey link is not valid. Please use the link from your most recent email.").
  2. State not open → `closed` (409 "Survey closed"), `submitted` (409 "Already submitted"), or invalid (404).
  3. Any answer key not a question of the assessment → 400 "This answer is not valid for the question" with `questionIds`.
  4. Non-null answers are type-checked against the stored question: rating must be 1-5; boolean 0 or 1; single choice an existing option id; multi choice non-empty, no duplicates, all existing option ids; text a string (an empty string is valid). Failure → 400 same message with `questionIds`. The question rows are read with `org_id in (0, org)` and dereferenced without a null check (`:218`), so an assessment question missing from the table would give a 500; soft deletes make this unreachable.
  5. On submit only: after merging with saved answers, every required question must have a value that is not null and not blank text; otherwise 400 "{n} required question(s) is/are not answered" with `questionIds`.
  6. Write: answers merged into the stored JSON (nulls delete keys), status `in_progress` (draft) or `submitted` with `submitted_at` = now; the UPDATE applies only while status ≠ submitted and not revoked.
  7. On submit, in the same transaction: recalculate the assessment's results and record an audit entry "{name} submitted "{title}"" with the stakeholder as actor.
  8. If the UPDATE matched nothing (double submit or revoke in between): answers `submitted` if now submitted, else `invalid`.
- Success: `{submitted}`; message is "Thank you" on submit, empty for drafts.
- Deadline handling: the survey accepts answers through the whole deadline day (UTC), because "passed" means deadline < current UTC date. Source: `src/models/materiality-assessment/assessments.ts:84-85`.
- The assessment status is deliberately not re-checked inside the write (a lock-order deadlock would occur); a submit racing with a close may still be accepted. Source: `src/models/materiality-assessment/survey.ts:237-239`.

#### Survey preview (org admin)
- Page `/survey/materiality/preview/{ref}`; `getSurveyPreview` returns the same content in the assessment's default locale for a non-deleted assessment of the org; nothing is recorded. Banner: "Preview: this is the survey exactly as stakeholders see it. Nothing you enter here is saved." Source: `src/models/materiality-assessment/survey.ts:280-308`, `src/messages/en/materialityAssessment.json:1051-1054`.

### Admin operations (Growlity staff)

All under `/api/admin/materiality-assessment`; GET needs `materiality_assessment.view`, anything else `.manage`. Source: `src/lib/materiality-assessment/routeAuth.ts:32-36`.

- **Question bank** list (`GET /questions`, filters sector, subSector, pillar, topicId, framework, q, paging) and create (`POST`): bank questions use org 0; the form may set `isUniversal` and ISIC codes (a non-universal question needs ≥1). After create, translation to the other 13 languages always runs. Detail, update, delete, restore at `/questions/{id}`, `/questions/{id}/restore`; same rules as client questions (locking, code generation `G-…`). The list shows per question: who it is shown to (universal or ISIC codes), number of languages, and a "stale" flag (stored hash differs from the current source text hash). Filtering by ISIC code matches codes below it by prefix, and for a division or narrower code also codes above it (parents). Source: `src/app/api/admin/materiality-assessment/questions/route.ts:21-50`, `src/models/materiality-assessment/questions.ts:101-137`, `:194-242`.
- **Question import** (`/questions/import`): same row rules as the client import but ISIC sectors and universality come from the file. Source: `src/models/materiality-assessment/questionImport.ts:27`.
- **Client questions** (`GET /org-questions?orgId&topicId&copied&page&pageSize`): every org's live custom questions, newest first, in English with the client's original text, "has English" and "translation pending" flags, and the id of the bank copy if any; a client filter lists orgs that have written a live question. Source: `src/models/materiality-assessment/questions.ts:244-316`.
- **Copy to bank** (`POST /org-questions/{id}/copy`, body `{isUniversal, isicCodes}`): copies a client question into the bank as a new org-0 row with a new `G-` code, `source_locale` = en, sources and option data copied, and the client's authored language marked reviewed so machine translation never overwrites it. Fails: unknown or deleted → 404; already copied → 409 "This question is already in the Growlity library." (with the existing id); no English text → 409 translationMissing; unknown ISIC code → 400. The client's row is unchanged. Source: `src/models/materiality-assessment/questions.ts:542-626`.
- **Topics** (`GET/POST /topics`, `GET/PATCH/DELETE /topics/{id}`, `POST /topics/{id}/restore`). Body (create and update, `topicSchema`): `code` `^[a-z0-9_]{2,64}$`, `pillar`, `sourceLocale`, `name` per locale 1-255 (source locale required: "Enter the text in its original language"), `shortName` per locale ≤100 or null, `description` per locale ≤2000 or null, `frameworks` `[{code, ref}]`. Rules: cited frameworks must all be live (400 "This framework isn't in the Growlity list."); create with the code of a live topic 409 "Another topic already uses this code"; create with the code of a deleted topic restores that row (keeps its `sort_order`, overwrites every field, `deleted_at` cleared, result `restored: true`, audit action `restore`); otherwise `sort_order` = max + 1. Update: 404 if the id is missing or deleted; the code may change but must not equal any other topic's code, deleted ones included (409); `pillar` may change (existing question codes keep their old pillar prefix). Both reset `translated_hash` to null and queue machine translation after the response; result `{id, translationPending: true}`. Delete blocked while any live question of any org uses it (409 "This topic still has questions. Delete or move them first."); delete of a deleted or unknown id 404. Restore needs only that the row exists (404) and does not re-check its frameworks. GET list: `?deleted`, ordered by `sort_order`, `id`, translated to the admin's UI language, not paged; GET one returns the raw 14-language JSON plus `reviewedLocales`, `pending`, `stale`. Source: `src/models/materiality-assessment/topics.ts:46-220`, `src/app/api/admin/materiality-assessment/topics/route.ts:9-42`, `.../topics/[id]/route.ts:10-59`.
- **Frameworks** (`GET/POST /frameworks`, `GET/PATCH/DELETE /frameworks/{code}`, `POST /frameworks/{code}/restore`). Create body: `code` `^[A-Z][A-Z0-9_]{1,15}$` ("invalidCode"), `name` 1-100 trimmed, `description` per locale 1-2000 or null (if present it must contain the source locale), `sourceLocale`, `sortOrder` integer 0-32767 optional. A live code 409 "Another framework already uses this code"; a deleted code is restored with the new name, description, source locale, recomputed reviewed locales and null `translated_hash`, and the old sort order unless one is sent; a new row gets `sortOrder` or max + 1. Update has the same body without `code` (the code never changes) and 404 for missing or deleted. Delete blocked while any live topic or any live question of any org cites the code (409 "Topics or questions still cite this framework. Remove it from them first."). Restore needs only that the row exists. List `?deleted`, ordered by `sort_order`, `code`, not paged. Audit rows use `objectId` 0 and name the code in the summary. Source: `src/models/materiality-assessment/frameworks.ts:18-154`, `src/app/api/admin/materiality-assessment/_lib.ts:56-75`, `.../frameworks/route.ts:8-43`, `.../frameworks/[code]/route.ts:9-59`.
- **Classifications** (`GET /classifications`, `GET/PATCH/DELETE /classifications/{code}`, `POST /classifications/{code}/restore`; there is no create). List query: `parent` ≤4 chars, `level` (sector, sub_sector, industry_group, industry_class), `q` ≤100 (matches code prefix or name containing the text, `%` `_` `\` escaped), `deleted`, `page`, `pageSize` ≤100 default 25; ordered by `sort_order`, `code`; returns code, level, parentCode, name, sourceLocale, translationPending. Update body `{name: per-locale 1-255, sourceLocale}` with source text required; only live rows (404); resets `translated_hash`, recomputes reviewed locales and queues translation. Delete hides the code from pickers only (existing links keep working); restore needs only that the row exists. Source: `src/models/materiality-assessment/classifications.ts:133-233`, `src/app/api/admin/materiality-assessment/classifications/route.ts:7-25`, `.../classifications/[code]/route.ts:12-70`.
- **Question bank detail** (`GET/PATCH/DELETE /questions/{id}`, `POST /questions/{id}/restore`) work on org-0 rows only (an org question id answers 404); GET returns the raw JSON (all 14 languages, options with labels per language, `isicCodes`, `locked`, `pending`, `stale`). Update uses the same save rules as client questions (locking, dimension recomputed, code kept). Result of create and update `{id, translationPending: true}`. Bank list filters (`GET /questions`): `sector` or `subSector` (≤4 chars; `subSector` wins), `pillar`, `topicId`, `framework` (≤16), `q` ≤200 (matches question text in the admin language or code), `deleted`, `page`, `pageSize` ≤100 default 25; rows ordered by topic sort order then id. A sector letter matches questions linked to any code whose first two digits are a division of that sector. Source: `src/models/materiality-assessment/questions.ts:63-242`, `src/app/api/admin/materiality-assessment/questions/route.ts:10-33`, `.../questions/[id]/route.ts:10-59`.
- **Admin audit entries** are written under org 0 with the staff member as actor (module `materiality`): create, update, delete, restore, import (source `bulk_import`, summary "Imported N questions into the Growlity bank, skipped M"), copy ("Copied client question {id} into the Growlity bank as {code}") and translate. Source: `src/app/api/admin/materiality-assessment/_lib.ts:49-54`, `.../questions/import/route.ts:23-30`, `.../org-questions/[id]/copy/route.ts:28-34`.
- **Import** (`POST /questions/import`) answers `{created, skipped, translationPending: created > 0}` and translates the new rows one after another after the response. Source: `src/app/api/admin/materiality-assessment/questions/import/route.ts:11-35`.
- **Copy body** (`POST /org-questions/{id}/copy`): `{isUniversal, isicCodes[]}` with each code ≤4 chars; non-universal needs ≥1 code (validation key `selectSector`, same as the question form). The bank copy keeps the client's topic, dimension, type, texts, options, labels and frameworks, is not locked, and the reviewed list becomes the client's reviewed languages plus the client's source language. Source: `src/app/api/admin/materiality-assessment/org-questions/[id]/copy/route.ts:9-14`, `src/models/materiality-assessment/questions.ts:571-615`.
- **Stakeholder groups** (`GET /stakeholder-groups`): read-only list of the five tiers with weight, influence and stakeholder counts. Source: `src/models/materiality-assessment/stakeholderGroups.ts:18-51`.
- **Stakeholder groups** list route: `GET /stakeholder-groups` only; there is no write route.
- **Translations** (`GET /translations`, `PUT /translations/{table}/{id}`): see Translation below.

### Translation (shared content)

- Tables and translated columns: `ma_isic_classifications.name`, `ma_topics.name/short_name/description`, `ma_frameworks.description`, `ma_questions.text/help_text/option_labels`, `ma_stakeholder_groups.name`. Source: `src/lib/materiality-assessment/translation.ts:11-17`.
- Machine translation (`translateRow`) runs after a save response. Targets are all supported locales except the source locale and the row's `reviewed_locales`. Protected terms (framework codes and names, ESRS, ICT, ISIC and a glossary) are kept as they are; each result is checked and any failed check discards that language. Writes are guarded: nothing is written if the source text changed meanwhile or a target became the source or a reviewed language. `translated_hash` (SHA-256 of the source fields) is set only if all languages succeeded, so a partial failure leaves the row pending or stale. Source: `src/lib/materiality-assessment/translation.ts:44-126`.
- Reviewed locales: when a save changes the text of a non-source language relative to the stored row, that language is added to `reviewed_locales`; the old source language also becomes reviewed when the source moves; the new source is removed from the list. Source: `src/models/materiality-assessment/topics.ts:28-44`.
- Coverage (`GET /translations?entity=<table>`; `entity` is one of the five table names above, omitted = all five; optional `locale`, `state` (stale or missing; requires `entity` and `locale`, else 400 with validation key `required`), `page`, `pageSize` ≤100 default 25; response `{coverage: {table: {total, pending, locales}}, fix}`): for the live Growlity rows (org 0 for questions and groups), per locale counts of complete, missing, stale and reviewed rows, plus total and pending. A row is `missing` in a locale if any column that has source text lacks that locale; `stale` if all present but the stored hash differs from the current source hash; the source locale is always complete. Source: `src/models/materiality-assessment/translationCoverage.ts:33-65`.
- Rows to fix lists missing or stale rows per locale, 1-based paging. Source: `:88-125`.
- Manual edit `PUT /translations/{table}/{id}` body `{locale, fields}`: at least one column (unknown columns are rejected), each text trimmed, 1-2000 chars (names 255, short names 100); `option_labels` is `{optionId: label}` with digit-only keys and each label 1-2000 (the question form allows only 255); only a live row whose source language differs from `locale` matches (questions and groups: org 0 only); the edited language is added to `reviewed_locales`; the source locale cannot be edited here; no match → 404. Audit action `translate`. Source: `src/app/api/admin/materiality-assessment/translations/[table]/[id]/route.ts:12-55`, `src/models/materiality-assessment/translationCoverage.ts:129-153`.

### Communications

Invitation and reminder emails are sent after the response, grouped by invitation locale, in batches of 10 in parallel. Source: `src/lib/materiality-assessment/emails.ts:26`, `:107-125`.

| Kind | When | Subject (en) | Heading (en) |
|---|---|---|---|
| invite | Launch, add invitations, resend with a new link | "{org} would like your view on sustainability priorities" | "Your view matters" |
| reminder | Remind | "Reminder: {org} is waiting for your view" | "A quick reminder" |

Body content in order: "Sent on behalf of {org}"; heading; "Dear {name},"; body ("{org} is running its materiality assessment "{title}" and would like to know which sustainability topics you think matter most." for invites; "You have not yet completed the survey "{title}" from {org}. Your answers are saved if you have already started." for reminders); for invites only, the assessment's intro message in a quoted block; "Please respond by {date}." when the assessment has a deadline (long date in the recipient's locale, read at UTC midnight so the day never shifts); a button "Open the survey" / "Continue the survey" linking to `{app_url}/survey/materiality/{token}`; footer "This link is personal. Please do not forward it." All text is HTML-escaped. Source: `src/lib/materiality-assessment/emails.ts:28-69`, `src/messages/en/materialityAssessment.json:1064-1082`.

The link token is `base64url(HMAC-SHA256(secret, "{assessmentId}.{stakeholderId}.{version}"))`; the database stores only its SHA-256. The same token can be regenerated for reminders; raising `token_version` retires an old link. Needs the server secret `MA_SURVEY_TOKEN_SECRET`; missing → error. Source: `src/lib/materiality-assessment/tokens.ts:5-10`.

Send results (`recordResults`): for each sent invite, `sent_at` = now, `send_error` cleared, and status pending → sent (never moves an opened or later status back). For sent reminders `send_error` cleared. For failures the error text (first 255 chars) is stored in `send_error` and logged. A failed result write does not stop remaining batches. Source: `src/lib/materiality-assessment/emails.ts:71-104`, `:117-121`.

Mail delivery uses the shared mail utility (`_platform/notifications.md`, `_platform/integrations.md`).

### Deadlines (summary)

- A deadline is a calendar day (UTC). The survey is open through the whole day; it is "passed" the next UTC day. Source: `src/models/materiality-assessment/assessments.ts:84-85`.
- The cron closes active assessments after the deadline day; manual close is possible any time.
- Sending invitations, reminders or new links after the deadline fails (409); the admin must extend the deadline first (only deadline and intro can be edited after launch).
- Reopen needs a deadline that is not passed.
- The report becomes available the day after the deadline (`reportReady`).
- Past deadlines are accepted only when `APP_ENV` is `development` or `local`. Source: `src/lib/materiality-assessment/schemas.ts:13-15`.
- The dashboard shows days left: whole days from today (UTC) to the deadline day, for active assessments only; negative shows "overdue", zero "due today". Source: `src/app/(user)/materiality-assessment/_ui/overview/OverviewPage.tsx:83-84`, `.../DashboardKpis.tsx:23-30`.

## Calculations

All scoring is in `src/lib/materiality-assessment/scoring.ts`, called by `recalculate` (`src/models/materiality-assessment/results.ts:44-117`). It runs on close, on auto-close, on every survey submission and on manual recalculate. Launch and reopen do not run it.

### Inputs

- Approach (`single` or `double`).
- Groups: for every live (non-revoked) invitation, its frozen group; each group's `invited` = number of live invitations in it, `weight` = the fixed tier weight from the code (5/4/3/2/1), not the stored row or `group_weights`. Invitations whose group code is not one of the five tiers are ignored. Source: `src/models/materiality-assessment/results.ts:53-81`.
- Questions: those in the assessment's list, with `org_id` in (0, org): topic, dimension, type, option scores.
- Respondents: only invitations with status `submitted`, with group and answers.

### F1. Is an answer "Yes"? (`isPositive`)

| Type | Yes when | Not scorable (null) when |
|---|---|---|
| boolean | value = 1 (0 = No) | value not a number |
| rating | value ≥ 3 | not a number |
| single_choice | option's score ≥ 5 | not a number, unknown option or option score null |
| multi_choice | mean of the chosen options' scores (ignoring null scores) ≥ 5 | not an array, or no chosen option has a score |
| text | never | always |

Source: `src/lib/materiality-assessment/scoring.ts:57-74`, threshold `src/lib/materiality-assessment/codes.ts:55`. Not-scorable answers are skipped: they do not count as Yes or No.

### F2. Weighted score of one question for a set of groups

```
score = ( Σ over invited groups g of  (Yes_g ÷ invited_g) × weight_g )  ÷  ( Σ over invited groups g of weight_g )  × 10
```

- Only groups with `invited > 0` take part. If their total weight is 0 or there are none, the score is null.
- The denominator `invited_g` counts everyone invited in the group, so a person who did not answer counts as not Yes.
- A question for which no respondent gave a scorable answer is excluded from scoring entirely (it counts neither as 0 nor in averages).
- Source: `src/lib/materiality-assessment/scoring.ts:84-90`, `:96-118`.

### F3. Topic scores

For each topic that has at least one question in the assessment (after filtering, below):

- Single approach ignores questions with dimension `financial` before everything else. Source: `:94`.
- `overall` = mean of the question scores of all scored questions of the topic (null if none).
- `impact` = mean of the scored `impact` questions; if there are none, `overall` stands in. Source: `:132`.
- `financial`:
  - single approach: null.
  - double approach: mean of the scored `financial` questions; if there are none, fallback = F2 computed only over the invited groups with code leadership, senior or middle, where each group's Yes ratio is `(Σ over the topic's scored questions of Yes_g) ÷ number of scored questions ÷ invited_g` (impact questions included). Null if there are no scored questions or no such group invited. Source: `:135-141`, `:51-52`.
- `priority` is taken from `overall`:

| overall | priority |
|---|---|
| null | low |
| ≥ 8.5 | critical |
| ≥ 7.5 | high |
| ≥ 6 | medium |
| otherwise | low |

Source: `:76-82`.
- `isMaterial`: double → impact ≥ 5 **or** financial ≥ 5; single → impact ≥ 5. Null scores are never material. `overall` plays no part. Source: `:146`, `:156`.
- `respondentCount` (`n`) = distinct respondents who gave a scorable answer to at least one scored question of the topic. Source: `:147-148`.
- Group breakdown: the same computation with only that group in the group list, for every invited group (impact, financial, n). Note that the group-level financial fallback only exists when the group is leadership, senior or middle. Source: `:158-163`.

Further behaviour of the routine (`src/lib/materiality-assessment/scoring.ts:92-166`, `src/models/materiality-assessment/results.ts:63-71`):

- In a double assessment a topic with only financial questions has `impact = overall` (the impact fallback), so impact equals financial.
- A topic that has questions but no scorable answer is still stored: all scores null, `priority` low, `n` 0, not material.
- In a single assessment financial questions are removed first, so a topic whose questions are all financial gets no result row at all.
- The question rows are read without a `deleted_at` filter, so a soft-deleted question that is still on the assessment keeps scoring.
- Group rows exist only for groups with at least one live invitation, and a topic's `groups` map holds one entry per such group even when it scored null.

Stored result shape per topic: `{id, impact, financial, overall, priority, material, n, groups: {groupId: {impact, financial, n}}}`, saved with `results_at` = now. Source: `src/models/materiality-assessment/results.ts:98-116`.

No rounding is applied in storage. Display rounds to 1 decimal (UI `maximumFractionDigits: 1`; report `minimumFractionDigits: 1, maximumFractionDigits: 1`). Source: `src/app/(user)/materiality-assessment/_ui/results/TopicTable.tsx:31`, `src/server/docx/materiality-report/index.ts:86`.

**Worked example 1 (double approach, mixed dimensions).** Topic T has Q1 and Q2 (impact, boolean) and Q3 (financial, boolean). Invited: Leadership 2 people (A, B), Junior 1 person (C). All three submit.

- Q1: A Yes, B No, C Yes → Leadership 1/2, Junior 1/1 → (0.5×5 + 1×1) ÷ 6 × 10 = **5.833**.
- Q2: A Yes, B Yes, C No → (1×5 + 0×1) ÷ 6 × 10 = **8.333**.
- Q3: A No, B No, C Yes → (0×5 + 1×1) ÷ 6 × 10 = **1.667**.
- impact = (5.833 + 8.333) ÷ 2 = **7.083**; financial = **1.667**; overall = (5.833 + 8.333 + 1.667) ÷ 3 = **5.278** → priority **low** (below 6).
- Material: impact 7.083 ≥ 5 → **material** (double approach, either axis).

**Worked example 2 (financial fallback).** Same invited groups, but T has only Q1 and Q2 (both impact). Only Leadership is in the fallback set. Leadership Yes counts: Q1 = 1, Q2 = 2 → (1 + 2) ÷ 2 questions ÷ 2 invited = 0.75 → 0.75 × 5 ÷ 5 × 10 = **7.5**. So financial = 7.5 although no financial question exists.

**Worked example 3 (choice scoring).** Single-choice question, options 1 (score 8), 2 (score 2), 3 (no score). Answer 1 → Yes; answer 2 → No; answer 3 → skipped. Multi-choice answer [1,2] → mean(8,2) = 5 ≥ 5 → Yes; [2,3] → mean(2) = 2 → No; [3] → skipped. A rating of 1 or 2 is No, 3-5 is Yes.

**Worked example 4 (silence).** Leadership has 2 invited, only one answers Yes, the other never submits. Ratio = 1/2 → score 5.0, not 10.

### F4. Industry questions shown to an org (selection)

`getOrgClassification` builds the list of "ancestors" used to filter the library (`src/models/materiality-assessment/classifications.ts:69-120`):

1. Resolve the org's sector and sub-sector from its profile. If the sector is a real ISIC sector (not `LEGACY_*`) and a sub-sector is known: industry code is resolved from the org's industry (value, code or name match; a class beats a group with the same name; if several, the longest code). Ancestors = unique [sector, first 2 digits, first 3 digits, code] of the industry; with no industry, [sector, sub-sector, every industry group and class inside that division].
2. Else, an old sub-sector like `2029_other_chemical` provides a code whose division and parent sector are looked up; same ancestor rule.
3. Else a `LEGACY_*` sector expands to the divisions listed in `LEGACY_SECTOR_DIVISIONS` (e.g. `LEGACY_FB` → 10, 11, 12) plus all industries in them. Source: `src/lib/materiality-assessment/codes.ts:57-71`.

A question is visible if it is universal or linked to any ancestor code. An org with no classification sees only universal questions. A banner asks the org to update its classification if its profile is not on the ISIC list (`orgFollowsIsic`). Source: `src/app/(user)/materiality-assessment/layout.tsx:9-26`.

### F5. Report framework coverage

For each framework selected on the assessment: questions covering it (question's or its topic's references), topic count, and number of those topics that are material. Source: `src/models/materiality-assessment/reports.ts:177-190`.

### F6. Report ranking and group score

- Topics ranked by `overall` descending (null last), ties by name. A topic's position is its number in every table and in the matrix.
- Group score for a topic = its impact score, or in a double assessment the mean of impact and financial (nulls dropped). Top groups = those with the highest strictly positive value. Source: `src/server/docx/materiality-report/context.ts:52-59`, `src/server/docx/materiality-report/index.ts:87-90`, `:113-117`.
- Response rate = `submitted ÷ invited` as a whole percent (0 when nobody invited). Source: `src/server/docx/materiality-report/index.ts:110`.

**Worked example 5 (report rank/score).** Topics X overall 7.1, Y overall 7.1, Z overall 4.0 → ranked X, Y (alphabetical tie), Z, numbered 1, 2, 3. For a double assessment, group Leadership with impact 8.0 and financial 6.0 on X scores 7.0 for X.

### F7. Matrix layout

Axes: impact up (y), financial across (x) in a double assessment, both 0-10, with the material line drawn at the threshold, labels for four quadrants (double material, impact only, financial only, not material). Single assessments show a ranked impact view instead. Overlapping dots are spread: circles that would touch are drawn on a small grid around their true spot in rank order, and clusters that grow into neighbours merge and are laid out again; scores are unchanged. Gap between circle centres = 2×radius + 4. Source: `src/app/(user)/materiality-assessment/_ui/results/MaterialityMatrix.tsx:49-69`, `:119-120`, `src/lib/materiality-assessment/matrixLayout.ts:6-40`.

## Screens

Every client screen needs the OA (page redirect to `/` otherwise), sits inside a layout that shows an amber notice with a link to `/setting/organization` when the org's industry is not on the ISIC list, and respects the feature gates above. Source: `src/app/(user)/materiality-assessment/layout.tsx:7-27`.

| Route | Content and actions | States |
|---|---|---|
| `/materiality-assessment` | Redirects to `/dashboard` (`page.tsx:3`). | |
| `/materiality-assessment/dashboard` | Dashboard: year and assessment selectors, "New assessment" button, 4-step workflow strip (Stakeholders, Questions, Responses, Results; each marked done/current/todo), four KPI cards (stakeholders invited; responses with rate; material topics out of assessed topics plus count of critical/high-priority topics; deadline with days left/overdue/due today), analysis tabs and, for non-draft assessments, a responses table. | Empty: title, the four steps, and a button "New assessment" if the org has stakeholders else "Add stakeholder". Source: `.../_ui/overview/OverviewPage.tsx:22-119`, `.../DashboardKpis.tsx:18-66`. |
| Dashboard tabs | Include a heatmap of topics grouped by pillar, sorted by impact, with cells shaded ≥8.5, ≥7.5, ≥5, else neutral ("not assessed" when null; financial column only for double). Source: `.../_ui/overview/Heatmap.tsx:11-57`. | |
| `/materiality-assessment/surveys` | List of assessments (incl. deleted toggle) with status, deadline, counts. | |
| `/materiality-assessment/assessments/new` | Assessment form: title, financial year (FY 2015-16 up to the current calendar year, "FY {y}-{yy}", April-March convention), approach (single/double radio), frameworks (checkboxes; CSRD forced on for double and removed for single), deadline picker, intro message. Buttons: save as draft, or save and go to questions. Source: `.../_ui/assessment/AssessmentForm.tsx:33-40`, `:86-121`. | Field errors under fields; server issues mapped to fields. |
| `/materiality-assessment/assessments/{ref}` | Overview tab plus header with state actions: draft → "Launch"; active → "Close" (confirm); menu: Reopen (closed), Recalculate (non-draft), Delete (non-active, confirm); deleted → only "Restore". Tabs: questions, responses, results, settings. Source: `.../_ui/assessment/AssessmentStateActions.tsx:65-80`. | Deleted assessment is viewable. |
| `.../{ref}/settings` | Same form as create, editing; after launch shows "locked" notice and only deadline and intro can be saved (form sends only changed fields). Source: `AssessmentForm.tsx:89-97`, `:129-136`. | |
| `.../{ref}/questions` | Question builder: pick from library with pillar/topic/framework/sector filters, ordered selected list with a required toggle; add own question or import. Read-only after launch. | |
| `/materiality-assessment/library` | The org's question library with filters (pillar, topic, framework, scope all/Growlity/custom, search, deleted), create/edit/delete/restore of own questions, import. Passes whether the org has the translation feature. Source: `src/app/(user)/materiality-assessment/library/page.tsx:50`. | |
| `/materiality-assessment/questions import` | Spreadsheet import component (`QuestionImport.tsx`) posting rows to the import API. | Row-level skip reasons. |
| `.../{ref}/launch` | Recipient picker (stakeholders by group, select-all), deadline picker, intro message, summary of selected groups with weight and influence, confirm popup, submit. Language = current UI language. If there are no questions: amber banner "Add at least one question before launching" with a button to the questions tab. No stakeholders: message and button to add. Translation or deleted-question errors list the offending questions with code and text. On success toast "sent to N", redirect to responses. Validation in the page: recipients ≥1; deadline required and not past (unless allowed). Source: `.../_ui/launch/LaunchForm.tsx:62-105`, `:114-135`. | |
| `.../{ref}/responses` | Table of invitations with filters (status, group, search), response-rate card, actions per row: remind, resend new link, revoke, view answers; "Remind all pending"; "Invite more" popup (re-uses the recipient picker). | Send errors shown per row. |
| `/materiality-assessment/responses/{invitation}` | One stakeholder's answers, question by question. | 404 if the ref is invalid or the invitation is not the org's. |
| `.../{ref}/results` | Redirects to `/materiality-assessment/matrix?assessment={ref}`. Source: `.../results/page.tsx:5`. | |
| `/materiality-assessment/matrix` | Matrix, topic table (sortable by impact, financial, respondents; "material only" filter; expandable per-group scores; scores "—" when null; unscored topics sort last), group breakdown, gap analysis. Source: `.../_ui/results/TopicTable.tsx:26-41`. | |
| Gap analysis | For each material topic: frameworks covered (topic references among the assessment's frameworks) and missing; status covered (none missing), partial (some covered), gap (none covered). Empty message when no material topics. Source: `.../_ui/results/GapAnalysis.tsx:33-36`. | |
| `/materiality-assessment/stakeholders` | Directory with group and search filters, deleted toggle, add/edit form, delete/restore, per-person history, CSV-style import. | |
| `/materiality-assessment/stakeholders/groups` | Read-only list of the five groups with weight, influence and counts. | |
| `/materiality-assessment/activity` | Title "Activity" and the shared audit-log explorer fixed to module `materiality`, reading `/api/user/audit-logs` as the signed-in org admin. Source: `src/app/(user)/materiality-assessment/activity/page.tsx:5-15`. | |
| `/reports/materiality-assessment` | Picks the latest assessment (or the latest of `?year=`) from the org's list and redirects to its report page. Source: `src/app/(user)/reports/materiality-assessment/page.tsx:11-15`. | No assessment: card with the overview empty text and a button to `/materiality-assessment/assessments/new` (`:17-24`). |
| `/reports/materiality-assessment/{code}` | `code` is the assessment ref. Header (page title; subtitle "{company} · {financial year}") with year and survey filters, then the report preview, which renders the Word file in the browser; PDF is exported from the preview. Always freshly rendered. Source: `.../[code]/page.tsx:15-65`. | 404 if the ref does not decode, or the assessment is not in the org's launched list. Instead of the preview a card shows: assessment not closed → `report.viewer.notClosed` ("The report becomes available once this survey is closed and its deadline has passed. Close the survey from its page when you have collected the responses."); closed but before the day after the deadline → `report.viewer.beforeDeadline` with the long deadline date; no submitted response → `results.empty.noResponses`. |
| `/survey/materiality/{token}` | Public survey: header "A survey from {org}", deadline text, progress "{answered} of {total} answered", question palette (answered, pending, required left), required/optional flags, "What does this mean?" help, per-type inputs (rating 1-5, Yes/No, single, multi "select all that apply" with count, text), "Clear answer", autosave (Saving…, Saved {time}, "Could not save. Check your connection."), "Save and finish later", "Submit answers" with confirm ("You cannot change your answers after submitting."), "Go to first unanswered question", privacy note, success page "Thank you / Your answers have been sent to {org}.". State pages: invalid, closed, submitted. Source: `src/messages/en/materialityAssessment.json:1003-1063`, `src/app/survey/materiality/[token]/page.tsx:26`. | |
| `/survey/materiality/preview/{ref}` | Preview banner, no saves. | |

Admin screens. All are in English, sit in a side navigation, and require `materiality_assessment.view` (`requireAdminPermission` in the layout); the pages do not check `.manage`, so the write calls are what fail for view-only staff (403 "You don’t have access to manage Materiality Assessment"). Navigation order (`src/app/admin/materiality-assessment/_ui/AdminNav.tsx:18-26`): question library, import, topics, frameworks, stakeholder groups, client questions, translations; "Question library" stays inactive on the import page. Source: `src/app/admin/materiality-assessment/layout.tsx:5-17`.

| Route | Content and actions | States |
|---|---|---|
| `/admin/materiality-assessment` | Redirects to `/questions` (`page.tsx:4-5`). | |
| `/admin/materiality-assessment/questions` | Question bank table: code, text, topic with pillar label, dimension, type, "applies to" (universal, or division codes plus industry count), frameworks (union of topic and question codes), translation progress "{languages} of 14" with a Pending or Stale label, badges Locked and Deleted. Row actions: edit (link to `/questions/{id}`), delete with confirm; in deleted view only Restore. Header buttons: Import, Add question. Filters (URL params): search (debounced 300 ms) `q` ≤200; sector → sub-sector → industry cascading dropdowns (parameter `sector` holds the most specific code, ≤4); `pillar` (picking one clears `topic`); `topic` by topic code (list limited to the chosen pillar); `framework`; `deleted=1`; `page`; `pageSize` one of 10, 25, 50, 100 (default 25); invalid values fall back to defaults. Every filter change resets page. "Clear" appears when any filter is set. Source: `.../questions/page.tsx:13-61`, `.../_ui/questions/BankTable.tsx:36-177`, `.../_ui/questions/BankFilters.tsx:13-188`. | Empty: deleted view "no deleted" text; filtered "no results"; else the bank's empty text. Result count line above the table. |
| `/admin/materiality-assessment/questions/new`, `/questions/{id}` | Bank question form (`BankQuestionForm.tsx`, markup not read) posting to the bank question routes `POST /questions` and `PATCH /questions/{id}`. The data it sends is the question schema above (topic, type, source locale, text and help text per language, frameworks with refs, options with labels and scores, universal flag, ISIC codes). | Unknown id → 404 through the route message. |
| `/admin/materiality-assessment/questions/import` | Shared spreadsheet-import component in `admin` mode: sector and universality columns come from the file; rows posted as JSON to `/questions/import`; skipped rows listed with reasons. Source: `.../_ui/questions/BankImport.tsx:12-16`. | |
| `/admin/materiality-assessment/topics` | Client-loaded table: code, name, short name, pillar, frameworks (shown as "GRI 305" or "E1" depending on how the ref was written), edit and delete icons; Show/Hide deleted toggle; "Add topic" opens a popup form; delete confirm popup (server refuses a topic with live questions and its message is shown); deleted view shows Restore. Source: `.../_ui/topics/TopicsAdmin.tsx:24-227`. | Loading skeleton; empty text; "no deleted" text. |
| `/admin/materiality-assessment/frameworks` | Client-loaded table: code, name, description, edit and delete icons, Show/Hide deleted, "Add framework" popup, delete confirm (server refuses a cited framework), Restore in deleted view. Source: `.../_ui/frameworks/FrameworksAdmin.tsx:22-209`. | Loading skeleton; empty text; "no deleted" text. |
| `/admin/materiality-assessment/stakeholder-groups` | Read-only table of code, name, influence label and weight for the five tiers (org 0), in English. Source: `.../stakeholder-groups/page.tsx:10-47`. | |
| `/admin/materiality-assessment/org-questions` | Client questions table (read-only): per row org name, code, topic, pillar, dimension, type, original text and language, English text, pending-translation flag, created date, and either "Copy to library" or a link to the bank copy. Filters (URL): `client` (orgs that have written a live question), `topic` code, `copied` yes or no, `page`, `pageSize` 10/25/50/100 default 25. The copy popup shows the question, an "applies to" picker that starts as the client's most specific ISIC code (or Universal when the profile has none), and a Copy button disabled until universal or ≥1 code; a 409 "already copied" refreshes the list. Source: `.../org-questions/page.tsx:11-61`, `.../_ui/org-questions/CopyToLibraryPopup.tsx:20-75`. | Empty states from the filter component. |
| `/admin/materiality-assessment/translations` | Coverage matrix: one row per entity (questions, topics, frameworks, ISIC classifications, stakeholder groups) and one column per language; each cell shows "{complete} of {total}" (green when all complete), links "{n} missing" and "{n} stale" that open the rows-to-fix list, and "{n} reviewed"; the entity cell shows a "pending" count of rows whose `translated_hash` is null. Rows to fix (`entity`, `locale`, `state`, `page`, `pageSize` 10/25/50/100 default 10): per row code, "written in {language}" label, Reviewed label, and for each column the source text beside an input (one line for name and short name, multi-line otherwise, one input per option for option labels); a stale row starts from its current translation. Save posts to `PUT /translations/{table}/{id}` and refreshes. Source: `.../translations/page.tsx:11-49`, `.../_ui/translations/CoverageMatrix.tsx:29-89`, `.../_ui/translations/RowsToFix.tsx:49-196`. | "Nothing to fix" text when the list is empty. |

## Reports and exports

**Word report (`.docx`)**, built by `generateMaterialityReport`. Source: `src/server/docx/materiality-report/index.ts:69-176`.

- Page 1 cover (title, org, logo if any, AI-generated or palette background); page 2 contents; then sections numbered in order, each skipped if not applicable (the double-materiality section only for double assessments). Header "{org} · …", footer "Confidential · Page x of y", page borders in the logo's heading colour.
- Section order: Executive summary, About, Methodology, Stakeholders, Topics identified, Results, Matrix, Double materiality, Material topics (profiles for the top 10 material topics by rank), Material summary, Category analysis, Stakeholder priority, Key findings, Next steps, SDG mapping, Framework mapping, Conclusion, Appendices. Source: `src/server/docx/materiality-report/sections/index.ts:33-52`, `.../context.ts:19`.
- Number sources: all numbers come from stored results and live counts (`getReportData`): topic impact/financial/overall/priority/material/n and group scores from `ma_assessments.results`; invited and submitted counts by group and status from live invitations; framework coverage from F5; ISIC names, site names and logo from the org. The threshold printed is the constant 5 (formatted "5.0"), not the assessment's column. Source: `src/models/materiality-assessment/reports.ts:61-247`, `src/server/docx/materiality-report/index.ts:107-108`.
- Methodology section prints: topic and question counts, industry (last classification level) and framework names; group names with weights; launch and end dates (closed date, else deadline), responded/invited and response-rate; scoring text (plus dimensions text for double); the priority bands 8.5, 7.5 and 6.0; the material rule. Source: `.../sections/methodology.ts:6-47`.
- Results section table columns: #, Topic, Pillar, Impact, (Financial for double), Overall, Priority, Material; score "—" for null. Source: `.../sections/results.ts:4-39`.
- AI text: narratives and the cover artwork are generated by AI services in parallel (up to ~60 s and ~90 s); if narratives are unavailable or fail checks, sections print template text. Source: `src/server/docx/materiality-report/index.ts:119-123`, `.../context.ts:34`, `_platform/ai-features.md:26`.
- Section contents (each section is skipped only where stated; `src/server/docx/materiality-report/sections/*.ts`):
  - Executive summary: two AI paragraphs, or a template intro plus "{count} material at threshold"; an AI note when AI text is used; tiles (material topics, responded/invited, critical-or-high priority material topics, frameworks, topics per pillar); key findings (top material topic with impact and financial scores, response rate); the top 3 material topics by overall score (`executiveSummary.ts:7-53`).
  - About: purpose, five fixed objectives, and a details table: organisation, sector (classification names joined with " › "), sites (live sites, alphabetical), period, approach, frameworks, groups, dates (launch date to close date, else deadline) (`about.ts:5-31`).
  - Stakeholders: summary sentence, AI stakeholder insight, a per-group table (influence, weight, invited, responded, rate, top two topics by group score above 0), and a low-response note for groups under 50% (`stakeholders.ts:7-49`).
  - Topics identified: one table per pillar, material topics first, numbered by overall rank (`topicsIdentified.ts:5-35`).
  - Results: full table sorted by rank, financial column only for double (`results.ts:4-39`).
  - Matrix: scatter image for double (needs both scores; topics missing a score are left out), ranked bar images for single, pillar legend, axis and quadrant notes; "no topics" text when nothing can be plotted (`matrix.ts:31-80`).
  - Double materiality (double only): top 5 topics by impact and top 5 by financial, with rank numbers (`doubleMateriality.ts:9-34`).
  - Material topics: profile of the top 10 material topics by rank: pillar, priority, scores, question count, groups that scored it highest, standards (assessment frameworks it cites plus its SDGs), "why material" (AI text or template), per-group score table (`materialTopics.ts:6-70`, `context.ts:19`).
  - Material summary: material topics grouped by pillar with priority, overall and rank (`materialSummary.ts:4-26`).
  - Category analysis: per pillar topic count, share, material count and mean overall; pillar priority lines (AI or template) (`categoryAnalysis.ts:4-46`).
  - Stakeholder priority: topic × group matrix of group scores, cell shading by score (`stakeholderPriority.ts:4-25`).
  - Key findings: top three topics by overall, highest impact topic, highest financial topic (double), highest topic per pillar, and the group with the lowest response rate when rates differ (`keyFindings.ts:9-41`).
  - Next steps: fixed guidance text per priority level, with the material topics at that level (`nextSteps.ts:5-20`).
  - SDG mapping: fixed topic-code → SDG list for the material topics (`src/lib/materiality-assessment/sdgs.ts:7-52`); a topic without an entry (a client's own topic) shows "—" (`sdgMapping.ts:4-21`).
  - Framework mapping: material topics × assessment frameworks with covered, partial or gap status, then the framework coverage table (F5) (`frameworkMapping.ts:3-40`).
  - Conclusion: two AI paragraphs, or a template with counts and top three topics (`conclusion.ts:3-18`).
  - Appendices: group table, scoring bullets with the bands 8.5, 7.5 and 6.0 and the threshold, glossary of seven terms (`appendices.ts:5-39`).
- AI narrative contract: one JSON object with `executiveSummary` (2 paragraphs), `stakeholderInsight`, `topics` (one per profile topic code), `pillarPriorities` (one per pillar that has a material topic) and `conclusion` (2 paragraphs); each paragraph is a single line of 80-1800 characters. The model receives only pre-formatted evidence; any number in the output that does not appear in the evidence rejects the whole output and the template text is used. The request has a 60 s timeout and 5000 output tokens. Source: `src/server/ai/materiality-word-report/narratives.ts:46-158`, `src/server/docx/materiality-report/evidence.ts:8-63`.
- Cover artwork: an image prompt is built in code from the org's classification names and the logo palette; 1008×1424 pixels, medium quality, JPEG, 90 s timeout; skipped when `NODE_ENV` is `test`, no `OPENAI_API_KEY` is set, or the call fails (the designed cover is used). Source: `src/server/ai/materiality-word-report/coverArtwork.ts:4-50`.
- Language: report locale query param or UI locale. File name pattern above.
- Availability: only when closed and past the deadline day, and with at least one response and scored topics.

**PDF**: the Word file the browser has already built is rendered A4, one Word page per PDF page. Source: `src/app/api/materiality-assessment/assessments/[id]/report/pdf/route.ts:22-31`.

**On-screen exports**: stakeholder and question imports use client-parsed rows posted as JSON (no server-side file parsing in the routes). No CSV/Excel export of results was found in this module.

## Edge cases and quirks

| # | Observation | Verdict |
|---|---|---|
| 1 | Silence counts as "not Yes": an invited person who never answers lowers the score. | KEEP (stated design, `scoring.ts:23`) |
| 2 | Questions with no scorable answer are dropped from averages rather than counted as 0. | KEEP |
| 3 | Text answers are never scored; a text-only topic has no scores. | KEEP |
| 4 | Threshold is a stored column (1-9 allowed by the schema) but is forced to 5 on creation, not editable by PATCH, and scoring and the report use the constant 5. The matrix uses the column. | DECIDE: drop the column or make the threshold configurable everywhere. |
| 5 | `group_weights` and launch-time weight overrides exist in the schema, the launch UI, and the stored data, but the launch route discards client weights and scoring uses fixed tier weights. | FIX: remove unused override plumbing or implement overrides in scoring. |
| 6 | Financial fallback counts impact questions' Yes ratios and only leadership, senior, middle groups; a double topic with no financial question can be material through this fallback. | DECIDE (ported "as the original"). |
| 7 | `impact` falls back to `overall` when a topic has no impact question. | KEEP (documented original method). |
| 8 | Reopen does not recalculate; close, submit and manual recalc do. Results stay as of the last recalculation. | DECIDE |
| 9 | Revoked invitations drop out of the denominator, while submitted answers of deleted stakeholders stay. Revoking a submitted invitation is refused. | KEEP |
| 10 | Resend (new link) does not check status or submitted; a stakeholder who already submitted can be sent a fresh link and email. | FIX: refuse for submitted invitations. |
| 11 | Reminder counters are written before the mail is sent; a failed send still shows a reminder. | DECIDE |
| 12 | Survey write does not re-check the assessment status; a submit racing with close may be accepted after closing (documented deadlock avoidance). | KEEP (accepted risk). |
| 13 | The email template has an unused "The survey takes about {minutes} minutes" string (key `email.invitation.time`) that is never rendered. | FIX: remove or render. |
| 14 | A survey key `deadlinePassed` ("The deadline has passed, but you can still respond.") exists, yet a passed deadline makes the survey closed. | DECIDE (dead string or intended grace). |
| 15 | New-question types are restricted to Yes/No in the UI and docs (`NEW_QUESTION_TYPES`), but `questionSchema` and the survey accept all five types. | DECIDE: the rebuild must keep reading old rating/choice/text questions and their answers. |
| 16 | Client questions are always universal and sector-free; bank questions can be sector-linked. Copying a client question to the bank is one-way and leaves the client row; the client then sees only their own copy. | KEEP |
| 17 | Library "stale" and "pending" translation flags are computed in application code from a SHA-256 of the source fields, not in the database. | KEEP |
| 18 | Past deadlines are allowed in `development` and `local` environments only. | KEEP (test convenience). |
| 19 | Auto-close and deadline arithmetic use UTC; an org in another time zone sees the survey open "until midnight UTC". | DECIDE |
| 20 | Stakeholder emails are unique per org including deleted rows; re-adding a deleted email restores that row. | KEEP |
| 21 | A topic's code cannot change after creation (UI hint) but the update schema allows a code; model only blocks duplicates. | DECIDE |
| 22 | The financial dimension is derived from the question's own framework list containing CSRD, not from its topic or any manual setting. | KEEP |
| 23 | Deleting a question does not remove it from draft assessments; launch refuses until it is removed. | KEEP |
| 24 | Org-scoped questions fetched for scoring use `org_id in (0, org)`. | KEEP |
| 25 | Reports and results screens do not filter deleted assessments, so a deleted assessment's results remain viewable by id. | KEEP |

## Open questions

1. Which question types should the rebuild let admins create? The code restricts new questions to Yes/No (`src/lib/materiality-assessment/codes.ts:5-6`) but scoring, survey and storage support rating, choice and text.
2. Should the material threshold be configurable per assessment? Today the column holds 5, the matrix reads the column and the report prints the constant (quirk 4).
3. Are per-launch group weight overrides wanted? The launch form posts `groupWeights: []` and the route replaces the field (`src/app/api/materiality-assessment/assessments/[id]/launch/route.ts:16-17`).
4. Is a survey allowed after the deadline? The string `survey.deadlinePassed` says "you can still respond" but code closes it (`src/messages/en/materialityAssessment.json:1007`, `src/models/materiality-assessment/survey.ts:84`).
5. (Answered by review.) `group_weights` is written at launch and when a new group is invited later, returned by the overview stats (`src/models/materiality-assessment/results.ts:224`) and used by the report only as a fallback when a group is not one of the five tiers (`src/models/materiality-assessment/reports.ts:141`). Scoring never reads it (`results.ts:75-78`). The rebuild can drop it or keep it as an audit snapshot.
6. Not read in detail (independent review, 2026-12-12): the markup and field lists of the client question builder, library form and import component, stakeholder import and responses table, the admin bank question form (`src/app/admin/materiality-assessment/_ui/questions/BankQuestionForm.tsx`), topic and framework forms, and the survey page's section grouping. Their behaviour is taken from the models, routes and message keys they call. Compare against `src/app/(user)/materiality-assessment/_ui/**` and `src/app/admin/materiality-assessment/_ui/**`.
7. (Closed by review.) Admin routes for topics, frameworks, classifications, copy and translations were read line by line; see Operations.
8. (Partly closed by review.) The report sections, evidence builder, narrative contract and cover prompt are now documented. Still unread: the report layout engine, palette extraction, fonts, matrix image drawing, and the narrative text templates in the message files.
9. The legacy `materiality_*` tables (`_platform/data-model.md:118-131`): is any data still migrated or read? The only related script found is `src/scripts/migrations/run-materiality-surveys-sql.ts`, not examined.
10. Whether the cron schedule `5 0 * * *` in `vercel.json` is the live one was taken from `inventory.md:741`.
## Sources

- `src/lib/materiality-assessment/` — `codes.ts`, `scoring.ts`, `schemas.ts`, `routeAuth.ts`, `tokens.ts`, `refs.ts`, `emails.ts`, `translation.ts`, `matrixLayout.ts`, `reportReady.ts`, `errors.ts`
- `src/models/materiality-assessment/` — `assessments.ts`, `invitations.ts`, `survey.ts`, `results.ts`, `questions.ts`, `questionImport.ts`, `stakeholders.ts`, `stakeholderGroups.ts`, `topics.ts`, `frameworks.ts`, `classifications.ts`, `reports.ts`, `translationCoverage.ts`
- `src/app/api/materiality-assessment/**`, `src/app/api/admin/materiality-assessment/**`, `src/app/api/materiality-survey/[token]/answers/route.ts`, `src/app/api/cron/materiality-auto-close/route.ts`
- `src/app/(user)/materiality-assessment/**` (layout, `_ui/orgAdmin.ts`, `_ui/overview`, `_ui/assessment`, `_ui/launch`, `_ui/results`, `activity/page.tsx`), `src/app/(user)/reports/materiality-assessment/**`
- `src/app/admin/materiality-assessment/**` (layout, pages, `_ui/AdminNav.tsx`, `_ui/questions`, `_ui/org-questions`, `_ui/topics`, `_ui/frameworks`, `_ui/translations`), `src/app/api/admin/materiality-assessment/**`
- `src/server/docx/materiality-report/` (`index.ts`, `context.ts`, `evidence.ts`, all `sections/*.ts`), `src/server/ai/materiality-word-report/` (`narratives.ts`, `coverArtwork.ts`), `src/lib/materiality-assessment/sdgs.ts`
- Review log: `docs/spec/reviews/materiality.md`
- `src/lib/feature-access/routes.ts`, `src/lib/admin-access/routes.ts`
- `src/messages/en/materialityAssessment.json`
- Platform docs: `_platform/auth-and-permissions.md`, `_platform/data-model.md`, `_platform/ai-features.md`, `_platform/notifications.md`, `_platform/integrations.md`; `inventory.md`
