# Review: remove.md

Reviewer: independent, fresh. Selection method: every distinct claim in the spec was enumerated (page, endpoints, response messages, guards, role rule, redirect, mock scenarios) and the first 15 were read at source in D:/esgtech-main-dev (read only), plus reference greps for dead-code status. No live requests.

## Claims checked

|#|Claim|Citation|Verdict|
|---|---|---|---|
|1|GET /api/test returns status ok|src/app/api/test/route.ts:5|CONFIRMED (also imports unused db, :2)|
|2|GET /api/test-schema returns BRSR schema|src/app/api/test-schema/route.ts:5|CONFIRMED|
|3|Sentry API returns disabled message|src/app/api/sentry-example-api/route.ts:12|CONFIRMED|
|4|Sentry page calls sample endpoint then throws|src/app/sentry-example-page/page.tsx:55,60|CONFIRMED|
|5|Demo enabled only in development with flag|src/services/decarbonisation/action-ai-demo.ts:6-8|CONFIRMED|
|6|Role org_admin and not impersonating|action-ai-demo.ts:10-12|CONFIRMED|
|7|404 / 401 / 403 role messages|src/app/api/user/decarbonisation/action-ai-demo/route.ts:12,14,16|CONFIRMED, citations wrong (fixed)|
|8|Foreign origin 403|route.ts:18-21|CONFIRMED, only when header present (fixed)|
|9|Four profiles, strict body, 400 message|route.ts:9,22-23|CONFIRMED|
|10|Participation recheck, 503 fallback|route.ts:24-35|CONFIRMED|
|11|Missing provider 503|route.ts:36-38|CONFIRMED|
|12|Limit four per 60 s, 429|route.ts:39-41|CONFIRMED|
|13|Legacy KPI redirect keeps repeated params|src/app/(kpi)/experimental/kpi-monitoring/page.tsx:11-20|CONFIRMED|
|14|Demo page 404 when disabled or unauthorized|src/app/(user)/decarbonisation/action-ai-demo/page.tsx:9,11|CONFIRMED|
|15|Preview scenarios standard, multi-kpi, multi-year, combined, empty|src/app/experimental/kpi-report-preview/page.tsx:15-17|CONFIRMED|
|16|Inventory has "eight" paths|inventory.md remove section|CONTRADICTED: five entries (fixed)|
|17|/api/test, /api/test-schema unused|grep of src, tests, config|CONFIRMED: no references|
|18|Sentry API unused apart from its page|grep|CONFIRMED|
|19|Demo is isolated and removable|src/app/api/user/decarbonisation/targets/[id]/action-recommendations/route.ts:21,201,256|CONTRADICTED: helpers feed a live endpoint (fixed)|
|20|Preview is a fictional page only|src/app/(kpi)/kpi-monitoring/report-deck/ReportDeckView.tsx:7,117|CONTRADICTED: live deck imports its PrintControlBar (fixed)|

## Corrections applied to remove.md

1. Demo route citations replaced with the real lines and check order; origin check is conditional; strict body noted.
2. Added "Dependencies found by reference search" with per-item verdicts.
3. Sources: five inventoried entries, preview added explicitly.
4. Open question 1 narrowed: no in-repo caller; external monitoring unknowable.

## Residual gaps

- Whether external uptime monitoring calls /api/test.
- Page-level reference of /experimental/kpi-monitoring by external bookmarks.

## main-dev update (d4a35ffd2)

Re-verified against D:/esgtech-maindev (drift list tmp/drift/remove.md, 11 of 15 cited files changed).

Claims re-verified:
- Legacy KPI redirect (query copy, repeated params, redirect target): CONFIRMED at the new path `src/app/(user)/experimental/kpi-monitoring/page.tsx:11-20`; the `(kpi)` route group no longer exists.
- Reference search for `/experimental/kpi-monitoring`: references remain at `NavigationLink.tsx:113,146-153`, `feature-access/routes.ts:244` (was 225), `featureAccess.test.ts:337`, `tests/kpi-monitoring/kpi-feature-access.test.ts:41-42` (was 37). Line numbers updated, one extra src test reference added.
- `/api/test`, `/api/test-schema`, `/api/sentry-example-api`, Sentry page: files unchanged and not in the drift list; callers re-grepped, still none (Sentry API only from its page).
- Actor rules for the redirect: read `src/app/(user)/layout.tsx` (new location puts it behind the signed-in layout and feature gate).

Changed or removed:
- Removed the Action AI demonstration entirely (page, client, route, service and its 404/401/403/400/429 operation, data profiles, calculation note). Files deleted on main-dev; `actionAiDemoEnabled` and `mayUseActionAiDemo` no longer referenced anywhere.
- Removed the fictional KPI report preview page and the PrintControlBar dependency note: `report-deck` folder deleted, no references. `KpiReportWorkspace.tsx` was rewritten and now renders `KpiRoadmapPreview`; `/api/kpi-report-preview` is a live, separate API (`routes.ts:140`).
- Dropped the "action-recommendations endpoint depends on demo helpers" finding: that route is deleted too.
- Reports and Calculations sections reduced to "None".
- Open questions: closed the preview acceptance-testing question; added external bookmarks question.

Added:
- Permission note for the redirect under the `(user)` layout, plus an edge case that signed-out visitors land on `/login` and lose the query.

Gaps:
- Did not trace the contents of `KpiRoadmapPreview` or the rest of the rewritten `KpiReportWorkspace.tsx`; belongs to the KPI/reports specs.
- External monitoring and bookmarks remain unknowable from source.
