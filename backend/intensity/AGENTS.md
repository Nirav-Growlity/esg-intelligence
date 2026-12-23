# intensity

Organization and site intensity metrics (`docs/spec/intensity.md`, A3, ADR 0019), the stored denominators they divide by, and the operations for a site's fuel calorific values (stored in `sites`).

## Owns

- `models.py`: `OrgIntensityMetric` (table `intensity_org_metric`, today's `org_intensity_metrics`; one row per org and period start, month 1 or 4, no unique key as today, readers take the newest `updated_at`) and `SiteOperationalMetric` (table `intensity_site_metric`, today's `site_operational_metrics`, only the columns intensity reads plus `verified`, `verified_by`, `verified_at`; soft delete; one live row per site and month). Both tenancy `org`.
- `numerators.py`: `Period` (months, inclusive) and `numerators(org, period, site_id=None)`: S12, Scope 3 DEFRA, Scope 3 GHG Protocol (the lowest-method rule from `ghg.totals.protocol`), water (Q6 emission, E1), energy, waste per method. Every numerator reads `ghg.totals.rows.counted_entries` and splits code families with `DEFRA_CODES` / `PROTOCOL_CODES`.
- `energy.py`: today's `calculateEntriesEnergySync`: Q1, Q2, Q4, Q19 fetched, Q2 dropped, Q5 never read (E2); per-row GJ through `jsnum` (ADR 0016), consumption read with `parseFloat`; the total is a `Decimal` sum, null unless above 0.
- `energy_analytics.py`: `GET /intensity/energy-analytics` (ADR 0036): one site's month in GJ, net and gross, split into fuel combustion (Q1), purchased energy (Q4, Q5), renewable electricity (Q19) and renewable fuels, with each fuel's energy and emission, named in the caller's language; `custom_values` says whether the site has a calorific value of its own. `fuel_categories_2025.json` gives a fuel's category and kind. `energy.fuel_energy` is the one Q1 conversion, for this and for energy intensity.
- `cv_settings.py`: `fuel_cv_settings(site_id)`, today's `getFuelCVSettingsForSite`: the fuels and physical units the site's undeleted Q1 entries use, with the fuel table's values (`ghg/calc/fuel_properties_2025.json`), the fuel name (`fuel_names_2025.json`) and the site's own.
- `calculator.py`: `calculate(org, period, site_id=, waste_methodology=, scope3=)` gives the 26 metrics, the numerators and denominators; `measurement_period`, `is_financial`, `scope3_methodology` (page rules O2).
- `operations.py`: `intensity.create_org_metrics`, `intensity.update_org_metrics` (O3, O4), `intensity.create_site_metrics`, `intensity.update_site_metrics`, `intensity.delete_site_metrics`, `intensity.verify_site_metrics` (org admin only), `intensity.set_fuel_cv_override`, `intensity.clear_fuel_cv_override`, `intensity.save_fuel_cv_settings` (the settings screen's batch: each change commits on its own and nothing is recalculated, as today).
- `api.py`: `GET /intensity/org` (O2), `GET /intensity/calculate` (O1), `GET /intensity/org-metrics` (O5), `GET /intensity/site` (O6: one site's metrics for the FY starting in `year` or the CY; gated like the GHG dashboard, ADR 0019), `GET /intensity/site-metrics`, `GET /intensity/fuel-cv-overrides`, `GET /intensity/fuel-cv-settings`, `GET /intensity/energy-analytics`.
- Migration `0002_row_security`: RLS on both tables and the same-org foreign key `(org_id, site_id)` on `intensity_site_metric`. `0003_site_metric_verified` adds the verify columns.

## Invariants

- Behaviour is today's, quirks included: S12 and DEFRA Scope 3 are null without rows, GHG Protocol Scope 3 is 0 (E4); water is the Q6 emission (E1); a waste sum of 0 is data (spec E5 corrected in `docs/spec/reviews/intensity.md`); an unknown waste method empties the waste metrics; site floor area never has a value (E20); calorific overrides of several sites merge and the last site wins (E3).
- Org denominators: the one row at the period start year and month. Site denominators: the live rows in the period, money and output summed (null unless above 0), employees averaged.
- No rounding anywhere; screens show two decimals.
- Reads `/org` and `/calculate`: feature `ghg.intensity` first ("Feature unavailable"), then org admin only. `/org-metrics`: org admin, owner, manager. `/calculate` always uses GHG Protocol for Scope 3, as today.
- `/energy-analytics`: `ghg` and `dashboards.environment.energy`, a live site of the org, and the caller assigned to it. Amounts go out with three decimals.
- Writes have no role check today (E13, kept): org figures need `ghg.intensity` and the caller's org; site figures need the site (`userHasSiteAccess`); calorific values need `ghg` and `dashboards.environment.energy` and a live site of the org. Staff are refused everywhere.
- Saving calorific values never touches saved entries: a Q1 entry takes the site's value when it is next saved (`ghg.operations._site_cv`); energy intensity reads the values at query time. Clearing a value that isn't there succeeds and writes no audit row.
- Every write audits: module `operational_metrics` (object types `org_intensity_metrics`, `site_operational_metrics`) or `ghg` (`site_fuel_cv_overrides`); verify writes action `verify`.
- The caller of `calculate(..., site_id=)` checks the site belongs to the org and is reachable (E15).

## Tests

`tests/test_intensity_calculator.py`, `tests/test_intensity_api.py`, `tests/test_cv_overrides.py`, `tests/test_energy_analytics.py`, `tests/test_golden_intensity.py` (needs `GOLDEN_DIR`), `tests/test_tenant_isolation.py`.
