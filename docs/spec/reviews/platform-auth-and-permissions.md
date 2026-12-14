# Review: _platform/auth-and-permissions.md

Reviewer: fresh independent reviewer. Selection: seeded sample (Python random, seed 20261212) over the 40 numbered claim groups of the spec, then widened to every claim group touching the corrected rows. No live requests. Source is read only.

## Claims checked (15)

|#|Claim|Citation|Verdict|
|---|---|---|---|
|1|Sign-in password 8 (config) to 50, email required|`src/app/(auth)/login/Validation.tsx:5`|Confirmed|
|2|Expiry strictly earlier than now blocks sign-in with subscription_end; missing expiry skips|`src/lib/auth.ts:232`|Confirmed|
|3|Session status reasons, impersonation exemptions, catch returns active|`src/app/api/auth/session-status/route.ts:20`|Confirmed|
|4|Impersonation 30 days, needs organizations.context_switch, message|`src/lib/auth.ts:208`, `src/lib/auth.ts:425`|Confirmed|
|5|Developer sign-in messages, seven-day HTTP-only cookie|`src/app/developer/login/actions.ts:21`, `src/app/developer/login/actions.ts:47`|Confirmed; exception message missing (corrected)|
|6|Session 30 days, refresh one day, cookie cache 90 days|`src/lib/auth.ts:521`, `src/lib/auth.ts:534`|Confirmed; session payload fields missing (added)|
|7|Change password subject rules, raw admin may target others|`src/app/api/(admin)/user/change-password/route.tsx:24`|Confirmed; status-code and session-invalidation behavior missing (added)|
|8|Root navigation order and site assignment rules|`src/app/page.tsx:15`, `src/app/page.tsx:45`|Confirmed|
|9|Client layout gates (role, assignment, expiry, site limit)|`src/app/(user)/layout.tsx:26`, `src/app/(user)/layout.tsx:106`|Confirmed|
|10|Default staff permission sets|`src/types/admin-access.ts:56`|Confirmed|
|11|Individual grant replacement rules|`src/app/api/admin/role-management/users/[userId]/permissions/route.ts:22`|Confirmed; messages missing (added)|
|12|Read-only allowlist|`src/lib/impersonation/readOnlyRoutes.ts:3`|Confirmed|
|13|Site lock rules|`src/app/api/(admin)/site/lock/route.tsx:35`|Partly wrong: "Site limit decides lock requirement" omitted the exact-count rule (corrected)|
|14|Org audit log OA and owner only|`src/models/log-models/auditAccess.ts:5`|Confirmed|
|15|Org user limit tiers|`src/app/api/(user)/org-users/insert/route.tsx:69`|Confirmed; limit of zero means unlimited, global email check, mail failure behavior missing (added)|

Further checks that produced corrections: feature gate org-admin test `src/proxy.tsx:144`, `src/proxy.tsx:161`; approvals feature mapping `src/lib/feature-access/routes.ts:126`.

## Corrections applied

1. Org-admin-only gate and raw-admin bypass apply only to the exact decarbonization key (and reports.brsr prefix, the five dashboards). Per-tab decarbonization keys skip it. Evidence `src/proxy.tsx:144`, `src/proxy.tsx:161`.
2. Approval pages are mapped to ghg or esg_data; the spec said they were unmapped. Evidence `src/lib/feature-access/routes.ts:126`.
3. Matrix: operational metrics verify (PATCH) is OA only; update, create and delete are site-scoped. Spec said update was OA only. Evidence `src/app/api/operational-metrics/update/route.ts:99`, `src/app/api/operational-metrics/update/route.ts:25`.
4. Matrix: organization intensity create and update have no role test, only an organization match; calculation returns no status code on refusal.
5. Matrix: emission factor and question builder writes need only the .view key; the spec said writes use per-module keys.
6. Matrix: sync, developer APIs, help request, test routes have no sign-in check (new quirks).
7. Added the shared gate path-to-key map, role-management route messages, password change details, audit events, session payload.

## Missing rows supplied

Matrix rows were separated per inventory module: calculation, dashboard, intensity, operations, factors, question-builder, resources, notifications, translations, sync and remove now each have a row. Every inventory module has a row.

## Residual gaps

Per-route guards inside materiality, suppliers, esg, calculation, reports and kpi were not enumerated. Whether the user role is creatable remains open. Remove-module pages and the sentry sample route were not read.

## main-dev update (d4a35ffd2)

Re-verified against D:/esgtech-maindev: all 97 cited files were checked against the drift list; the 16 changed files were diffed and re-read.

Claims re-verified and updated:
- Shared gate (`src/proxy.tsx`): staff-context drop now reads `sessionUser.is_impersonate` (:50-52); org-admin role test covers `decarbonization` and every `decarbonization.*` key (:144-145). Cites after line 144 moved by one (:162, :180, :206).
- Feature catalog, routes and server files: all line cites moved (catalog +9 to +22, routes +7 to +21, server +3 to +7). The admin permission map (`src/lib/admin-access/routes.ts`) is unchanged and its rows stay valid.
- Session and account rows: `AuthUser.ts` now has a throwing reader (`readAuthSession`, :13) and the cached wrapper (:57); `session-status` uses the throwing reader, logs errors, and a failed lookup answers active (:7, :44). Login page no longer signs out a valid session (`LoginForm.tsx:23`). `(user)/layout.tsx` cites moved by one line.

Changed behaviour:
- KPI Monitoring is now an Enterprise feature: `kpi_monitoring` and `reports.kpi` follow the plan (enterprise enabled, custom saved or enabled, others hidden) and are re-derived on read and save; the old default of enabled in saved matrices is gone (`catalog.ts:267-275`, `server.ts:53-78`).
- New keys: seven `kpi_monitoring.*` children and `reports.kpi` with preview and download. New routes mapped: `/kpi-monitoring` by section, `/kpi-monitoring/library`, `/kpi-monitoring/my-kpis`, `/reports/kpi/...`, `/api/kpi-report-preview`, `/api/export-kpi-report-docx` (`routes.ts:107`, :139, :196, :239, :267).
- KPI is limited to org_admin and raw admin by the user-state filter (`catalog.ts:325`) and checks in pages, actions and report routes, not by the gate's role test.
- Decarbonisation: the earlier per-tab gap is closed at the gate; the baseline route (`targets/[id]/baseline`, GET and POST) maps to `decarbonization.targets`; action-ai-demo and action-recommendations routes are deleted; `mayManageActions` now lives in a 12-line `selected-actions.ts` (:10).
- Matrix rows kpi, decarbonisation, remove, reports rewritten; the (kpi) route group no longer exists, its checks moved to `(user)/kpi-monitoring` and `src/server/reports/kpi-roadmap/response.ts`.

Removed: the old KPI row citations to `(kpi)/layout.tsx`, `(kpi)/kpi-monitoring/**`; the FIX on per-tab decarbonisation keys (now KEEP); the viewer-role question (closed); the AI demo row.

Added open questions: KPI limited to org_admin and raw admin versus per-key states; dead decarbonisation route names (restore, sbti-readiness-summary).

Gaps: `service-layer` baseline authorisation was read at `target.service.ts:105`, :132, :1556 but `authorizeTarget` itself was not opened. KPI service audit writers not traced for value saves.
