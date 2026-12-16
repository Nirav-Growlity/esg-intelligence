# dashboard

The GHG dashboard read API (M7, `docs/spec/dashboard.md`). No models and no writes; every figure comes from the totals engine in `ghg/totals/`.

## Owns

- `api.py`, mounted at `/api/v1/dashboard`: `GET /ghg` (`dashboard_ghg`) with `site` (`allsites` or a site id), `fromYear`, `fromMonth`, `toYear`, `toMonth`, `baselineYear`. The window defaults to this calendar year; a start after the end collapses to the end month (O1 rule 8). Years 1900 to 2100 and months 1 to 12, else 422.
- `schemas.py`: `GhgDashboard` with `sites`, `hasAllSitesAccess`, `orgHasSites`, `scope3Selection`, `current` and `baseline` (`DashboardPeriod`: window, `totalDefra`, `totalProtocol`, `scope1`, `scope2`, `scope3Defra`, `scope3Protocol`, `avoided`, `monthly` cells, DEFRA and GHG Protocol categories, and the same per calendar year in `years`).

## Invariants

- Gate: the org has `ghg` and `dashboards.ghg` enabled, else 403 "Feature unavailable"; any client role may look. A site id unknown in the org, or locked, is 404; a site outside the caller's assignment is 403 (`site-token-resolver.ts` messages). All problem+json.
- Figures cover the sites the caller reaches (`sites.access.reachable_sites`); `orgHasSites` counts the whole org's live sites, as today (FIX kept).
- Amounts are decimal strings with every digit (`format(d, "f")`), never rounded; the screen rounds for display (C8). Both Scope 3 methods are always returned; the screen picks by `scope3Selection` (DEFRA headline when `both`, A8).
- The baseline window is April to March when the view is April to March, else the baseline calendar year (C7).
- Today's second implementation `/api/ghg-dashboard` and the model's unshown fields (`sourceBreakdown`, `monthlySourceBreakdown`, `scope3GhgProtocolTotalByReportingYear`) are not built (A10).

## Tests

`tests/test_dashboard_api.py` (gates, roles, site access, figures, baseline, window rules). The engine itself: `tests/test_totals_engine.py`, `tests/test_totals_window.py`, `tests/test_golden_totals.py` (golden detail, monthly and yearly files; skipped unless `GOLDEN_DIR` is set).
