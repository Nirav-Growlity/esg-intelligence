# dashboard

The GHG dashboard read API (M7, `docs/spec/dashboard.md`) and the staff landing's reads (M9, `docs/spec/navigation.md`). No models and no writes; every GHG figure comes from the totals engine in `ghg/totals/`.

## Owns

- `api.py`, mounted at `/api/v1/dashboard`: `GET /ghg` (`dashboard_ghg`) with `site` (`allsites` or a site id), `fromYear`, `fromMonth`, `toYear`, `toMonth`, `baselineYear`. The window defaults to this calendar year; a start after the end collapses to the end month (O1 rule 8). Years 1900 to 2100 and months 1 to 12, else 422.
- `staff.py`, mounted at `/api/v1/dashboard/staff` (staff with `dashboard.view`, read in platform scope): `GET /` (`dashboard_staff`) with the counts of undeleted orgs, live sites and undeleted users, the GHG total by both methods over every org (`rows.counted_everywhere`), and the 5 newest orgs, 10 newest live sites and 10 newest users (staff without an org left out); `GET /logins` (`dashboard_staff_logins`, `page`, `pageSize` up to 100, `from`, `to` as UTC days, a reversed range read open, a page past the end clamped); `GET /logins/all` (`dashboard_staff_logins_all`, every row in the range for the Excel file, 400 on a malformed or reversed date).
- `schemas.py`: `GhgDashboard` with `sites`, `hasAllSitesAccess`, `orgHasSites`, `scope3Selection`, `current` and `baseline` (`DashboardPeriod`: window, `totalDefra`, `totalProtocol`, `scope1`, `scope2`, `scope3Defra`, `scope3Protocol`, `avoided`, `monthly` cells, DEFRA and GHG Protocol categories, and the same per calendar year in `years`, where each year also carries `scopeMonthly`: twelve cells per scope total, `scope1`, `scope2`, `scope3Defra`, `scope3Protocol`, adding up to the year's totals, ADR 0031).

## Invariants

- Gate: the org has `ghg` and `dashboards.ghg` enabled, else 403 "Feature unavailable"; any client role may look. A site id unknown in the org, or locked, is 404; a site outside the caller's assignment is 403 (`site-token-resolver.ts` messages). All problem+json.
- Figures cover the sites the caller reaches (`sites.access.reachable_sites`); `orgHasSites` counts the whole org's live sites, as today (FIX kept).
- Amounts are decimal strings with every digit (`format(d, "f")`), never rounded; the screen rounds for display (C8). Both Scope 3 methods are always returned; the screen picks by `scope3Selection` (DEFRA headline when `both`, A8).
- The baseline window is April to March when the view is April to March, else the baseline calendar year (C7).
- Today's second implementation `/api/ghg-dashboard` and the model's unshown fields (`sourceBreakdown`, `monthlySourceBreakdown`, `scope3GhgProtocolTotalByReportingYear`) are not built (A10).

## Tests

`tests/test_dashboard_api.py` (gates, roles, site access, figures, baseline, window rules), `tests/test_staff_dashboard.py` (the staff landing: grant, counts, the cross-org total, recent lists, login paging and export). The engine itself: `tests/test_totals_engine.py`, `tests/test_totals_window.py`, `tests/test_golden_totals.py` (golden detail, monthly and yearly files; skipped unless `GOLDEN_DIR` is set).
