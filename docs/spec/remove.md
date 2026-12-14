# Remove candidates and development-only features

## Purpose
Distinguish sample endpoints from operational workflows. A legacy KPI address still sends users to a live destination. Removal is a decision for the product owner. (src/app/(user)/experimental/kpi-monitoring/page.tsx:20)

The Action AI demonstration (page, endpoint, service) and the fictional KPI report preview page no longer exist on main-dev. The earlier candidates for those are closed (see Open questions).

## Actors and permissions
The sample GET handlers below have no local user check. [Platform access](_platform/auth-and-permissions.md) may add other restrictions. (src/app/api/test/route.ts:4, src/app/api/test-schema/route.ts:4, src/app/api/sentry-example-api/route.ts:9)

The legacy KPI redirect now sits under the signed-in user layout: no session redirects to `/login`, platform admins to `/`, suppliers to `/supplier`, and a feature whose key is listed in the `x-required-features` header and is not enabled redirects to `/feature-unavailable`. (src/app/(user)/layout.tsx:19-31, src/app/(user)/layout.tsx:113-116)

## Data
The schema test reads the BRSR definition. No independent production entity is declared here. See [data model](_platform/data-model.md). (src/app/api/test-schema/route.ts:5)

## Operations
### Check service response
GET /api/test returns status ok. GET /api/test-schema returns the BRSR form schema. Both are removal candidates because they expose diagnostics without an assessment operation. (src/app/api/test/route.ts:5, src/app/api/test-schema/route.ts:5)

### Exercise error monitoring
The Sentry example page calls the sample endpoint and deliberately raises a browser error. The API returns a disabled-for-build-testing message. These are sample event producers. (src/app/sentry-example-page/page.tsx:55, src/app/sentry-example-page/page.tsx:60, src/app/api/sentry-example-api/route.ts:12)

## Dependencies found by reference search
Searched src and tests (excluding node_modules, scratch, docs) for each item on main-dev.
* `/api/test`: no caller anywhere. It imports the database client but never uses it. Safe to remove. (src/app/api/test/route.ts:2, src/app/api/test/route.ts:5)
* `/api/test-schema`: no caller anywhere (the only other hit is an unrelated fixture string in `tests/scripts/action-fixtures.test.ts:250`). Safe to remove. (src/app/api/test-schema/route.ts:5)
* `/api/sentry-example-api`: called only by the Sentry example page. Both are removable together. (src/app/sentry-example-page/page.tsx:55)
* `/experimental/kpi-monitoring`: no link in the app produces it. It is still named in the active-menu logic, the feature gate and tests, so those references must go with it. (src/components/Header/NavigationLink.tsx:113, src/components/Header/NavigationLink.tsx:146-153, src/lib/feature-access/routes.ts:244, src/lib/feature-access/featureAccess.test.ts:337, tests/kpi-monitoring/kpi-feature-access.test.ts:41-42)
* Action AI demonstration: gone. `action-ai-demo` page, client, API route and service have no files and no references in `src`, and `actionAiDemoEnabled` and `mayUseActionAiDemo` are no longer referenced anywhere. The live action-recommendations endpoint they once fed has also been removed (see [decarbonisation](decarbonisation.md)). Nothing remains to remove.
* KPI report preview page `/experimental/kpi-report-preview`: gone. `PrintControlBar`, `ReportDeckView` and the `(kpi)/kpi-monitoring/report-deck` folder have no files and no references. The live report workspace now renders `KpiRoadmapPreview` and calls `/api/kpi-report-preview` (a separate, live API route gated as `reports.kpi.preview`). That API and its feature key are not candidates. (src/app/(user)/reports/KpiReportWorkspace.tsx:51, src/app/(user)/reports/KpiReportWorkspace.tsx:165, src/lib/feature-access/routes.ts:140)

## Calculations
None. The sample endpoints compute nothing. The earlier fictional estimate was removed with the demonstration.

## Screens
* The legacy KPI address redirects to /kpi-monitoring, preserving repeated parameters and omitting undefined values. The page moved from the `(kpi)` route group to `(user)`; the `(kpi)` group no longer exists. (src/app/(user)/experimental/kpi-monitoring/page.tsx:11, src/app/(user)/experimental/kpi-monitoring/page.tsx:20)
* The Sentry page provides a test button and documentation links. (src/app/sentry-example-page/page.tsx:43, src/app/sentry-example-page/page.tsx:55)

## Reports and exports
None. The fictional KPI report preview page was removed; see [KPI](kpi.md) for live exports.

## Edge cases and quirks
DECIDE whether old KPI links still need a redirect. The experimental path is not proof that the target is unused. (src/app/(user)/experimental/kpi-monitoring/page.tsx:20)

FIX: three KPI route checks still name `/experimental/kpi-monitoring` (menu highlighting, feature gate, tests), so deleting the redirect page means editing all of them. (src/components/Header/NavigationLink.tsx:113, src/lib/feature-access/routes.ts:244)

KEEP: the redirect now needs a signed-in session and the user layout's feature gate, so a signed-out visitor to an old bookmark lands on `/login` and loses the query. (src/app/(user)/layout.tsx:19-21)

## Open questions
1. Does monitoring use the test response? External monitoring outside the repository cannot be checked from source; no in-repo caller exists. (src/app/api/test/route.ts:5)
2. Closed: the Action AI demo and the fictional report preview page no longer exist on main-dev, so their acceptance-testing use is moot.
3. Does anything outside the repository still link to `/experimental/kpi-monitoring`? Not knowable from source.

## Sources
See the [five inventoried entries](inventory.md#remove); three of them (the demonstration page, its endpoint, the report preview page) are gone on main-dev, so only the sample endpoints, the Sentry page and the legacy KPI redirect remain. Developer mapping tools are listed under [sync](sync.md) because they have separate operations.
