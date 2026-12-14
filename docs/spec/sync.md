# Sync (Growlity content sync and developer mapping tools)

Citations are relative to the read-only source snapshot `D:/esgtech-maindev` (origin/main-dev at d4a35ffd2). Platform context: [_platform/auth-and-permissions.md](_platform/auth-and-permissions.md), [_platform/data-model.md](_platform/data-model.md), [_platform/jobs-and-schedules.md](_platform/jobs-and-schedules.md), [_platform/integrations.md](_platform/integrations.md), [_platform/ai-features.md](_platform/ai-features.md).

## Purpose

Two unrelated internal tools share this module:

1. **Growlity content sync.** Copies published articles from the Growlity company website into the AI assistant's knowledge base as global (no organization) documents. Runs daily by cron and on demand by admins (`src/services/growlity/syncService.ts:22`, `vercel.json:23-26`).
2. **Developer ESG mappings.** A separate login and screen for Growlity developers to edit BRSR and GRI framework mapping labels on the ESG form config. Edits go to a table and can be written back into the JSON config files (`src/app/developer/mappings/page.tsx:5`, `src/app/api/developer/mappings/sync/route.ts:24`).

## Actors and permissions

| Tool | Who | Enforcement | Cite |
|---|---|---|---|
| Content sync, manual (POST run, GET list) | Platform admin with permission `ai_settings.view` | Route calls `authorizeAdminPermission("ai_settings.view")`. On failure: message "Unauthorized", status error, HTTP status from the check | `src/app/api/admin/growlity-sync/route.ts:12-15`, `:51-54` |
| Same route, path-level rule | Path prefix `/api/admin/growlity-sync` maps to `ai_settings.view` | | `src/lib/admin-access/routes.ts:34-41` |
| Content sync, scheduled | Caller sending `Authorization: Bearer <CRON_SECRET>` (env var name only) | Header compared to the env value. Mismatch: "Unauthorized", status error, no HTTP status set (the formatter then defaults errors to HTTP 500, `src/utils/response-format.tsx:25-30`). If the env value is unset the expected header becomes the literal text `Bearer undefined`, so a caller sending that text passes. Other cron routes refuse every call when the secret is unset (`src/app/api/cron/materiality-auto-close/route.ts:6`, `src/app/api/cron/supplier-translations/route.ts:6`) | `src/app/api/growlity-sync/route.ts:8-11` |
| Sync buttons on screen | Only users whose role is exactly `admin` see Sync Now and Full Re-sync | Page passes `isAdmin = role === "admin"` | `src/app/admin/ai-settings/page.tsx:14`, `src/app/admin/ai-settings/GrowlitySyncClient.tsx:99` |
| Developer login | Rows in table `developer_users` (separate from normal users) | Username plus bcrypt password compare | `src/app/developer/login/actions.ts:27-40` |
| Developer pages (`/developer/*` except login) | Any request carrying a cookie named `developer_session` | Proxy checks only that the cookie exists, not its signature or age | `src/proxy.tsx:180-187` |
| Developer APIs (`/api/developer/mappings`, `/sync`) | **Nobody is checked: unauthenticated.** No auth call in either handler. The proxy cookie gate tests `pathname.startsWith('/developer')`, which `/api/developer/...` does not match. The proxy matcher does run on the path, but `adminPermissionForPath` and the feature map have no entry for it, so no session or cookie is required. Anyone who can reach the server can read the table, overwrite it, and trigger writes to the config JSON files | `src/app/api/developer/mappings/route.ts:7-55`, `src/app/api/developer/mappings/sync/route.ts:24-184`, `src/proxy.tsx:180`, `src/proxy.tsx:210-212`, `src/lib/admin-access/routes.ts:3-63` |

Delete: the full re-sync deletes all Growlity documents (see Operations). The developer tools have no delete operation.

## Data

Links: [_platform/data-model.md](_platform/data-model.md).

**`ai_knowledge_docs` (written by sync).** Fields set by the sync (`src/services/growlity/syncService.ts:71-80`, `src/services/assistant/knowledgeStore.ts:244-253`):

| Field | Value |
|---|---|
| org_id | null (global document) |
| title | `[<Type label>] <content title, else listing title>`. Type labels: Blog, Case Study, Publication, Webinar (anything else falls to Webinar) (`syncService.ts:62-73`) |
| file_name | `growlity-<type>-<epoch ms>.txt` (`syncService.ts:74`) |
| file_type | "csv" (fixed, regardless of content) (`syncService.ts:75`) |
| file_size | character count of extracted text (`syncService.ts:76`) |
| source_url | article link (`syncService.ts:77`) |
| created_by | 0 (`syncService.ts:78`) |
| status | read by the list: values shown on screen are active, processing, error (`GrowlityDocs` list, `GrowlitySyncClient.tsx:79-83`). Chunking and status transitions belong to the knowledge store, not documented here (see Open questions) |

Growlity documents are identified only by `file_name` starting with `growlity-` (`knowledgeStore.ts:386-392`, `src/app/api/admin/growlity-sync/route.ts:58`).

**Article sources** (`src/services/growlity/scraper.ts:1`, `:84-98`):

| Type | WordPress REST collection on growlity.com |
|---|---|
| blog | posts |
| case-study | case-studie (sic) |
| webinar | webinar-and-events |
| publication | publication |

**`developer_users`.** Fields used: id, username, password (bcrypt hash) (`src/app/developer/login/actions.ts:27-43`). It is in the generated DB types with columns id, username, password and created_at (`src/db/db-types.ts:815-820`, `:2395`), though the login code still queries it with an untyped cast (`actions.ts:27`). Table creation is not in the migrations found (a search of `migrations/` and `scripts/` finds only the script below). Rows are created by a manual script that inserts the user, or resets the password when the username exists (`scripts/create-developer.ts:10-27`).

**`developer_esg_mappings`.** Created on demand by the API (`CREATE TABLE IF NOT EXISTS`) (`src/app/api/developer/mappings/route.ts:10-24`, `sync/route.ts:30-44`):

| Column | Type | Required | Notes |
|---|---|---|---|
| id | int auto-increment | yes | primary key |
| pillar, category, section | varchar(255) | no | added later by ALTER, errors swallowed (`sync/route.ts:47-51`) |
| file_path | varchar(1024) | yes | repo-relative path of the config JSON |
| field_id | varchar(255) | yes | field id, or the literal `root` for the whole file |
| title | text | no | widened from varchar(255) by ALTER (`sync/route.ts:53-59`, `migrations/2026_06_create_developer_esg_mappings.sql:5`) |
| brsr_mapping, gri_mapping | text | no | same widening |
| created_at, updated_at | timestamp | no | defaults to now, updated_at auto-updates |

Unique key: (file_path first 255 chars, field_id) (`route.ts:23`). No `org_id`: the table is platform-wide, not tenant data. The table is in the generated types (`src/db/db-types.ts:804-813`, `:2394`), but without the pillar, category, section columns that the API adds at request time. The ALTER statements run in two try blocks: the first ADD COLUMN that fails (column already exists, always true for tables created by this code) skips the other two in that block, and the MODIFY block behaves the same (`sync/route.ts:47-59`). The older migration file creates the table without pillar, category and section and with varchar(255) mapping columns (`migrations/2026_06_create_developer_esg_mappings.sql:1-12`).

**Read outside the developer tools:** the KPI report adapter reads `file_path`, `field_id`, `gri_mapping` for each selected catalogue (non-custom) KPI, matching on the KPI definition's config file and schema field id, trims non-empty values and joins several rows for one KPI with `; `. The read is skipped when the selection holds no catalogue KPI. A read failure is logged and ignored (`src/services/kpi-monitoring/kpi-report-data-adapter.ts:461-478`, `:513-520`). A one-off script also repoints `file_path` after a section split (`src/scripts/esg-sections/split-climate-targets-section.ts:131-142`).

**Cookie `developer_session`.** Value is JSON `{username, id, timestamp}` followed by `.` and an HMAC-SHA256 hex signature. Attributes: httpOnly, secure in production only, sameSite lax, path `/`, lifetime 7 days (`actions.ts:11-15`, `:43-53`). Signing key is env `BETTER_AUTH_SECRET`, with a hardcoded fallback string in code when unset (`actions.ts:9`). Value of the fallback is not reproduced here. No code verifies the signature: the only readers of the cookie name are the proxy (existence) and the login and logout actions (grep of `src/` for `developer_session`).

## Operations

### 1. Scheduled Growlity sync
- **Trigger:** cron `0 3 * * *` (daily 03:00, timezone not stated in config) calls GET `/api/growlity-sync` (`vercel.json:23-26`).
- **Input:** `Authorization` header only.
- **Validation:** Bearer token must equal env `CRON_SECRET` (`src/app/api/growlity-sync/route.ts:8-11`). If the env value is unset, the comparison is against the string `Bearer undefined` (open question 3).
- **Rules:** runs the incremental sync (operation 3). Max duration 300 s (`route.ts:5`).
- **Result:** `{data: {new, skipped, errors, details[]}, message: "Sync complete: N new, N skipped, N errors", status: "success"}`. On exception: message is the error message or "Failed to sync growlity content", status error (`route.ts:14-27`).
- **Side effects:** no audit record (contrast with operation 2).

### 2. Manual sync (admin)
- **Trigger:** POST `/api/admin/growlity-sync`, from the Sync Now and Full Re-sync buttons (`GrowlitySyncClient.tsx:48-58`, `:102-123`).
- **Input:** JSON body; `{"action":"full-resync"}` selects full re-sync, anything else (including empty or unparsable body) means incremental (`route.ts:17-18`).
- **Validation:** permission `ai_settings.view` (`route.ts:12`). The Full Re-sync button asks for confirmation: "This will delete all growlity articles and re-sync them from scratch. Continue?" (`GrowlitySyncClient.tsx:116`).
- **Rules:** runs operation 3 or 4. Then writes an audit record: action `sync`, module `ai_knowledge`, object type `ai_knowledge_docs`, object id 0, org null, summary `"Synced"` or `"Re-synced all"` + ` growlity.com content · N new, N skipped, N errors`, after-state = result plus `fullResync` flag (`route.ts:25-33`). Logged once at the end, not per article (`route.ts:24`).
- **Result:** same shape and message as operation 1 (`route.ts:35-39`). Failure message: error message or "Failed to sync growlity content" (`route.ts:42-46`). The audit write is inside the same try, so an audit failure reports the whole call as error although documents were already written.
- **Max duration:** 300 s (`route.ts:9`).

### 3. Incremental sync (`syncGrowlityContent`)
Ordered rules, per article from the combined listing (`syncService.ts:22-96`):
1. Fetch all article URLs from the four sources (`scraper.ts:128-136`). A failing page ends that source's paging silently and the articles already collected from earlier pages are kept, so a source fails to empty only when its first page fails (`scraper.ts:60-79`); a rejected source call is turned into an empty list (`scraper.ts:130-133`).
2. Skip if the listing title or URL contains "materiality" (case-insensitive); counted as skipped with message "Quarantined materiality topic" (`syncService.ts:30-38`).
3. Skip if a document with the same `source_url` exists and its status is not `error` (`syncService.ts:40-45`, `knowledgeStore.ts:413-421`). Counted as skipped, no message. Existing articles are never updated, even if edited on the website.
4. Fetch the article body by slug (last URL path segment, not URL-encoded) from the matching collection, first match only (`scraper.ts:100-126`). No match returns empty text. A non-OK HTTP status throws "HTTP <status> for <url>" (`scraper.ts:19`), which counts as an error with that message.
5. If text is empty or shorter than 50 characters: counted as error, message "Content too short or empty" (`syncService.ts:48-52`).
6. Skip if the fetched content title contains "materiality": skipped, message "Quarantined materiality content" (`syncService.ts:54-60`).
7. Insert the document (Data section) and count as new (`syncService.ts:71-83`). The knowledge store also refuses titles or file names containing "materiality" by throwing (`knowledgeStore.ts:234-240`), which here lands in the error branch (`syncService.ts:85-93`).
8. Any exception: counted as error with the exception message or "Unknown error" (`syncService.ts:85-93`). The store inserts the row with status `processing`, chunks and embeds the text, then sets `active` and the chunk count; any failure sets `error` with the message and rethrows (`knowledgeStore.ts:254`, `:271-324`). The failed row is kept, and step 3 ignores `error` rows, so every later run inserts another row for the same URL while the old error rows stay (edge case 18).
9. Wait 500 ms between articles (`syncService.ts:8`, `:95`).
10. After the pass, every error is retried once, each after a 1000 ms wait; error list and count are reset before the retry, so only retry outcomes are reported (`syncService.ts:98-114`, `:9`). The retry path repeats steps 2, 4-8 but not step 3 (`syncService.ts:122-180`).

Text extraction (`scraper.ts:23-42`): removes script and style blocks, replaces tags with spaces, decodes a fixed list of entities (nbsp, amp, lt, gt, quot, apostrophe, en and em dash, curly quotes), collapses whitespace.
Listing (`scraper.ts:52-82`): pages of 100, requesting only id, link, title; stops on an empty page or any error; 300 ms between pages.
Results are not cached: requests set `revalidate: 0` (`scraper.ts:18`).

### 4. Full re-sync (`fullResyncGrowlityContent`)
1. Delete every `ai_knowledge_docs` row whose `file_name` starts with `growlity-` (`knowledgeStore.ts:386-392`, `syncService.ts:185`). The delete is not scoped by `org_id` (they are all global documents).
2. Fetch the listing and run the per-article routine for each with a 500 ms pause; no existing-document check, so every article is re-inserted (`syncService.ts:190-196`).
3. Retry errors once as in operation 3 (`syncService.ts:198-214`).
- Quirk: the delete happens before the listing fetch. If growlity.com is unreachable, all four sources return empty lists silently and the knowledge base ends up empty with a "success" response (see edge cases).
- `deleteGrowlityDocs` returns `result.length` of a delete result, which is the result-array length, not a row count; the logged "Deleted N" is therefore unreliable (`knowledgeStore.ts:391`, `syncService.ts:186`).

### 5. List synced documents
- **Trigger:** GET `/api/admin/growlity-sync` on screen load and after each sync (`GrowlitySyncClient.tsx:33-46`).
- **Rules:** loads all knowledge docs with no filter, keeps those with `file_name` starting `growlity-` (`route.ts:56-58`). Because the filter is empty, other-tenant documents are loaded in memory before filtering; only Growlity ones are returned (see open question 4).
- **Result:** `{totalGrowlityDocs, docs:[{id, title, status, chunkCount, createdAt}]}`; message `"N growlity.com document(s) in knowledge base"` (`route.ts:60-73`).

### 6. Developer login
- **Trigger:** form submit on `/developer/login` (`src/app/developer/login/page.tsx:14-31`).
- **Inputs:** username, password (both required by the form and by the action).
- **Validation and messages** (`actions.ts:21-40`): missing either: "Username and password are required."; unknown user or wrong password: "Invalid credentials." (same message for both); any exception: "An unexpected error occurred during login: <message>" (raw exception text exposed, `actions.ts:58`).
- **Rules:** bcrypt compare against stored hash, set signed `developer_session` cookie (Data section), redirect client-side to `/developer/mappings` (`page.tsx:29`).
- **Side effects:** none besides the cookie; no login audit, no rate limit, no lockout found in these files.

### 7. Developer logout
`logoutDeveloper` deletes the cookie (`actions.ts:62-65`). No caller exists: a grep of `src/` for `logoutDeveloper` finds only its definition.

### 8. List mappings
GET `/api/developer/mappings`: creates the table if missing, returns all rows `{mappings: [...]}` (`route.ts:7-27`). Error: HTTP 500 `{error: <raw message>}` (`route.ts:28-31`). The screen sorts rows by `file_path` (`mappings/page.tsx:16-18`).

### 9. Save mappings to DB
- **Trigger:** "Save to DB" button, sends all rows currently on screen (`mappings/page.tsx:33-52`).
- **Input:** `{mappings: [{file_path, field_id, title, brsr_mapping, gri_mapping}]}`. No shape validation.
- **Rules:** for each row, insert, or on duplicate (file_path, field_id) update title, brsr_mapping and gri_mapping (`route.ts:39-48`). Pillar, category and section are not updated by this path.
- **Result:** `{success:true}`; on error HTTP 500 with raw message. Screen alerts "Saved to DB successfully" or "Failed to save to DB" (`mappings/page.tsx:41-48`).

### 10. Load from files (`files-to-db`)
- **Trigger:** "Load from Files" button; confirm text: "This will scan all JSON config files and update the DB. Existing DB edits might be overwritten. Proceed?" (`mappings/page.tsx:54-55`).
- **Rules** (`sync/route.ts:61-127`):
  1. For every pillar, category, section in the ESG schema data (`src/app/(user)/ESG_Data_Management/schema/esg-schema-data`), look for `<config>/universal/<pillar name>/<category code>/<section_code>.json` (`sync/route.ts:27`, `:68-69`). Missing files are skipped silently; unparsable files are logged and skipped (`:104-106`).
  2. Add one `root` row per file: title = file `title`, else `id`, else "Root"; brsr and gri from `framework_mappings.brsr` and `.gri`, else empty string (`:78-87`).
  3. Add one row per entry of `fields[]`: title = `label`, else `id`; mappings from the field's `framework_mappings`, else empty string (`:90-102`).
  4. Upsert each row, overwriting pillar, category, section, title and both mappings, so DB edits are lost (`:113-125`).
- **Result:** `{success:true, count}`; success alerts "Loaded from files successfully" and reloads the list; failure alerts "Failed to load from files: <message>" (`mappings/page.tsx:63-68`).

### 11. Sync to JSON files (`db-to-files`)
- **Trigger:** "Sync to JSON Files" button; confirm text: "This will overwrite the JSON files with the DB data. Proceed?" (`mappings/page.tsx:78-79`).
- **Rules** (`sync/route.ts:129-177`): group all rows by `file_path`; for each existing file parse JSON; for `root` rows set `framework_mappings.brsr` / `.gri` on the file object; for other rows find the field by id and set the same on the field; a mapping is written only when non-empty, so clearing a value in the DB never clears it in the file (`:155-157`, `:163-164`). Rewrite the file as 2-space JSON. Missing files are skipped with a warning; errors per file are logged and skipped.
- **Side effects:** writes to the application's own source tree on the server's disk (`path.join(process.cwd(), filePath)`, `:143`). On a read-only or serverless deploy this cannot persist (open question 5).
- **Result:** `{success:true, count: number of DB rows}` even when files were skipped (`:176`). Unknown action: HTTP 400 `{error:"Invalid action"}` (`:179`).
- Both sync actions also run table-creation and ALTER statements on every call (`:30-59`).

## Calculations

None. (No numeric formulas; the only thresholds are 50 characters of minimum article text `syncService.ts:48`, 500 ms and 1000 ms delays `syncService.ts:8-9`, 300 ms page delay and 100 per page `scraper.ts:2`, `:55`.)

## Screens

| Screen | Content | Actions | Empty / error | Access |
|---|---|---|---|---|
| AI Settings → "Growlity.com Content Sync" card (`GrowlitySyncClient.tsx:89-241`) | Description text, count "N article(s) in knowledge base", last-result summary (New / Skipped / Errors, expandable per-article status), table Title / Status / Chunks / Synced date, 10 per page with Prev / Next / page numbers | Sync Now, Full Re-sync (confirm). Buttons disabled and relabelled "Syncing..." while running | Empty: "No growlity.com articles synced yet." Error banner shows the response message or "Sync failed" / network error text (`:67-73`, `:174-177`) | Page for admin area; buttons for role `admin` only (`ai-settings/page.tsx:14`, `GrowlitySyncClient.tsx:99`). The page also renders for non-admins with org-filtered AI settings (`page.tsx:16`) |
| `/developer/login` (`src/app/developer/login/page.tsx`) | Username, password, Login button ("Authenticating..." while loading), inline error box | Submit | Error text from the action | Public |
| `/developer/mappings` "Developer ESG Mappings Manager" (`mappings/page.tsx:117-211`) | Rows grouped by `pillar / category / section` (fallback "Unknown" or file path); columns Field ID (root shown as "Whole File"), Title / Question, BRSR Mapping (input), GRI Mapping (input) | Load from Files, Save to DB, Sync to JSON Files; inline edit of the two mapping fields | Empty: "No data found in DB. Click "Load from Files" to begin."; "Loading / Processing..." indicator; browser alerts for failures | Cookie presence (proxy) |
| Developer layout (`src/app/developer/layout.tsx`) | Header "Growlity Developer Hub" on all pages but login; navigation area is empty | none | | Cookie presence |

## Reports and exports

None. The sync exports nothing. Its only output feeding other features is the global knowledge documents consumed by the AI assistant (see Active internal consumers).

## Edge cases and quirks

| # | Behaviour | Cite | Verdict |
|---|---|---|---|
| 1 | Materiality articles are excluded by title, URL and content title, and the store throws if one reaches it. Intentional "quarantine" | `syncService.ts:30-60`, `knowledgeStore.ts:234-240` | KEEP |
| 2 | Existing articles are never refreshed; only new URLs are added. Edited posts stay stale until a full re-sync | `syncService.ts:40-45` | DECIDE |
| 3 | Full re-sync deletes first, then fetches. A website outage yields an empty (or partial) knowledge base reported as success (source failures are swallowed) | `syncService.ts:185-190`, `scraper.ts:76-78`, `:130-133` | FIX |
| 4 | Documents are stored with file type "csv" and a `.txt` file name although they are plain text | `syncService.ts:74-75` | DECIDE |
| 5 | Growlity docs are recognised only by file-name prefix; user uploads named `growlity-…` would be listed and deleted by full re-sync | `knowledgeStore.ts:389`, `route.ts:58` | FIX |
| 6 | Scheduled route returns the error body without an HTTP error status on bad auth; manual route returns the check's status | `growlity-sync/route.ts:10`, `admin/growlity-sync/route.ts:14` | DECIDE |
| 7 | Scheduled runs write no audit record; manual runs do | `admin/growlity-sync/route.ts:25-33` | DECIDE |
| 8 | `Webinar` label is the fallback for any unknown type | `syncService.ts:62-69` | KEEP |
| 9 | Developer session is trusted on cookie presence alone in the proxy, never verified; the HMAC is produced but no verification code was found | `proxy.tsx:180-187`, `actions.ts:11-15` | FIX |
| 10 | Developer APIs have no authentication or authorization and write to a platform-wide table and to the server file system | `developer/mappings/route.ts`, `sync/route.ts` | FIX |
| 11 | Signing key falls back to a hardcoded string when the env secret is missing | `actions.ts:9` | FIX |
| 12 | A manual script creates a developer user with a fixed, publicly written default username and password (values not reproduced here) | `scripts/create-developer.ts:5-7`, `:29` | FIX |
| 13 | Login failure exposes raw exception text | `actions.ts:58` | FIX |
| 14 | Writing mappings back to files never clears a value; empty DB values are ignored | `sync/route.ts:156-157`, `:163-164` | DECIDE |
| 15 | Save to DB does not validate the payload; the DB can hold rows with no file | `developer/mappings/route.ts:36-48` | DECIDE |
| 16 | Table is created and altered at request time instead of by migration; ALTER errors are swallowed | `sync/route.ts:47-59`, `route.ts:10-24` | DECIDE |
| 17 | Developer mapping edits change the ESG form and report screens only after the files are written and the app is rebuilt or redeployed (those read the JSON files). The KPI report reads `gri_mapping` straight from the table, so DB edits affect KPI output at once | `sync/route.ts:170`, `kpi-report-data-adapter.ts:461-478`, `:513-520` | DECIDE |
| 18 | Entries that end in status `error` are never deleted by the incremental sync, and the duplicate check ignores them, so each run for a still-failing article adds another error row | `knowledgeStore.ts:316-324`, `:413-421`, `syncService.ts:40-45` | FIX |
| 19 | The script's default credential is also printed to the console and the login placeholder suggests the default username; rerunning the script resets that user's password | `scripts/create-developer.ts:15-20`, `:29`, `src/app/developer/login/page.tsx:56` | FIX |
| 20 | `CRON_SECRET` unset: scheduled sync accepts the header `Bearer undefined`, unlike other cron routes that refuse when unset | `growlity-sync/route.ts:9` | FIX |

### Removal candidates

| Item | Why a candidate | Cite |
|---|---|---|
| Developer login, layout, `developer_users`, `developer_session` | Internal developer utility; weak auth (quirks 9-13); no user-facing feature depends on it | `src/app/developer/**`, `src/proxy.tsx:180-187` |
| `logoutDeveloper` | No caller found | `src/app/developer/login/actions.ts:62-65` |
| `/api/developer/mappings` and `/sync` (unauthenticated) | Authoring aid for config files. Do not remove the table without a replacement: the KPI report reads GRI mappings from it | `sync/route.ts:61-177`, `kpi-report-data-adapter.ts:461-478`, `:513-520` |
| Developer layout navigation placeholder | Empty nav container | `src/app/developer/layout.tsx:14-16` |
| `scripts/create-developer.ts` | Manual provisioning script with a hardcoded default credential | `scripts/create-developer.ts:5-7` |
| Migration `2026_06_create_developer_esg_mappings.sql` | Superseded by the on-demand creation in the API (older column types) | `migrations/2026_06_create_developer_esg_mappings.sql:1-12`, `scripts/migrations/run_2026_06_migrations.ts:8` |
| Duplicate sync function bodies | `syncGrowlityContent` repeats the logic of `syncSingleArticle` (code, not behaviour; rebuild needs the behaviour once) | `syncService.ts:28-93` vs `:122-180` |

### Active internal consumers

| Consumer | What it uses | Cite |
|---|---|---|
| Vercel cron | GET `/api/growlity-sync`, daily | `vercel.json:23-26` |
| AI Settings page, Growlity card | GET and POST `/api/admin/growlity-sync` | `GrowlitySyncClient.tsx:35`, `:54`, `src/app/admin/ai-settings/page.tsx:41` |
| Admin route permission map | `/api/admin/growlity-sync` mapped to `ai_settings.view` | `src/lib/admin-access/routes.ts:34-41` |
| AI assistant knowledge retrieval | Reads `ai_knowledge_chunks` where `org_id` equals the caller's org or is null, so synced global docs are visible to every organization | `src/services/assistant/knowledgeStore.ts:160-171`, inventory entry [S32](inventory.md#services-32) |
| Developer tools | Page `/developer/mappings` calls both developer APIs | `src/app/developer/mappings/page.tsx:12`, `:36`, `:58`, `:82` |
| KPI monitoring report | Reads `gri_mapping` from `developer_esg_mappings` per KPI | `src/services/kpi-monitoring/kpi-report-data-adapter.ts:461-478`, `:513-520` |
| ESG form and report screens | Read `framework_mappings` from the JSON config files, which the developer tool writes (indirect consumer) | `src/app/(user)/ESG_Data_Management/Esg_data_Assesmnent_form/components/AssessmentHeader.tsx:61`, `src/app/(user)/ESG_Data_Management/report/summarycentrl.tsx:113-116` |

## Open questions

1. Who is allowed to use the developer tools in production, and are they used at all today? Nothing in the repo shows the current user list.
2. (Closed) `/api/developer/*` is not gated: the cookie check is a `/developer` prefix test (`src/proxy.tsx:180`) and the admin and feature maps have no entry. See Actors.
3. (Partly closed) With `CRON_SECRET` unset the route accepts `Bearer undefined` (`growlity-sync/route.ts:9`). Whether production sets the variable is unknown.
4. Is loading all knowledge documents to filter by file name in the list route (`route.ts:56-58`) intentional for cross-organization admins only? Access is limited to `ai_settings.view`, but the permission's scope across organizations is defined in [_platform/auth-and-permissions.md](_platform/auth-and-permissions.md).
5. Can the "Sync to JSON Files" action work in the production deployment (file system writable)? Unknown.
6. (Closed) No code calls `logoutDeveloper`; the layout has no logout control (`layout.tsx:12-17`).
7. (Closed) Status flow is `processing` on insert, `active` after chunks are saved, `error` with a message on failure (`knowledgeStore.ts:254`, `:309-323`). Chunk size and embedding detail stay in [_platform/ai-features.md](_platform/ai-features.md).
8. Is the cron timezone UTC? `vercel.json` does not state it.
9. (Mostly closed) The store accepts only pdf, xlsx, xls, csv as file type (`knowledgeStore.ts:227`), which explains "csv" for text; the author's intent is not stated.

## Sources

- `src/services/growlity/syncService.ts`, `src/services/growlity/scraper.ts`
- `src/app/api/growlity-sync/route.ts`, `src/app/api/admin/growlity-sync/route.ts`
- `src/app/admin/ai-settings/GrowlitySyncClient.tsx`, `src/app/admin/ai-settings/page.tsx`
- `src/services/assistant/knowledgeStore.ts` (lines 160-171, 223-290, 386-421)
- `src/lib/admin-access/routes.ts:34-41`, `vercel.json:14-39`
- `src/app/developer/layout.tsx`, `src/app/developer/login/actions.ts`, `src/app/developer/login/page.tsx`, `src/app/developer/mappings/page.tsx`
- `src/app/api/developer/mappings/route.ts`, `src/app/api/developer/mappings/sync/route.ts`
- `src/proxy.tsx:179-187`, `migrations/2026_06_create_developer_esg_mappings.sql`, `scripts/create-developer.ts`
- `src/services/kpi-monitoring/kpi-report-data-adapter.ts:461-478`, `:513-520`, `src/scripts/esg-sections/split-climate-targets-section.ts:131-142`, `src/utils/response-format.tsx:25-30`, `scripts/migrations/run_2026_06_migrations.ts:8`
- [inventory.md](inventory.md) sections `sync`, J3, S32
