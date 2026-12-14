# Suppliers (Supplier Assessment)

Citations are relative to the main-dev snapshot (`D:/esgtech-maindev`, origin/main-dev d4a35ffd2). A bare file path means the whole file was read and the rule is spread through it. All examples are made up.

## Purpose

A client organisation invites its suppliers to answer a sustainability questionnaire (Pillars E/S/G → topics → questions). Answers are scored into a 0–100 score and a risk band. The client reviews, sets a level per answer, and sends corrective actions. The supplier answers actions with evidence and the client closes them. Growlity admins curate the shared question bank, topics, pillars and questionnaires, and can write questions for a single client.

Three actors, three UIs, one API family:
- Client UI `/supplier-assessment/*`, API `/api/supplier-assessment/*`.
- Supplier portal `/supplier/*`, API `/api/supplier-portal/*`.
- Growlity admin `/admin/supplier-assessment/*`, API `/api/admin/supplier-assessment/*`.

Also listed under this module: the ESG dashboard route `/api/esg-dashboard/environmental/supplier-env` (see Reports).

## Actors and permissions

See [_platform/auth-and-permissions.md](_platform/auth-and-permissions.md) (suppliers row, line 109) and [_platform/multi-tenancy.md](_platform/multi-tenancy.md).

| Actor | How identified | Source |
|---|---|---|
| Client org admin | role `org_admin` with an org id. Every client route uses `requireOrgAdmin`: 401 unauthorized, 403 `orgAdminOnly`. | `src/lib/supplier-assessment/routeAuth.ts:31-37` |
| Supplier user | role `supplier`; user active=1, not deleted, and a row in `sa_supplier_users` | `src/models/supplier-models/SupplierUser.ts:16` |
| Growlity admin | `authorizeAdminPermission("supplier_assessment.manage")` (401/403 taken from the authorization result). For `/api/admin/supplier-assessment`, GET needs `.view`, any other method needs `.manage`. Pages: the layout needs `.view`; the list pages (`themes`, `question-bank`, `questionnaires`, `client-questions`, `client-question-creation`, `client-question-creation/[orgId]`) need `.view` and pass `canManage = has .manage` to hide every write button; the two import pages and `questionnaires/builder` need `.manage`. | `src/lib/supplier-assessment/routeAuth.ts:45-49`, `src/lib/admin-access/routes.ts:31-33`, `src/app/admin/supplier-assessment/layout.tsx:7`, `src/app/admin/supplier-assessment/themes/page.tsx:10,20`, `src/app/admin/supplier-assessment/questionnaires/builder/page.tsx:9`, `src/app/admin/supplier-assessment/question-bank/import/page.tsx:6`, `src/app/admin/supplier-assessment/client-question-creation/[orgId]/import/page.tsx:8` |

Client plan gating (feature access): keys `supplier_assessment.{dashboard, suppliers, questionnaires, campaigns, reviews, actions, text_translation}`, labelled Dashboard, Suppliers, Questionnaires, Send & Track, Reviews, Corrective Actions, "Translate client and supplier text" (`src/lib/feature-access/catalog.ts:114-123`). Route-to-section mapping (`src/lib/feature-access/routes.ts:90-104,150,200`): `dashboard`, `suppliers`, `questionnaires`, `question-bank`→questionnaires, `campaigns`, `send`→campaigns, `reviews`, `assessments`→reviews, `actions`; every other path (including `how-it-works` and the shared `files` route) stays on the module key `supplier_assessment`. Plan defaults (`catalog.ts:258-282`): enterprise enables the module; custom returns early (`catalog.ts:264`) with every key enabled except `text_translation`; any other plan, including an empty one, locks `supplier_assessment`. `text_translation` is hidden unless the plan is "custom", where its default is locked (`catalog.ts:244-249`).

Layout guards:
- Client: `getBuyer` redirects `/` unless org_admin with org_id (`src/app/(user)/supplier-assessment/_lib/buyer.ts:7-15`).
- Portal: no supplier user → `/login`; password not set or consent pending → `/supplier/welcome` (`src/app/(supplier)/supplier/(portal)/layout.tsx:9-15`).
- Admin: `requireAdminPermission("supplier_assessment.view")`, English only.

Data scope: every client query filters by `org_id`. The supplier side is scoped by the supplier's own links and requires `sa_org_suppliers.consent_at is not null` (`src/models/supplier-models/Assessments.ts:61-70`, `src/models/supplier-models/Actions.ts:269-277`, `src/models/supplier-models/SupplierPortal.ts:64-94`).

Opaque references: ids in URLs and JSON are Sqids refs, not integers. Alphabet shuffled from env `SUPPLIER_REF_SECRET` (name only), min length 8, payload `[kindTag, id]`. Kind tags: assessment 1, orgSupplier 2, campaign 3, questionnaire 4, question 5, action 6, file 7, theme 8, pillar 9. `decodeRef` accepts only a string that re-encodes to itself (`src/lib/supplier-assessment/refs.ts:6-34`).

Error mapping: `SaUserError` → 400 with a translated key; anything else is logged and returns 500 `failed.<key>` (`src/lib/supplier-assessment/routeAuth.ts:102-111`; `NothingSentError` lists the skipped suppliers in the message). Audit module is `supplier_assessment` (`recordAudit`, `getAuditActor`).

## Data

See [_platform/data-model.md](_platform/data-model.md) lines 3428-3938 for every `sa_*` table, and [_platform/json-shapes.md](_platform/json-shapes.md) (supplier section, line 140+). Models live in `src/models/supplier-models/`.

Concepts (table names per data-model.md):
- Supplier = a global `sa_suppliers` row keyed by registration number + country, linked to a client through `sa_org_suppliers` (soft delete `is_deleted`, `consent_at`). One client contact plus one supplier login (`users` role supplier + `sa_supplier_users`).
- Bank: `sa_pillars` (3 fixed rows E, S, G; id order), `sa_themes` (topics), `sa_questions`, `sa_questionnaires`. Owner 0 = Growlity, otherwise an org id (`src/models/supplier-models/Questions.ts` `GROWLITY = 0`, `:24`).
- Send: `sa_campaigns` (one per send), `sa_assessments` (one per supplier per send), answers, verdicts, `sa_actions`, files, `sa_translation_jobs`.

Fixed vocabularies:
- Assessment status: `invited → in_progress → submitted → action_plan_sent → closed` (`src/lib/supplier-assessment/status.ts:1-4`). `RESULT_STATUSES` = submitted, action_plan_sent, closed. `REVIEWED_STATUSES` = action_plan_sent, closed.
- Action status: `open, evidence_submitted, reopened, closed`. Extension status: `pending, approved, declined` (`src/models/supplier-models/Actions.ts:12`).
- Level: 1 High risk = 0 pts, 2 Medium = 50, 3 Low = 100 (`src/lib/supplier-assessment/scoring.ts:8-20`). Verdict → level: reject 1, partial 2, accept 3.
- Question types: choice, multi, grid, number, text. Tiers: screening, standard (bank), custom (client-written). `MAX_OPTION_POINTS` = 10.
- Severity (action and red flag): minor, major, critical. `ACTION_DUE_DAYS` = critical 30, major 60, minor 90 (`src/lib/supplier-assessment/themes.ts:102`).
- 16 supplier categories with default inherent risk (`src/lib/supplier-assessment/themes.ts:50-100`): regex on the category name — high: `agricultur|chemical|textile|construction|labour|waste`; medium: `raw material|food|manufactur|packag|electronic|energy|logist`; otherwise low. A seeded "Other" category exists (client form default).
- Bands (`src/lib/supplier-assessment/themes.ts:21-25`): Low risk ≥75 "Approved, review every 2 years"; Medium risk ≥50 "Approved with a corrective action plan, review yearly"; High risk ≥0 "Corrective action plan within 90 days, site audit". "Not scored" when no score.

## Operations

### Lifecycle (end to end)

1. Admin builds bank/questionnaire (A-ops below). Client may add own questions and questionnaires (C-ops).
2. Client adds suppliers (C1–C4). Adding a supplier also creates its login at once and mails it, unless the email is already taken by another user (C1).
3. Client sends a questionnaire to selected suppliers with a due date (C7). Each supplier gets an `invited` assessment, a login (new suppliers) and an email.
4. Supplier opens the first email link, sets a password and gives consent for each client (P1–P3). Without consent the assessment is invisible (`src/models/supplier-models/Assessments.ts:61-70`).
5. Supplier answers; the first save moves `invited → in_progress` (P4). Submit moves to `submitted` (P6).
6. Client reviews: sets a level per answer (C14), writes remarks where the level differs from the supplier's self level, then either approves (`closed`, C16) or sends corrective actions (`action_plan_sent`, C15).
7. Supplier responds to actions (P9) or asks for more time (P10); client verifies/closes, reopens, or decides the extension (C17–C19). When no action is left unclosed, the assessment becomes `closed`.

### Client operations (all under `/api/supplier-assessment`, org admin only)

**C1 Add supplier** `POST suppliers`.
- Inputs: name (required, ≤255, "enterSupplierName"), registration_no (required, ≤100, upper-cased, "enterRegistrationNo"), country (required ≤100, "pickCountry"), city ≤150, category (enum, "pickCategory"), products ≤500, risk high|medium|low ("pickRiskLevel"), tier tier_1|tier_2|null, annual_spend number ≥0 ("spendNumber"/"spendNegative"), certifications ≤500, notes ≤2000, contact_name (required ≤255, "enterContactName"), contact_email (valid, trimmed, lower-cased, ≤255, "validEmail"), contact_phone matching `^\+?[0-9 ()-]{6,20}$` or empty ("validPhone"). `src/lib/supplier-assessment/supplierSchema.ts:6-35`.
- Rules (`src/models/supplier-models/Suppliers.ts:142-182`): country must exist in `countries` (else `unknownCountry`) and is stored with the list's spelling. A global supplier with the same registration_no + country is linked instead of created (its global name and city are not updated), and the contact email, only the email, is replaced with the supplier's login email, or else the first live client contact's email (`findSupplierContact`, `src/models/supplier-models/Suppliers.ts:129-140`). An email that belongs to a user of the client's own org is refused (`ownOrgContact`, `assertNotOwnContact`). A live link gives `duplicateSupplier`; a soft-deleted link is restored with the new details.
- Login at add time (`src/app/api/supplier-assessment/suppliers/route.ts:23,37-46`, `src/models/supplier-models/Suppliers.ts:225-236`): in the same transaction `ensureSupplierLogin` runs. If the supplier already has a login: status `exists`, a "linked" mail is sent after the response, message `buyer.supplierLinked`. Else if the contact email belongs to any existing user: `blocked` (reason `otherSupplier` for a supplier user, `clientAccount` otherwise), no login, the supplier is still saved, message `buyer.supplierAddedNoLogin` with the reason. Else a login is created (C7 rules) and the "login" mail with the generated password is sent, message `buyer.supplierAdded`.
- Result: supplier row for the list. Audit entry `create` ("Added supplier …" or "Linked existing Growlity supplier …", ", login sent" when created) with the input as `after` (`suppliers/route.ts:25-33`).

**C2 Edit supplier** `PATCH suppliers/[ref]` (`src/app/api/supplier-assessment/suppliers/[ref]/route.ts:10-46`). Body is `supplierDetailsSchema` (the C1 fields without the identity fields); `notFound supplier` for a bad ref or a link of another org. If the supplier already has a login, `contact_email` is forced to the login email (`:24-26`). `updateOrgSupplier` refuses an own-org contact email and updates only a non-deleted link (`src/models/supplier-models/Suppliers.ts:199-209`). Audit `update` with before/after.

**C3 Delete supplier** `DELETE suppliers/[ref]` (`suppliers/[ref]/route.ts:48-76`). Soft delete on the client link (`is_deleted=1`, `src/models/supplier-models/Suppliers.ts:211-220`); assessments and actions keep their history and adding the supplier again restores the row. Reminders skip deleted contacts (`src/models/supplier-models/Campaigns.ts:221-235`). The dashboard still lists the supplier with a "deleted" pill. Audit `delete`.

**C4 Bulk add** `POST suppliers/bulk` (`src/app/api/supplier-assessment/suppliers/bulk/route.ts:24-86`). rows 1–500, each re-validated with the C1 schema; a schema failure gives row status `error` with "field: reason" messages. `send_logins` boolean required. Per-row status added / linked / duplicate / error: `duplicate` for `duplicateSupplier` or for a repeated registration + country (country lower-cased) inside the file (`sameRegistrationInFile`, checked before the database); `error` for `unknownCountry` or an own-org contact; any other exception rolls back the whole batch (500). With `send_logins` true each saved row runs `ensureSupplierLogin`: row login `sent` (login mail), `exists` (linked mail) or the blocked reason; with false no login is created (`src/models/supplier-models/Suppliers.ts:241-282`). Audit `create` with source `bulk_import` only when at least one row was added or linked. Results are sorted by row number.
Worked example: file rows `RC-1 / Acme Pack / Packaging / a@acme.test` and `rc-1 / Acme Pack Ltd` → both registrations are upper-cased by the schema, row 1 added, row 2 `sameRegistrationInFile`.

**C5 Registration lookup** `GET suppliers/lookup?registration_no=&country=` (`src/app/api/supplier-assessment/suppliers/lookup/route.ts:5-17`). Either parameter missing → empty result (`buyer.lookupEmpty`); no global supplier → null (`lookupNotFound`); else `{name, city, contact, hasLogin}` where contact is the login's name/email/phone, or the first live client contact. The form calls it when the registration number has ≥3 characters, after a 400 ms debounce, only when adding (`src/app/(user)/supplier-assessment/suppliers/SupplierForm.tsx:59-82`), pre-fills name/city/contact and locks the email.

**C6 Resend login** `POST suppliers/[ref]/resend-login` (`src/app/api/supplier-assessment/suppliers/[ref]/resend-login/route.ts:9-56`). `resetSupplierLogin` returns nothing, and the route answers `buyer.noPendingLogin`, when the link is deleted/not the org's, the supplier has no login, or the supplier has already set a password (`src/models/supplier-models/Campaigns.ts:163-182`). Otherwise it generates a new 10-character password, hashes it (bcrypt cost 10) into `users` and the credential `account`, and mails it: the request mail with the questionnaire name and due date of the org's latest assessment for that supplier if one exists, else the login mail. Audit `resend_login`.

**C7 Send a questionnaire** `POST campaigns`.
- Inputs: name 1–255, questionnaire_id, due_date (ISO date, must be after today: `dueDateAfterToday`), message ≤4000, org_supplier_ids 1–1000 (`src/app/api/supplier-assessment/campaigns/route.ts:13-71`).
- Rules (`src/models/supplier-models/Campaigns.ts:57-160`): questionnaire must be active; every supplier must belong to the org and not be deleted, else 404 `questionnaireOrSupplierNotFound`; a campaign name already used in the org gives `campaignNameTaken` (comparison follows DB collation, comment at `src/models/supplier-models/Campaigns.ts:72`); `question_count` = questions without show_if.
- Per supplier, in one transaction:
  - The same supplier already has an assessment of the same questionnaire in `in_progress`, `submitted` or `action_plan_sent` → skipped `alreadyAnswering` (`OPEN_STATUSES`, `src/models/supplier-models/Campaigns.ts:37,84-100`). A `closed` one does not block; a new assessment is created.
  - An `invited` assessment of the same questionnaire is moved to this campaign with the new due date instead of creating another.
  - Supplier has a login but a different contact email → contact email overwritten with the login email.
  - No login: the email already belongs to a supplier user of another supplier → skipped `emailOtherSupplier`; belongs to any other user → skipped `emailClientAccount`; else `createSupplierLogin` (user role supplier, active, org_id empty, 10-char generated password hashed with bcrypt cost 10, `account` credential row, `sa_supplier_users` row).
  - Nothing sent at all → `NothingSentError`, rolled back.
- Side effects: emails after the response via `after()` (see Communications); message triggers typed-text translation if the plan allows; audit action `send`. Messages differ by newLogins/skipped counts.
- Worked example: 5 suppliers selected; 1 is mid-answer, 1 uses a client staff email, 3 are new → 3 invited, 3 logins created, 2 skipped (`alreadyAnswering`, `emailClientAccount`).

**C8 Send reminders** `POST campaigns/[ref]/remind`. Targets: assessments in `invited` or `in_progress` whose contact is not deleted. Sends reminder mails.

**C9 Create/edit questionnaire** `POST questionnaires`, `PATCH questionnaires/[ref]`, `POST questionnaires/[ref]/duplicate` (owner = org). Body: name 1–255, description ≤2000, question_ids 1–300. PATCH also accepts strict `{is_active}`. A follow-up question is placed directly after its parent (`orderedQuestionIds`, `addFollowUpParent`). Changing the question set of a questionnaire that was sent gives `questionnaireSent`. Duplicate is named "Copy of <name>". Translation of the name runs after save with a hash (`src/lib/supplier-assessment/bankHandlers.ts`, `src/models/supplier-models/Questionnaires.ts`). Audit: create, update, activate/deactivate.

**C10 Create/edit/import client questions** Handled by the same bank handlers with owner = org (rules in "Question rules" below). Code format `C-<THEME>-NN`; tier is always `custom`. Client sees active Growlity questions plus all its own.

**C11 Read-only bank page** lists active questions (no operation).

**C12 Open a file** `GET files/[ref]` — redirects to a signed URL (300 s), `?download` forces attachment else inline. The client lookup filters `sa_files.org_id`; the supplier lookup filters the assessment's `supplier_id` and does not re-check consent (`src/models/supplier-models/Files.ts:161-172`).

**C13 Preview** The org admin can open the answer screen in preview mode (no saves).

**C14 Set verdict** `PATCH assessments/[ref]/verdicts`. Body: question_id, verdict accept|partial|reject|null, review_note ≤2000. Allowed only in `submitted` / `action_plan_sent` (`reviewNeedsSubmitted`); `questionNotAnswered` if no answer row exists for the question (a question the supplier never answered cannot be levelled). Every save overwrites both fields: an empty note clears the stored note, and `verdict: null` clears the level. Recalculates scores (`src/models/supplier-models/Assessments.ts:319-333`).

**C14b Accept all** `POST assessments/[ref]/accept-evidenced`. Fills every empty verdict of shown questions with the level computed from the supplier's self percent, evidence cap included (`acceptSelfLevels`, `src/models/supplier-models/Assessments.ts:336-357`). Questions with no answer row, hidden follow-ups, questions already levelled and questions whose self percent is null (not answered, max 0 or "not applicable") are left alone. Review notes are not touched. Same status rule as C14. Returns the count filled. The route name says "evidenced" but it fills all unreviewed answers (see quirks).

**C15 Send corrective actions** `POST assessments/[ref]/actions`. Body: array ≥1 of {question_id, action_text 5–2000, severity, due_date ISO}. Rules (`src/models/supplier-models/Actions.ts:118-185`): assessment is `submitted` or `action_plan_sent`; review complete (`checkReviewDone`); questions belong to the questionnaire; no action already exists for the question (`actionAlreadySent`); an answer exists (`questionsNotAnswered`). Copies the review note, sets status `action_plan_sent` with reviewed_at/by, recomputes, and sets `baseline_score = validated_score` once (only when null). Emails the supplier; queue translation of the action text.

**C16 Approve review** `POST assessments/[ref]/approve`. Status must be `submitted` (`approveNeedsSubmitted`) and `checkReviewDone` must pass; then `closed` with reviewed_at/by (`src/models/supplier-models/Assessments.ts:360-375`).
- `checkReviewDone`: every shown scored question needs a level (`levelsLeft {left}`); every verdict whose level differs from the self level needs a review note (`remarkNeeded {codes}`) (`needsRemark`, `src/lib/supplier-assessment/scoring.ts:16-17`).

**C17 Close action** `POST actions/[ref]/close`, body {level 1|2|3}. Action must be `evidence_submitted` (`closeNeedsResponse`). Sets the question's verdict from the level, recalculates, closes the action, and closes the assessment when no unclosed action remains.

**C18 Reopen action** `POST actions/[ref]/reopen`, body {note 5–2000}. Needs `evidence_submitted`; sets `reopened` and review_note; drops the note's translation; emails supplier.

**C19 Decide extension** `POST actions/[ref]/extension`, body {approve:boolean}. Needs extension_status `pending` (else `noPendingExtension`); approve adds `extension_days` to `due_date`, decline leaves the date. Sets extension_status `approved` / `declined`. Emails supplier (approved/declined). The action status is unchanged (`src/models/supplier-models/Actions.ts:253-267`).

### Portal operations (`/api/supplier-portal`, supplier user)

**P1 Set password** `POST password`: min 8, max 128, confirm must match (`passwordsMismatch`); bcrypt cost 10; updates the user, the account credential and `sa_supplier_users.password_set_at` (`src/models/supplier-models/SupplierPortal.ts:52-62`; the update of `users` only matches role supplier).

**P2 Give consent** `POST consent`, body {org_ids ≥1}. Sets `consent_at` to now on the supplier's own links that are still null; ids the supplier is not linked to, or already consented, are dropped silently (`src/models/supplier-models/SupplierPortal.ts:32-50`). Audit `consent`. Pending consents = non-deleted links with consent_at null that have at least one assessment (`src/models/supplier-models/SupplierPortal.ts:10-29`).

**P3 Locale** `POST locale` (one of `SUPPORTED_LOCALES`). The saved locale is used for later emails.

**P4 Save answer** `PUT answers`. Body: question id, option_ids ≤50, value_number 0–1e12, value_text ≤4000, comment ≤4000, row/grid cells. Rules (`src/models/supplier-models/Assessments.ts:242-290`): assessment editable only in invited/in_progress (row-locked, `alreadySubmitted`); question and option ids must belong to the questionnaire (`questionNotInQuestionnaire`, `optionNotFound`); only the field that matches the question type is stored (option for choice, list for multi, rows for grid, number, text) and the others are nulled; number stored as string; text and comment trimmed, empty becomes null; upsert on duplicate key; recount `question_count`/`answered_count` over the shown questions; `invited → in_progress` and set `started_at`.

**P5 Evidence upload** `POST files/upload-url` (signed PUT URL, 300 s) then `POST files` to claim it. See Evidence.

**P6 Submit** `POST submit` (`src/models/supplier-models/Assessments.ts:292-310`). Missing = shown questions with max points > 0 that are not answered; if any, 400 `portal.unanswered` with `data.missing`. Else status `submitted`, `submitted_at`, `pillar_weights` = current weights, then `recalcScores`. Queues typed-text translation; in-app notification to org admins type `supplier_assessment.submitted`, dedupeKey `sa:submitted:<id>`.

**P7 Delete answer file** `DELETE files/[ref]` — only answer files, only before submission. `GET files/[ref]` returns a signed URL for the supplier.

**P8 Pages** see Screens.

**P9 Respond to action** `POST actions/[ref]/respond`: comment ≤4000, files ≤10 (`maxFiles`); both empty → `commentOrEvidence`. Action must be `open`/`reopened` (`actionNotAwaiting`, re-checked inside the update). Evidence is stored first and discarded on failure. Status → `evidence_submitted`. Notification `supplier_assessment.action_response`.

**P10 Request extension** `POST actions/[ref]/extension`: days 1–30, reason 5–1000. The action must be `open`/`reopened` (`actionNotAwaiting`). Errors `extensionPending` / `extensionApproved`: one approved extension per action. After a decline the supplier may ask again, which overwrites days and reason and sets `pending` (`src/models/supplier-models/Actions.ts:308-322`). Notification `supplier_assessment.extension_request`.

**P11 Action evidence upload** `POST actions/[ref]/upload-url`.

### Growlity admin operations (`/api/admin/supplier-assessment`, `.manage`)

- **A1 Pillar** `PATCH pillars/[ref]`: name 2–50, weight integer 1–100. Only name and weight are editable; no create/delete.
- **A2 Topic** `POST themes` (code `^[A-Z]{2,10}$` upper-cased, name 2–100, pillar_id, sort_order 0–999; errors `pickPillar`, `themeCodeTaken`); `PATCH themes/[ref]` (update without code, or `is_active` toggle; deactivation guarded by `activeThemeCode` → `pickActiveTopic`).
- **A3 Question** `POST questions`, `PATCH questions/[ref]`, `POST questions/import`; the per-client variants `POST orgs/[orgId]/questions`, `PATCH orgs/[orgId]/questions/[ref]`, `POST orgs/[orgId]/questions/import` (client looked up with `findOrg`). Import accepts 1–500 rows.
- **A4 Copy client question into the bank** `POST client-questions/[ref]/copy` {theme_id, tier screening|standard}: only a client-owned question can be copied (else not found); the copy is a new Growlity question with a new `<THEME>-NN` code in the chosen topic and tier, same type, text, guidance, unit, options (label, meaning, points, red flag), rows, documents, evidence settings, required level, why, fix and refs; show_if is dropped, `source_question_id` is set to the client question, translations are carried over, the client's question is unchanged (`src/models/supplier-models/Questions.ts:503-541`).
- **A5 Questionnaire** `POST questionnaires`, `PATCH questionnaires/[ref]`, `POST questionnaires/[ref]/duplicate` (owner Growlity).
- Translation: a bank item gets other languages only when the admin ticks the `translate: true` switch (Google Cloud Translation); renaming a pillar/topic without it clears its translations. Writing locale is "en" for Growlity.
- Audit: create, update, activate/deactivate; bulk import audit has source `bulk_import`.

### Question rules (admin and client)

Schema (`src/lib/supplier-assessment/questionSchema.ts:19-69`): theme_id; tier; type; text 5–2000; guidance ≤2000; unit ≤50; options ≤12 each {label 1–255, meaning ≤2000, points 0–10 or null, red_flag major|critical|null}; rows ≤30; documents ≤10; show_if {question_id, option_id, row_id|null}; evidence_required; evidence_example ≤255; required_level 1–3 (default 2); why ≤4000; fix ≤2000; refs ≤30. Cross-field messages: `gridOnlyRows`, `gridNoDocuments`, `evidenceForDocuments`, `noOptionsForType`, `twoOptions`/`twoColumns`, `twoRows`, `scoredOption` (a choice question needs ≥1 scored option).

Follow-up (show_if) rules (`src/models/supplier-models/Questions.ts:243-273`): not its own parent (`followUpOfItself`); the parent must exist in the Growlity bank or the owner's own questions (`followUpParentNotFound`); parent type choice/multi/grid (`followUpParentType`); parent is not itself a follow-up (`followUpNested`); same topic (`followUpSameTopic`); the option must belong to the parent (`followUpPickAnswer`) and, for a row, the row must exist in the parent (`followUpPickRow`); a question that already has follow-ups cannot become a follow-up (`followUpHasFollowUps`). On update (`src/models/supplier-models/Questions.ts:412-431`) a parent with follow-ups cannot change to a non-choice/multi/grid type, change topic, or drop an option or row a follow-up uses (`followUpsNeedChoice`, `followUpsSameTopic`, `answerUsedByFollowUp`, `rowUsedByFollowUp`). Option, row and document ids are preserved across edits (`withRowIds`, `:276`).

Lock (`src/models/supplier-models/Questions.ts:220-229,398-410`): a question is locked once it sits in a questionnaire that has at least one campaign. A locked question can still be edited, but the scoring structure must stay identical: same type, same option ids with the same points and red_flag (and the same number of options), same row ids and count, same show_if; otherwise `QuestionLockedError`. Wording, guidance, option labels and meanings, evidence settings, required level, why and fix can change.

Codes (`src/models/supplier-models/Questions.ts:231-240`): `<THEME>-NN` for Growlity, `C-<THEME>-NN` for clients; NN = highest existing number for that prefix and owner plus one, at least two digits.

### Question import (Excel) `src/lib/supplier-assessment/questionImport.ts`

Template headers: Pillar, Topic, Question, Best/Middle/Worst answer, List of items, Choices, Scored?, Unit, Need a document?, Documents, Serious issue?, Tier. Header row is the one with a "Question" cell; rows starting "Example:" are skipped; first data row 5; max row 500; empty tier = standard. Per type: choice builds best=10, middle=5, worst=0 plus a "Not applicable" option with null points; "Serious issue = Yes" makes the worst answer a critical red flag and `required_level` 3 (else 2). Multi: Scored=Yes (default) gives 10 each, No gives null. Grid needs 2–30 items. Documents ≤10; any document forces `evidence_required`. Labels ≤255. Errors like "Pick a pillar from the list." are at `src/lib/supplier-assessment/questionImport.ts:145-174`.

### Supplier import (client) — see Screens (`src/app/(user)/supplier-assessment/suppliers/import/supplierTemplate.ts:7,39,48,73`, `src/app/(user)/supplier-assessment/suppliers/import/ImportView.tsx:44`).

## Calculations

All in `src/lib/supplier-assessment/scoring.ts` unless noted.

**Question max points** (`:116-122`): number/text 0; multi = sum of option points; grid = rows × best option points; otherwise the best option's points.

**Answer points** (`:125-148`): choice = picked option's points (null → 0); "N/A" (null points) makes max 0 so the question drops out. Multi = sum of picked scored options. Grid needs every row answered; only scored rows count; max = scoredRows × best.

**Self percent** (`:156-179`): `points / max × 100`. Cap to 50 when `evidence_required`, no file, and percent ≥ 75. Grid: each row with percent ≥ 75 and no file for that row counts as 50; the row percents are averaged.
Worked: choice with options 10/5/0, evidence required, supplier picks 10 and uploads nothing → 100% capped to 50 → level 2.

**Level**: `levelFor(percent)` = 3 if ≥75, 2 if ≥50, else 1 (`:8-20`).

**Visibility** (`isShown`, `:181-189`): follow-up shown if the parent's answer matches show_if (option id, or any of option_ids, or the grid row; row_id null = any row). Hidden questions are skipped everywhere.

**Scoring an assessment** (`:203-287`), two modes:
- auto: percent = self percent.
- validated: percent = points for the verdict's level (100/50/0), or 0 when there is no verdict.
- Questions with max 0 are skipped.
- `required_level` default 2; `gap = max(0, required − level)`.
- Gap priority P1 if the question's flag is critical or gap ≥ 2, else P2. Gap reason: `not_answered`, `evidence_missing` (capped, no verdict, required ≤ 2), `below_required`.
- Red flag: `strongestFlag`, critical first. With a verdict only level 1 raises the flag (using the question's strongest flag option, label "Level 1 · High risk set by the reviewer"); without a verdict the picked options' flag is used. A critical flag forces band High risk.
- Topic and pillar score = average of the question percents. Overall = Σ(pillarScore × weight) / Σ(weight) over pillars present; band "Not scored" when the weight sum is 0.
- `meetsRequired` = % of scored questions with gap 0, over a different base per mode: auto mode counts questions with a self level (answered); validated mode counts only questions that carry a verdict (`src/lib/supplier-assessment/scoring.ts:270,284`). `accuracy` (validated only) = % of questions with both a self level and a verdict where level equals the self level (`:271,285`).
- In validated mode a question without a verdict scores 0, is not listed as a gap and does not count towards `meetsRequired`, but a red flag from its picked options still applies (`:225,232,241`).
- Gaps sorted by priority, gap descending, then code.

**Band** (`bandFor`, `:193-196`): `Math.round(score)` compared with band minimum (75 / 50 / 0).

**Persisted scores** (`src/models/supplier-models/Assessments.ts recalcScores :165-189`): sets `auto_score`; `validated_score` only if verdicts exist or the status is reviewed; band, red_flag_level, gap_count, theme_scores, pillar_scores and gap_codes come from validated when reviewed, else auto. Rounded to 2 decimals. `bestScore` = validated once reviewed, else auto.

Worked example (made up): pillars E weight 40, S 40, G 20. Question percents: E 100,50 → 75; S 50,50 → 50; G 0 → 0. Overall = (75×40 + 50×40 + 0×20)/100 = 50 → band Medium risk. If one S answer carries a critical option and reviewer sets level 1 → red flag critical → band High risk regardless of 50.

**Action due date / severity** (`actionSeverity`, `src/lib/supplier-assessment/scoring.ts:289-292`): critical if the flag is critical, major if P1, else minor. Default due days 30/60/90 (`src/lib/supplier-assessment/themes.ts:102`). Example: P1 gap sent on 2026-03-01 → major → due 2026-04-30. Extension: approved 14 days → due 2026-05-14.

**Peer average** (`src/models/supplier-models/SupplierPortal.ts getPeerAverage`): same org and questionnaire, status in RESULT_STATUSES, excluding the current assessment; `null` if fewer than 3 peers; else mean of `bestScore` and per-pillar mean.

**Client dashboard KPIs** (`src/models/supplier-models/Dashboard.ts`): scope = suppliers sent a questionnaire in the selected campaign (default latest). sent = assessments in scope; filled = RESULT_STATUSES assessments; responseRate = filled/sent × 100 (0 when none); spendCovered = spend of in-scope suppliers with a filled assessment ÷ spend of all in-scope suppliers × 100 (0 when no spend); `suppliers` and `spend` count in-scope links including soft-deleted ones; averageScore = mean of `bestScore` over each supplier's latest assessment that has a result (null when none); averageBand = `bandFor(avg, [])`; redFlagSuppliers = latest results with any stored red flag (major or critical); openActions = non-closed actions of in-scope assessments; overdueActions (due < today). Also returned: `statusCounts` (latest assessment per supplier, all five statuses), `bandCounts` (stored band, else `bandFor`), `pillarAverages` (mean of stored pillar scores), `campaigns` (1 when a send is picked). Top gaps: top 5 gap codes with count and share = count / scored.length × 100 (`src/models/supplier-models/Dashboard.ts:14-156`).

**Environment dashboard** (`src/app/api/esg-dashboard/environmental/supplier-env/route.ts:70-364`): see Reports.

## Screens

Client (`src/app/(user)/supplier-assessment/`):
- `/supplier-assessment` → redirects to dashboard. Dashboard: send selector, KPI cards (suppliers, sent, filled with response rate, average score+band, red flags, open actions with overdue), response-status bar chart, band chart, pillar rings, top gaps, scorecard table (sort name/score/gaps/spend, default score descending; Review button when submitted, Open when scored; paginated).
- `suppliers`: list with search (name/registration/category/email) and category, risk, login filters; add/edit dialog (registration lookup autofill; category change resets risk through the regex defaults; defaults: country = client's, contact_name = supplier name, category "Other"); delete confirm; resend login shown only for login=sent; `suppliers/[ref]` detail (profile, latest score ring and band, pillar bars, questionnaires table, actions); `suppliers/import`.
- `questionnaires` list, `[ref]` preview, builder; `question-bank` read-only; `send` (questionnaire select, send name, due date default +28 days, message, supplier checklist with Select high risk / Select all / Clear and an "active request" pill, email preview; send button disabled until a supplier, questionnaire and name exist).
- `campaigns`: tabs all/open/overdue/complete, search + supplier-status filter, expandable sends with progress, Remind, dashboard link, per-supplier Review/Open.
- `reviews`: tabs all / waiting for review / action plan sent / closed; filters band, red flag (any/critical/major/none); a submission waiting more than 7 days is "late" (`ReviewsView.tsx:22`). `reviews/[ref]`: three-pane review (404 unless status in RESULT_STATUSES): filters all/gaps/unreviewed/flags/evidence/remarks; reject/partial/accept buttons with radio semantics (click selected to clear); remark saved on blur and the reviewer cannot leave a question missing a remark; "Ask to fix" tick per question, "Tick all gaps", Send corrective actions dialog, Approve (only when `submitted`); footer blockers levelsLeft/remarksLeft; score card (provisional, validated, answered, red flags, meeting required, accuracy); theme bars validated vs auto; red-flag list; evidence preview (images and PDFs inline, download link).
- `actions`: tabs Needs you / Waiting / Closed ("needs you" = evidence_submitted or pending extension); filters send, severity, overdue only, search; groups per assessment; Verify & close dialog (level radio, default 2 or current verdict), Reopen dialog (note ≥5 chars), Approve/Decline extension (`actions/ActionsView.tsx:34-35,245-252`).
- `how-it-works` static help.

Supplier import (`suppliers/import`): template `Supplier_Bulk_Upload_Template.xlsx`, columns "Tax ID / Registration no. *", "Supplier name *", "Supplier category *", "City, State", "Annual spend", "Inherent risk (High/Medium/Low)", "Contact email *"; rows 3–502 have dropdowns; example row skipped; reader accepts .xlsx/.xls/.csv and finds the header by "supplier name". `toSupplierInput`: country = client's, contact_name = supplier name, risk from category when blank, spend commas stripped. Row states ready/duplicate/error; checkboxes "Send logins" and "go to Send next".

Portal (`src/app/(supplier)/supplier/(portal)/`). Every page redirects to `/login` when there is no supplier user (`page.tsx:10`, `results/page.tsx:16`); the layout adds the welcome redirect (Actors). Header (`SupplierHeader.tsx:33-75`): links My requests `/supplier`, My results `/supplier/results`, Corrective actions `/supplier/actions` with a red badge of open actions (status open or reopened); theme toggle; language selector, which posts the locale to P3 quietly; avatar menu showing company name (initials of its words, max 2), "supplier account" and Log out (clears locale, signs out, goes to `/login`).
- `/supplier` requests (`RequestsView.tsx`): heading "welcome" with the user's first name. Four KPI cards: To answer (requests in invited/in_progress; sub-line "N due within a week" when any due in ≤7 days, red, else "nothing due this week"); Submitted (every request not open, "of N requests"); Latest score (first request with a score, newest first, with band and validated/provisional tag, else "—" and "after first submission"); Open corrective actions (with overdue count, red when any). Requests table: customer, questionnaire, due date with pill (overdue by N days = bad; due today = warn; due in N days = warn when ≤7 else info), status pill, progress bar `answered/question_count`, score + band, and a button: Start (invited), Continue (in_progress), See results (anything else). Order: open requests by due date ascending, then finished ones newest first. Search (customer + questionnaire), customer and status filters (statuses present only), clear filters, pagination of 10 shown only when more than 10 match. Empty states: no requests; no match. Below: "Your latest score" card (ring, band pill, band outcome text, questionnaire and client, "N gaps below required" or "all meet required", View results) and "Corrective actions" card (first 5 open actions: question code and client, "due on"/"overdue since" date, severity pill; button "Respond to actions (N)"; empty text when none).
- `/supplier/assessments/[ref]` (`assessments/[ref]/page.tsx:9-30`): 404 for a bad ref or an assessment the supplier cannot see; redirects to `/supplier/results?assessment=ref` when the status is not invited/in_progress; otherwise the answer screen (below).
- `/supplier/results` (`results/page.tsx`, `ResultsView.tsx`): only assessments with a score (RESULT_STATUSES), the requested `?assessment=` ref or else the newest. Customer and assessment selectors appear when more than one result exists (changing customer opens that customer's newest). Score shown is validated once the status is action_plan_sent/closed, else the automatic one labelled provisional. Content: a five-step tracker (Answered, Submitted with date, Reviewed by {client} with date or "in progress", Corrective actions "N open · M accepted" / "none needed" / "if gaps need fixing", Closed with "final score"), a "what happens next" sentence per status with a Respond-to-actions button when actions are open; four KPI cards (Validated/Provisional score with "band · baseline → score" when a baseline exists and the score moved, else "band · peers average X" when a peer average exists; Meeting required %; Gaps to close with P1/P2 split; Corrective actions open of total with overdue); score ring with band outcome and peer average or "no peers"; score-by-pillar bars with the peer average as benchmark. Empty state: "no results". The supplier never sees per-question levels or notes here.
- `/supplier/actions` (`actions/ActionsView.tsx`): tabs To do (open, reopened), Waiting for customer (evidence_submitted), Closed, each with a count; the initial tab is To do if any action is open or reopened, else Waiting. Filters: search (client, send, question code and text, action text), customer (only when more than one), questionnaire/send (name · sent date, narrowed to the chosen customer; picking a customer clears the send), severity, "overdue only" (To do tab), clear filters. Grouped one section per assessment (customer, send name · sent date, action count, to-do pill, overdue pill, View results button); a group is expanded by default on To do or while searching, collapsed otherwise, click to flip. Row: question code and text, action text (translated when available), client review note in amber, severity, due date (red when overdue) with the extension line (requested / approved / declined, with days), the supplier's response comment and file links with response date, status pill, "accepted at {level}" once closed, Respond button for to-do rows, Overdue pill. Pagination of groups (10). Empty states: no actions; no match; nothing here.
  - Respond dialog: shows action text and the client's review note; fields "what changed" comment and up to 10 evidence files (accepted types, 25 MB each checked before upload, per-file progress); Send response disabled unless a comment or a file exists; files are uploaded first through P11, then P9 is called. A "need more time" toggle swaps the form for an extension request (days default 15, 1–30; reason ≥5 characters) and is hidden while an extension is pending or approved.
- `/supplier/welcome` (`welcome/page.tsx`, `WelcomeView.tsx`): redirects to `/supplier` when the password is set and no consent is pending. Step 1 when no password: new password (hint text, show/hide), confirm, mismatch message; Save disabled until ≥8 characters and equal; after saving it goes to step 2 when consents are pending, else to `/supplier`. Step 2: one checkbox per pending client ("I agree to share my answers with {client}"); Continue disabled until at least one is ticked; posts P2, goes to `/supplier`, refreshes. Clients left unticked stay pending, so the layout sends the supplier back here on the next visit.
- Answer screen: autosave (600 ms debounce for typed text, immediate for choices, flush on unmount/submit); progress bar; topics grouped by pillar; widgets by type; grid rows with per-row evidence; evidence dropzone or per-document list; add-comment link; 25 MB client-side check; preview mode for org admins; after submit goes to results. (Component `AnswerView` not read line by line, see Open questions.)

Admin (`src/app/admin/supplier-assessment/`, English only, `.view` to enter, write controls need `.manage`). Left side navigation (`_components/SideNav.tsx:8-14`): Pillars & topics, Question bank, Standard questionnaires, Client questions, Client question creation. The index redirects to `question-bank`. Every page has a breadcrumb back to the admin dashboard.
- `themes` (`ThemesView.tsx`): three pillar cards (code, name, weight and its share of the total weight as a rounded %, count of active topics) with an Edit button; a topic table (order, code, topic, pillar, question count, On / Turned off, Edit and Turn on/off); "Add topic" button; empty text "No topics yet". Pillar dialog: name (max 50) and weight (1–100, hint "applies to questionnaires submitted from now on", matching the weights saved at submit) plus the Google translate switch. Topic dialog: code (2–10 letters, upper-cased, locked when editing), name (max 100), pillar select, order (default = topic count + 1), translate switch. Errors from the schema are shown as "field: message" inside the dialog. Toggling a topic sends `{is_active}` (A2).
- `question-bank` (`QuestionBankView.tsx`): heading "Growlity question bank" with "N active questions · M used in sent questionnaires"; buttons Import from Excel and Add question (manage only). Filters: search (code or text), pillar, topic (narrowed by pillar; a new pillar clears the topic), tier (screening, standard), type, status (On default / Turned off / All), pagination of 10. Each question is a card with "Used in N", Edit and Turn on/off; a question in a sent questionnaire opens the form locked (wording only). The question form lists active topics, all questions as possible parents and includes the tier field. Empty text "No questions match these filters".
- `question-bank/import`, `client-question-creation/[orgId]/import`: heading "Import questions from Excel" with the shared import component (template, upload, preview); the bank import sends the tier column, the client import does not.
- `questionnaires` (`QuestionnairesView.tsx`): heading "Standard questionnaires" ("every client can send these, or copy them and change the questions"); "New standard questionnaire" (manage). Cards in two columns: name, description, "Sent" pill when any send exists, "Turned off" pill, counts (questions · scored · ask for evidence), topic pills; inactive cards are dimmed. Buttons (manage): Edit (only while not sent), Duplicate (calls A5 duplicate, then opens the builder on the copy), Turn on/off. `questionnaires/builder` (manage only; `?id=` ref, 404 for a bad or unknown ref) opens the shared builder over all Growlity questions with start templates and the Google switch; the client-name placeholder is shown as "[client]".
- `client-questions` (`ClientQuestionsView.tsx`): read-only list of every client's own questions with filters organization, pillar, topic, type (kept in the URL query; a new pillar clears the topic) and pagination of 10. Each card shows organization name, "Used in N" and a "Copied as {code}" pill once copied. Button "Copy to Growlity bank" (manage) opens a dialog with topic (default the question's topic if active, else the first active one) and tier (default standard); Copy calls A4. Empty text "No client questions yet".
- `client-question-creation` (`OrgListView.tsx`): organization table (org code, company name, city and country, question count with "(N off)" when some are turned off, View questions, and Add question for managers), search on code or name, pagination of 25; empty text "No organizations found". `[orgId]` (`OrgQuestionsView.tsx`): that client's own questions with the shared filters (including status), cards with "Sent" pill when locked, "Used in N", Edit and Turn on/off, buttons Import from Excel and Add question; `?add=1` opens the add form at once for managers; the form omits the tier field (always custom) and offers Growlity plus the organization's questions as follow-up parents. Empty text "This organization has no questions of its own yet." The page text says to write `{client}` where the company name should appear.

## Reports and exports

- Question import and supplier import templates are generated Excel files (above). No other client-facing file export exists in the module.
- Evidence files are opened inline/downloaded through signed URLs (C12).
- Environment supplier dashboard `GET /api/esg-dashboard/environmental/supplier-env` (`supplier-env/route.ts`). No user → "Unauthorized" with no explicit status code (`:10-17`); not `org_admin` → 403 "Only organization admins can access this dashboard" (`:18-20`); "Environment" pillar row missing → error "Environment pillar not configured" (`:62-68`). It does not read the `sa_*` tables; it reads ESG data-management submissions of the "Environment" pillar for the user's org, restricted to the user's allowed sites. Filters: `site_id`; `year` (default current year) or `from_year`/`to_year` with `from_month` (default 1) / `to_month` (default 12); `year_type` (or `reporting_year_type`), which only affects corporate disclosures (`:29-34,287-294`). Latest submission per site+year+month (month defaults to 1) wins by `updated_at`, else `created_at`, else id (`:90-104`). Only these field keys are read (`:142-162`). Per submission, a value counts only when greater than 0: `supplier_screening_table_valid_audits_value` → vcAssessed, `..._identified_action_value` → negImpactsCount, `..._tier1_value` → tier1Suppliers, `..._terminated_value` → terminatedSuppliers, each also added to that submission's month in the monthly series (`audits`, `negative_impacts`, `tier1`, `terminated`); `..._sustainable_pct_value` is summed and divided by the number of submissions with a value → newSupScreenedPct; `vc_pct_assessed` is averaged over site submissions with a value > 0 → vcPctAssessed; `gc_entity_qty` → gcEntity and `gc_value_chain_qty` → gcTop10; the pair `gc_entity` + `gc_quantity` adds the quantity to gcEntity when the entity text is "by entity" and to gcTop10 when it is "top 10 value chain partner" (trimmed, case-insensitive). Corporate disclosures (only when no `site_id` is chosen and the user may see them) add `vc_pct_assessed` (any numeric value, zero included, to the same average) and the same green-credit keys, for years from..to without a month filter. Percentages rounded to 2 decimals (`:349-350`). Response: the eight totals, `kpis` (same eight), `monthlyData` (one entry per month of the range with label like "Jan '26"), `pieData` ("Entity Generated" = gcEntity, "Top 10 Partners" = gcTop10), `sites` and `hasAllSitesAccess`. The old JSON-blob branch (`:231-262`) can never run, because the value filter at `:159-162` drops the `supplier_screening_table` key before it is read.

## Evidence

Files (`src/models/supplier-models/Files.ts`): max 25 MiB; extensions pdf, png, jpg, jpeg, webp, gif, xls, xlsx, csv, doc, docx; check order `fileType`, `fileTooBig`, `fileEmpty`. Storage path `attachments/<org_code>/supplier-assessment/<assessmentId>/`, object name `Date.now()_<sanitized name>`; signed PUT 300 s, signed GET 300 s. `claimUpload` (`src/models/supplier-models/Files.ts:39-52`) checks the folder prefix, no "..", existence, then the stored size and extension rules again and that the stored content type equals the type derived from the file name; on a size, type or content-type failure the object is deleted (`uploadIncomplete` or the file error). Answer evidence may arrive before the answer: an empty answer row is created for the question (`src/models/supplier-models/Files.ts:83-88`). Evidence rules: answer evidence only while invited/in_progress; action evidence only while open/reopened; `rowId` must be a grid row, or a listed document for non-grid questions; only answer files can be deleted, and only before submission. Schemas: `src/lib/supplier-assessment/evidenceSchema.ts` (name 1–255, size ≥0; key 1–500). Lifecycle details: [_platform/files-and-storage.md](_platform/files-and-storage.md) lines 19-24.

Effect on scoring: missing evidence caps a ≥75% answer at 50 (Calculations).

## Communications

See [_platform/notifications.md](_platform/notifications.md), [_platform/jobs-and-schedules.md](_platform/jobs-and-schedules.md), [_platform/integrations.md](_platform/integrations.md).

- Emails go through `SendMail` after the response (`after()`), each in the recipient's saved portal locale (`src/lib/supplier-assessment/emails.ts:223-255`). Kinds: request ("{client} sent you a supplier sustainability questionnaire"), request with login details, login, linked (existing supplier), reminder, actions sent, action reopened, extension approved, extension declined. Layout: Growlity logo, "Sent on behalf of {client}", button to `{app_url}/login`, copyright footer. Strings: `src/messages/en/supplierAssessment.json:1015-1283`.
- In-app notifications to org admins (`src/lib/supplier-assessment/notify.ts notifyOrgAdmins`): `supplier_assessment.submitted`, `.action_response`, `.extension_request`.
- Typed-text translation (`src/lib/supplier-assessment/translation.ts`): free text typed by suppliers/clients (answers, comments, campaign message, action text, review notes, extension reason) is translated only when the client plan has `text_translation`. Jobs in `sa_translation_jobs`; run through `after()` and the cron `/api/cron/supplier-translations` every 15 minutes (`vercel.json:36-37`), Bearer `CRON_SECRET` (name only; `route.ts:5-18`), max 5 attempts, oldest 50 jobs older than 2 minutes. `withClient` replaces `{client}` in bank text (`src/lib/supplier-assessment/clientText.ts`).
- Scripts (jobs only): `src/scripts/migrate/supplier-rescore.ts` (re-scores stored assessments), `scripts/translate-supplier-content.ts` (bank translation).

## Edge cases and quirks

- Q1 `bestScore`/band use the validated score only after review; before that the "provisional" auto score is shown. KEEP.
- Q2 A critical red flag forces High risk even with a high numeric score. KEEP.
- Q3 Evidence cap applies at ≥75% only; weaker answers are not penalised for missing files. KEEP.
- Q4 Route `accept-evidenced` fills all unreviewed shown answers from the self percent, not only evidenced ones. DECIDE (name vs behaviour).
- Q5 `closeAction` closes the assessment without setting `reviewed_at`; `sendActions` can be called again in `action_plan_sent` for more questions. DECIDE.
- Q6 A supplier whose login exists but whose contact email differs silently gets the contact email overwritten with the login email (C2, C7). KEEP.
- Q7 `sa_org_suppliers.tier` is never set from the form or import. DECIDE.
- Q8 The question column `refs` is no longer editable in the app. DECIDE.
- Q9 Actions sent before 3 Nov 2026 hold English fix text (`src/models/supplier-models/Actions.ts:63` comment). KEEP (data migration note).
- Q10 Campaigns with no assessments are hidden from the list (`listCampaigns`). KEEP.
- Q11 Duplicate campaign name check follows database collation (case and trailing-space insensitive). DECIDE.
- Q12 `getSupplierUser` takes the first login ordered by `users.id` when several exist. DECIDE.
- Q13 The environment dashboard keeps a legacy JSON-blob parser that is unreachable because the field-key filter removes its key (`supplier-env/route.ts:159-162,231-262`). FIX (drop it, do not rebuild it).
- Q14 The environment dashboard error returns the raw `error.message` to the user (`supplier-env/route.ts:374-380`), against the rule of not exposing raw errors. FIX.
- Q16 On the environment dashboard `vc_pct_assessed` zero values are ignored for site submissions but counted for corporate disclosures, so the average mixes two rules (`supplier-env/route.ts:198,308-310`). DECIDE.
- Q17 In validated mode a question the reviewer has not levelled scores 0 and is absent from gaps and `meetsRequired`, but still raises a red flag from the supplier's picked options (`src/lib/supplier-assessment/scoring.ts:225,232,241,270`). DECIDE.
- Q18 After a declined extension the supplier can ask again; after an approved one it cannot (`src/models/supplier-models/Actions.ts:312-313`). KEEP.
- Q19 A supplier who ticks only some pending clients on the welcome page keeps being redirected there until every pending client is consented (`src/models/supplier-models/SupplierPortal.ts:10-29`, `(portal)/layout.tsx:14-15`). DECIDE.
- Q15 "Select high risk" on the send screen relies on the inherent risk captured at supplier creation. KEEP.

## Open questions

- Shared components under `src/components/supplier-assessment/` (`QuestionForm`, `QuestionnaireBuilder`, `QuestionCard`, `QuestionFilters`, `QuestionImport`, `AnswerView`, `ScoreRing`, `ThemeBars`) are described from the schemas and routes they call, not read line by line. Exact field layout of the question form, builder and answer screen should be confirmed.
- Who writes `sa_campaigns.translations` and `sa_actions.translations`? json-shapes.md says untraced; the code queues them through `queueTypedText`.
- Can one supplier have several logins (`sa_supplier_users`)? Code takes the first.
- Exact first fields of the send form beyond those listed.
- Whether the Excel dropdown lists in both templates match the live category list.

## Sources

Libraries `src/lib/supplier-assessment/`: scoring.ts, answers.ts, status.ts, refs.ts, errors.ts, routeAuth.ts, themes.ts, supplierSchema.ts, questionSchema.ts, themeSchema.ts, evidenceSchema.ts, bankHandlers.ts, questionImport.ts, translation.ts, emails.ts, notify.ts, clientText.ts. Models `src/models/supplier-models/`: Assessments, Actions, Campaigns, Suppliers, SupplierPortal, SupplierUser, Files, Dashboard, Questions, Questionnaires, Pillars, Themes. Routes: `src/app/api/supplier-assessment/**`, `src/app/api/supplier-portal/**`, `src/app/api/admin/supplier-assessment/**`, `src/app/api/cron/supplier-translations/route.ts`, `src/app/api/esg-dashboard/environmental/supplier-env/route.ts`. Pages: `src/app/(user)/supplier-assessment/**`, `src/app/(supplier)/supplier/**` (`(portal)/{page,layout}.tsx`, `RequestsView.tsx`, `SupplierHeader.tsx`, `actions/ActionsView.tsx`, `results/{page,ResultsView}.tsx`, `assessments/[ref]/page.tsx`, `welcome/{page,WelcomeView}.tsx`), `src/app/admin/supplier-assessment/**` (`layout.tsx`, `_components/SideNav.tsx`, `themes/ThemesView.tsx`, `question-bank/{page,QuestionBankView}.tsx`, `question-bank/import/`, `questionnaires/{page,QuestionnairesView,builder/page}.tsx`, `client-questions/`, `client-question-creation/`). Config: `src/lib/feature-access/{catalog,routes}.ts`, `src/lib/admin-access/routes.ts`, `vercel.json`. Messages: `src/messages/en/supplierAssessment.json`.
