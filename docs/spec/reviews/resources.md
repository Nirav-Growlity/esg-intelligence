# Review: resources.md

Reviewer: independent, fresh. Selection method: every distinct factual claim in the Actors, Operations, Screens and Edge cases sections was enumerated; the first 26 were read at source in D:/esgtech-main-dev (read only), with extra weight on authentication claims. No live requests. No secrets read (env names only).

## Claims checked

|#|Claim|Citation|Verdict|
|---|---|---|---|
|1|Help submit route has no identity check; user, name, org come from the body|src/app/api/(user)/help/insert/route.tsx:12-20|CONFIRMED; no proxy or feature gate either (src/lib/admin-access/routes.ts:3-63, grep of src/lib/feature-access) (fixed, Actors)|
|2|Upload happens before validation|route.tsx:23-47|CONFIRMED, gap: no size check before the upload, unsanitised key, client-declared MIME (fixed)|
|3|Subject 3 to 50, description 10 to 500|src/app/(user)/help/Validation.tsx:17-24|CONFIRMED|
|4|File optional, size and MIME tests|Validation.tsx:25-36|CONFIRMED|
|5|Key format `help/<userId>_<name>_<date>.<ext>`|src/utils/r2-storage.ts:215|CONFIRMED|
|6|Content type from the base name (open question 8)|r2-storage.ts:221, :459-490|RESOLVED: lookup on name without extension, so effectively `application/octet-stream` (fixed)|
|7|Insert fields, empty string when no file|route.tsx:49-58|CONFIRMED|
|8|Org lookup then mail to admin mailbox|route.tsx:60-69|CONFIRMED|
|9|Any error returns `data: {}`, status error, message|route.tsx:77-82|CONFIRMED|
|10|Mail merge fields and fallback HTML|src/utils/send-mail.tsx:279-288, :142-143|CONFIRMED|
|11|Limit is 50 MiB, server text says 10 MB|src/config.tsx:701, src/translate/index.ts:143|CONFIRMED|
|12|Supported MIME list|src/config.tsx:690-700|CONFIRMED|
|13|Section lookup is first substring match, no ordering, three reads|src/models/resource-models/GetResourcesCategory.tsx:7-33|CONFIRMED, gap: LIKE wildcards unescaped (fixed)|
|14|Error returns `data: {}` and the screen crashes|GetResourcesCategory.tsx:46, src/app/(user)/resources/[...slug]/page.tsx:18, ResourceMenuNav.tsx:26|CONFIRMED statically (runtime not exercised)|
|15|One card per category with first-row title, raw HTML body|src/app/(user)/resources/[...slug]/ResourceContent.tsx:21-57|CONFIRMED|
|16|Menu click on a category without card fails|src/app/(user)/resources/ResourceMenuNav.tsx:12-15|CONFIRMED|
|17|`/resources` redirects to guidance|src/app/(user)/resources/page.tsx:4|CONFIRMED|
|18|Admin guard `resources.view`, denied to access-denied, no session to login|src/app/admin/resources/layout.tsx:4, src/models/user-models/AdminAccess.ts:106-114|CONFIRMED|
|19|Role `admin` redirected to `/`, supplier to `/supplier`|src/app/(user)/layout.tsx:26-32|CONFIRMED|
|20|`resources.view` not in default admin lists|src/types/admin-access.ts:56-75|CONFIRMED; per-user grants exist (AdminAccess.ts:85-89) (fixed)|
|21|Menu item shown with `resources.view`|src/components/layouts/AdminLayout.tsx:112-113|CONFIRMED|
|22|`/help` link in top bar; no `/resources` link|src/components/layouts/UserLayout.tsx:674; grep src/components/layouts|CONFIRMED|
|23|help-docs redirect inside try, catch shows not found|src/app/help-docs/[...slug]/page.tsx:17-29|CONFIRMED statically; gap: no auth (fixed)|
|24|File viewer prefixes, traversal check, one-hour link|src/app/file/[...slug]/page.tsx:12-56|CONFIRMED; exposure widened to all allowed prefixes (fixed)|
|25|Admin breadcrumb points to client route|src/app/admin/resources/[...slug]/ResourceContent.tsx:9|CONFIRMED|
|26|Impersonation rule on POST (edge case)|src/proxy.tsx:29-37, src/lib/impersonation/readOnlyRoutes.ts:3-22|RESOLVED: blocked with 403 (fixed)|

## Corrections applied to resources.md

1. Actors: help API, `/help-docs` and `/file` are public, with the missing gates cited; impersonation exemptions; per-user permission grants.
2. Operation 1 step 2 and 3: content type wrong; no pre-upload size check; unsanitised key.
3. Operation View a resource section: LIKE wildcard note.
4. Open a help file: no auth, key probing.
5. Edge cases: file preview exposure widened; impersonation resolved; two rows added (content type, unsanitised key).
6. Open questions 5 narrowed, 7 and 8 closed.

## Residual gaps

- Open question 1 and 2 (who writes resources, who reads `contact_us`) are confirmed by grep (only the cited read and write exist) but intent is unknowable from source.
- Question 5: which users actually hold `resources.view` needs the database.
- Runtime behaviour of the crash and help-docs redirect quirks not exercised (static reading only).
- Question 4 asks for a fix in a platform doc, outside this review's scope.

## main-dev update (d4a35ffd2)

Re-verified against D:/esgtech-maindev: all 11 drifted cited files. The four resources nav components and `AdminLayout.tsx` changed only in dark-mode classes; behaviour and line cites unchanged. The help route, help form, help-docs page, file page, storage and mail files are not in the drift list and were not changed.

Changed:
- `(user)/layout.tsx` cites moved up by one line (17, 20, 25-30, 40, 49, 95, 99); `UserLayout.tsx` help icon cite is now :642 (was :674).
- `src/db/db-types.ts` cites renumbered for `contact_us` (:424-430) and the three resource tables (:1820-1843); fields unchanged.
- `src/app/file/layout.tsx` now sets the title through metadata and wraps content in a plain container instead of its own document shell (:3, :12); the Auth statement still holds (no session check).
- `src/proxy.tsx` cites unchanged (:29-37); `src/lib/feature-access/routes.ts` still has no entry for help, resources or file.

Removed: none. Added: the file layout note above.

Gaps: no new open questions; the existing ones (who writes resource rows, who reads `contact_us`) still cannot be answered from source.
