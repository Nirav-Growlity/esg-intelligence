# Decarbonisation

Paths are relative to `D:/esgtech-maindev/` (snapshot of origin/main-dev at `d4a35ffd2`). "Observed" means read from source; nothing here is new design. Examples use made-up numbers.

## Purpose
Lets an organization admin set a reduction Target on its saved GHG inventory (a base period, a target year and a percentage cut per scope group), then plan toward it:
- a month-by-month Pathway of planned against actual emissions;
- an Action plan of AI-generated reduction levers with planning estimates, which the admin can edit, remove or add to with custom levers;
- a Roadmap that groups the selected Actions by timeline;
- an SBTi tracking tab that shows only the admin's own checklist;
- a signed management report exported as PDF, Word or PowerPoint.

The module owns the pages under `src/app/(user)/decarbonisation/` and 15 APIs under `src/app/api/user/decarbonisation/` (the earlier count of 18 is in `inventory.md:317-344`). The action-AI demo page and API, the Action recommendations route, restore, the readiness-summary route and the submission-preparation route no longer exist on main-dev.

## Actors and permissions
Platform rules are in `_platform/auth-and-permissions.md:87,106`. Observed here:
- **Org admin only.** Every Target read or write resolves a context and throws 403 for a non-admin (`src/models/decarbonisation-models/target.service.ts:104-118`, non-admin at `:105`). Report routes re-read the user, session and expiry from the database and apply the same role check (`src/models/decarbonisation-models/management-report.api.ts:25-57`). The tab loader `loadDecarbonisationTab` returns null unless `user.role === "org_admin"`, the tab is valid and the feature `decarbonization.<tab>` is enabled (`src/app/(user)/decarbonisation/targets/actions.ts:11-21`).
- **Feature flag.** Report routes require the organization feature `decarbonization`, else 403 (`management-report.api.ts:25-57`). The action-plan GET and translations routes also return 403 "Actions are unavailable for this organization." unless `decarbonization.actions` or `decarbonization.roadmap` is enabled; POST does not make this check (`src/models/decarbonisation-models/target.api.ts`, `actionPlanUnavailable`). Per-tab keys are in `_platform/auth-and-permissions.md:82,86`.
- **All-sites scope.** Token `allsites` is refused with 403 if the admin has a restricted site list (`target.service.ts:107-110`). A site token goes through `resolveSiteToken`; 403 stays 403, anything else becomes 404 (`:113-116`).
- **Site Targets are read-only.** `SITE_TARGETS_ENABLED = false` (`src/models/decarbonisation-models/site-targets.ts:4`); `targetScopeToken` forces `allsites` (`:6-8`). A Target saved for a single site is locked: it can only be archived; other changes return 422 "Site Targets are read-only. Targets are set for All Sites." (`site-targets.ts:11-15`; `target.service.ts:132-136,1636-1638`). Only the dashboard tab follows the site filter; every other tab uses `allsites` (`tab-routes.ts:31-34`).
- **Impersonation ("login as").** Action work refuses an impersonated session: `mayManageActions(role, impersonated)` (`src/models/decarbonisation-models/selected-actions.ts:10`), 403 "Current Actions authorization is required." (`action-plan-items.service.ts:390-391,407-408,724`). The consent read rejects impersonation with 403 "A current organization account is required." and an inactive user with 403 "Your active organization membership could not be verified." (`src/models/user-models/aiConsent.server.ts:17-26`). Personal checklist GET throws 403 "Personal checklist access is unavailable while impersonating." and PUT throws 403 "Personal checklist changes are unavailable while impersonating." (`.../personal-checklist/route.ts:19,28`). The management summary and its export refuse an impersonated session (`management-report.service.ts:365`). Target create, edit, activate, archive and baseline refresh do not check impersonation (`targets/route.ts:21-31`). Open question 1.
- **Report session errors.** `requireReportSession` returns 401 "Sign in to view this report." with no session and 401 "Session is no longer authorized. Sign in again." for an inactive user or a missing or expired session; 403 for a non-admin and for a missing `decarbonization` feature (`management-report.api.ts:25-57`). Refusals are logged and errors return 503 "Management report could not be prepared. Reload and try again." or 400 "Invalid management report request." (`:58-89`). Responses carry `X-Content-Type-Options: nosniff`.
- **Approvals.** There is no maker-checker or reviewer step. Explicit confirmations only: activating a draft, finalizing or refreshing a baseline, regenerating an Action plan, saving an Action selection. The organization record has a `maker_checker_enabled` column; generation reads it only as part of the source fingerprint, and no Decarbonisation rule branches on it.
- **Multi-tenancy.** Inventory reads filter `entries.org_id`, `sites.org_id` and `is_deleted`; Targets are read and written by `org_id` plus `id` (`target.service.ts:714-806`; `src/models/decarbonisation-models/target.repository.ts`).

| Action | org_admin | other roles | impersonated org_admin |
|---|---|---|---|
| View Targets, Pathway, tracking | yes | no | yes |
| View or export the management report | yes | no | no |
| Create, edit, archive, activate, refresh baseline | yes | no | yes (not blocked) |
| Read Action plan | yes | no | no |
| Generate, edit levers, save or regenerate Actions | yes | no | no |
| Personal checklist read or write | yes | no | no |

## Data
Tables are listed in `_platform/data-model.md:58-69` (`decarbonisation_*`). The core ones:

**`decarbonisation_targets`** (`target.repository.ts:180-196,286-299`; `src/models/decarbonisation-models/types.ts:41-58,180-194`)

| Field | Notes |
|---|---|
| `org_id`, `site_id` | `site_id` null means whole organization. |
| `name` | optional, ≤255 (`target.validation.ts:57`). |
| `base_year`, `target_year` | ints; base ≥ 2015, target ≤ 2050 (`reporting-periods.ts:2-3`). |
| `target_type` | `ABSOLUTE` or `INTENSITY`. |
| `scenario` | `CONSERVATIVE`, `BALANCED`, `AMBITIOUS`, `CUSTOM` or null. |
| `sbti_framework_version` | `CORPORATE_V1_3_1`, `CORPORATE_V2_0` or null. |
| `status` | `DRAFT`, `ACTIVE`, `ARCHIVED`. New targets are `DRAFT`. |
| `version` | int, starts at 1, +1 on each change; used for optimistic locking. |
| `created_by`, `updated_by` | user ids. |
| `scope1_2_reduction_pct`, `scope1_reduction_pct`, `scope2_reduction_pct`, `scope3_reduction_pct` | stored with 3 decimals (`target.repository.ts:246-249`). |
| `baseline_reporting_period` | `CY` or `FY`. |
| `baseline_scope1_emissions`, `baseline_scope2_emissions`, `baseline_scope3_emissions`, `baseline_total_emissions` | 6 decimals, tCO2e, nullable (`target.repository.ts:270-278`). |
| `baseline_source_type` | `defra` or `ghg_protocol`. |
| `baseline_status` | `PROVISIONAL` or `FINALIZED`. |
| `baseline_captured_through_year`, `baseline_captured_through_month` | cut-off of a provisional baseline. |
| `baseline_captured_at` | timestamp. |

**`decarbonisation_revisions`**: one row per change (entity, operation `CREATED|UPDATED|ARCHIVED|RESTORED`, version, changed fields, before and after JSON snapshot, actor id, name and role snapshot, source) (`types.ts`). `RESTORED` is declared but no route writes it (restore was removed). The latest `after_snapshot` also carries data not in the target row: company type, peer sector, targeting approach, Scope 3 pathway, and per group target type, preset (`MINIMUM|RECOMMENDED|CUSTOM`), method version, inputs and physical activity. Each lever change writes a row with `entity_type` ACTION_PLAN.

**Action plan tables**:
- `decarbonisation_action_plan_items` holds one generated Action per row, with reduction tCO2e, selection flag, priority, planned dates and source binding (`src/models/decarbonisation-models/action-plan-items.service.ts`).
- `decarbonisation_action_plan_revisions` has one row per event (`GENERATED`, `CONTINUED`, `SELECTION_SAVED`, …) per generation id, keyed `(org_id, target_id, generation_id, revision)`.
- `decarbonisation_action_item_edits` holds the admin's edits to a generated lever, and `decarbonisation_custom_actions` holds custom levers (`action-plan-items.service.ts:1503-1716`). The action-plan route returns 503 "Lever editing needs the reviewed lever-edit migration applied to the application database." when either table is missing.
- `decarbonisation_readiness_checklists` holds per-user checklist selections (`src/models/decarbonisation-models/readiness-checklist.server.ts`).
- The versioned catalog-selection records and the `roadmap.ts` grouping were removed; `selected-actions.ts` now only holds `resolveActionCatalogReference` (`:3`) and `mayManageActions` (`:10`).

**Allowed values**
- Group types: `SCOPE_1_2`, `SCOPE_1`, `SCOPE_2`, `SCOPE_3`; 1 to 3 groups, no repeats (`target.validation.ts:49,68,81-83`).
- Group target type: `ABSOLUTE` or `PHYSICAL_INTENSITY`.
- Reporting period: `CY` (Jan–Dec) or `FY` (Apr–Mar, labelled by start year, e.g. FY 2024/25) (`reporting-periods.ts:11-18,91-95`).
- Targeting approach: `GROWLITY_DECARBONISATION` (groups 1+2 and 3), `SBTI_V1_3_1` (1+2 and 3), `SBTI_V2_0` (1, 2, 3) (`src/models/decarbonisation-models/targeting-approach.ts:48-69`).
- Company type: `SME` or `CORPORATE` (`target-company-type.ts`).
- Scope 3 method: `defra` or `ghg_protocol`; the org setting may be `both`, in which case the request must pick one (`src/models/decarbonisation-models/target-baseline.ts:33-40`).
- Action plan lever fields (`.../targets/[id]/action-plan/route.ts`): title 1–100; difficulty `LOW|MEDIUM|HIGH`; timeline `YEARS_0_2|YEARS_3_5|YEARS_6_10`; planned start and end ISO dates, both or neither; custom description ≤1000; scope `SCOPE_1|SCOPE_2|SCOPE_3`; `annualReductionTco2e` matches `^\d{1,24}(\.\d{1,6})?$`; `reductionPercent` matches `^\d{1,3}(\.\d{1,12})?$` or null; version ≥0.

### Action catalog (version `1.2.1`)
Source: `src/models/decarbonisation-models/action-catalog.ts`. Versions: current `1.2.1` (38 families), previous `1.2.0` (the original 32 families, `PREVIOUS_ACTION_CATALOG` excludes the six added ones) and legacy `1.1.0` (8 review-style Actions) (`:4-6`, `ACTION_CATALOG` `:430`). The six families #33–#38 were added to `1.2.1` without a version bump. The old catalog-selection flow that resolved a saved reference by `(code, version)` is gone; the catalog now feeds applicability and generation only. Line numbers in the table notes below are from the earlier checkout and were not all re-read (see review log).

Fields common to every `1.2.1` and `1.2.0` family (`createFamily`, `:322-384`): `id` is the code lower-cased with `_` replaced by `-`; `targetGroup` is `SCOPE_3` for operational scope `SCOPE_3`, otherwise `SCOPE_1_2`; `category` is `ENERGY_EFFICIENCY` for group 1+2, `SUPPLIER_ENGAGEMENT` for a `TRACKED_ONLY` family, else `VALUE_CHAIN`; `sourceType` `GHG_INVENTORY_SOURCE`; `costBand` `UNASSESSED`; `estimateStatus` `UNAVAILABLE` ("Estimate unavailable"); `evidenceQuality` `NOT_ESTABLISHED`; `advisoryStatus` `DRAFT`; **`dependencies` and `mutuallyExclusiveWith` are empty for every family** (`:366-368`), so catalog dependency and exclusion blocking never fires today. Rationale text: "Source mapping uses only the saved Target baseline's recorded GHG source identities." plus "This family is not a counted emissions saving." for `TRACKED_ONLY` and `ENABLER`, else "No action-saving estimate is established."

Requirements are generated from the table:
- A **source requirement** per source code: id `<scope>:<METHOD>:<code>` (for example `1:GROWLITY:Q1`, `3:DEFRA:Q10`, `3:GHG_PROTOCOL:C6`), label "`<source name>` source record", kind `ACTIVITY`, required for applicability.
- A **detail requirement** per "unlock" label: id `DETAIL_<CODE>_<LABEL upper-cased, runs of non-alphanumerics as _>`; kind `ACTIVITY` when the label matches `use|activity|fuel-level|trip|spend|material|fuel data|waste by|commute survey|source data` (case-insensitive), otherwise `OPERATIONAL_DETAIL`; required for applicability unless the label contains "benchmark". The shared label "Reviewed saving benchmark" is shown as `BM` below and is never required.
- `sourceMapping` is `VERIFIED` with `requiredData` = the required detail ids and `anyOfData` = all source requirement ids. `addressableSources` default to the source codes.
- A saving method drives later sizing: `ADDRESSABLE_ONLY`, `TECH_MAX_FUEL_SWITCH`, `TECH_MAX_REFRIGERANT`, `ELECTRIFICATION_NET`, `MARKET_BASED_SIZED`, `NOT_UNDER_LOCATION`, `TRACKED_ONLY`, `ENABLER` (`:22-30`). Overlap group and order (`ov`) tell the gap logic which Actions share a source and in what order they apply (Calculations, "Action reduction gap").

| # | Code | Title | Scope | Source codes | Method | Overlap group/order | Difficulty, horizon | Unlock requirements |
|---|---|---|---|---|---|---|---|---|
| 1 | `DIRECT_FUEL_EFFICIENCY_REVIEW` | Combustion efficiency tuning and maintenance | 1 | Q1 | ADDRESSABLE_ONLY | S1_HEAT/1 | LOW, SHORT | BM; Equipment list |
| 2 | `HEAT_RECOVERY` | Waste-heat recovery | 1 | Q1 | ADDRESSABLE_ONLY | S1_HEAT/1 | MEDIUM, MEDIUM | BM; Process heat survey |
| 3 | `STEAM_SYSTEM_OPTIMISATION` | Steam system optimisation | 1+2 | Q1, Q5 | ADDRESSABLE_ONLY | S1_HEAT/1 | LOW, SHORT | BM; Steam system survey |
| 4 | `FUEL_SWITCH_LOWER_CARBON` | Switch to a lower-carbon fuel | 1 | Q1 | TECH_MAX_FUEL_SWITCH | S1_HEAT/2 | MEDIUM, MEDIUM | Fuel-level energy use; Fuel availability by site; Adoption benchmark |
| 5 | `HEAT_ELECTRIFICATION` | Electrify process or space heat | 1 | Q1 | ELECTRIFICATION_NET | S1_HEAT/2 | HIGH, LONG | Heat demand profile; Heat-pump performance benchmark |
| 6 | `FLEET_ROUTE_DRIVING_EFFICIENCY` | Route and driving efficiency | 1 | Q2 | ADDRESSABLE_ONLY | S1_FLEET/1 | LOW, SHORT | BM; Fleet list |
| 7 | `FLEET_ELECTRIFICATION` | Electrify the fleet | 1 | Q2 | ELECTRIFICATION_NET | S1_FLEET/2 | MEDIUM, MEDIUM | Fleet list and duty cycles; Vehicle efficiency benchmark |
| 8 | `MOBILE_FUEL_TRANSITION_REVIEW` | Lower-carbon fleet fuel | 1 | Q2 | TECH_MAX_FUEL_SWITCH | S1_FLEET/2 | LOW, SHORT | Fuel-level energy use; Vehicle compatibility |
| 9 | `REFRIGERANT_LEAK_MANAGEMENT_REVIEW` | Refrigerant leak detection and repair | 1 | Q3 | ADDRESSABLE_ONLY | S1_REFRIGERANT/1 | LOW, SHORT | BM; Equipment and service records |
| 10 | `LOW_GWP_REFRIGERANT` | Replace with a lower-GWP refrigerant | 1 | Q3 | TECH_MAX_REFRIGERANT | S1_REFRIGERANT/2 | MEDIUM, MEDIUM | Refrigerant type and charge; Equipment compatibility |
| 11 | `ELECTRICITY_MONITORING` | Energy monitoring and sub-metering | 2 | Q4 | ENABLER | S2_ENABLER/0 | LOW, SHORT | Meter coverage by site |
| 12 | `PURCHASED_ENERGY_EFFICIENCY_REVIEW` | Lighting efficiency retrofit | 2 | Q4 | ADDRESSABLE_ONLY | S2_DEMAND/1 | LOW, SHORT | BM; Lighting audit |
| 13 | `HVAC_BMS_OPTIMISATION` | HVAC and building controls optimisation | 2 | Q4 | ADDRESSABLE_ONLY | S2_DEMAND/1 | MEDIUM, SHORT | BM; Building control data |
| 14 | `MOTORS_COMPRESSED_AIR` | Motors, drives and compressed air | 2 | Q4 | ADDRESSABLE_ONLY | S2_DEMAND/1 | MEDIUM, MEDIUM | BM; Motor and compressor inventory |
| 15 | `ONSITE_SOLAR` | On-site solar generation | 2 | Q4 | ADDRESSABLE_ONLY | S2_ONSITE/2 | MEDIUM, MEDIUM | Roof or land area by site; Site electricity profile; Yield benchmark |
| 16 | `BATTERY_DEMAND_SHIFT` | Battery storage and demand shifting | 2 | Q4 | NOT_UNDER_LOCATION | S2_ONSITE/3 | HIGH, LONG | Time-of-use data; Scope 2 accounting basis |
| 17 | `RENEWABLE_ELECTRICITY_PROCUREMENT_REVIEW` | Renewable electricity procurement | 2 | Q4 | MARKET_BASED_SIZED | S2_PROCURED/4 | LOW, SHORT | Market-based Scope 2 accounting |
| 18 | `OFFSITE_PPA` | Off-site renewable power agreement | 2 | Q4 | MARKET_BASED_SIZED | S2_PROCURED/4 | HIGH, MEDIUM | Market-based Scope 2 accounting; Procurement contract detail |
| 19 | `PURCHASED_HEAT_EFFICIENCY` | Purchased heat and steam efficiency | 2 | Q5 | ADDRESSABLE_ONLY | S2_HEAT/1 | LOW, SHORT | BM |
| 20 | `SUPPLIER_ENGAGEMENT` | Supplier engagement on emissions | 3 | Q8, C1, C2 | TRACKED_ONLY | S3_GOODS/0 | HIGH, MEDIUM | Supplier list by spend; Supplier-specific data |
| 21 | `LOW_CARBON_MATERIALS` | Low-carbon material substitution | 3 | Q8, C1 | ADDRESSABLE_ONLY | S3_GOODS/1 | HIGH, LONG | BM; Bill of materials and material factors |
| 22 | `RECYCLED_CONTENT` | Increase recycled content | 3 | Q8, C1 | ADDRESSABLE_ONLY | S3_GOODS/1 | MEDIUM, MEDIUM | BM; Material mix |
| 23 | `LOW_CARBON_PROCUREMENT_POLICY` | Low-carbon procurement policy | 3 | Q8, C1, C2 | ADDRESSABLE_ONLY | S3_GOODS/1 | LOW, SHORT | BM; Spend by category |
| 24 | `WASTE_PREVENTION_DIVERSION` | Waste prevention and diversion | 3 | Q9, C5 | ADDRESSABLE_ONLY | S3_WASTE/1 | LOW, SHORT | BM; Waste by stream and route |
| 25 | `WATER_USE_REDUCTION` | Water use reduction | 3 | Q6, Q7 | ADDRESSABLE_ONLY | S3_WATER/1 | LOW, SHORT | BM; Water-use activity |
| 26 | `BUSINESS_TRAVEL_DEMAND_REVIEW` | Business travel and accommodation demand | 3 | Q10, Q11, Q12, Q14, C6 | ADDRESSABLE_ONLY | S3_TRAVEL/1 | LOW, SHORT | BM; Trips by mode, distance and hotel nights |
| 27 | `LOGISTICS_OPTIMISATION` | Logistics route and load optimisation | 3 | Q13, Q18, C4, C9 | ADDRESSABLE_ONLY | S3_FREIGHT/1 | LOW, SHORT | BM; Freight data by mode |
| 28 | `FREIGHT_MODE_SHIFT` | Freight modal shift and cleaner fuels | 3 | Q13, Q18, C4, C9 | ADDRESSABLE_ONLY | S3_FREIGHT/2 | MEDIUM, MEDIUM | BM; Freight data by mode |
| 29 | `COMMUTE_PROGRAMME` | Employee commuting programme | 3 | Q16, C7 | ADDRESSABLE_ONLY | S3_COMMUTE/1 | LOW, SHORT | BM; Commute survey |
| 30 | `LOW_CARBON_CATERING` | Low-carbon catering | 3 | Q15 | ADDRESSABLE_ONLY | S3_FOOD/1 | LOW, SHORT | BM; Menu data |
| 31 | `PRODUCT_USE_PHASE` | Product use-phase efficiency | 3 | C11 | ADDRESSABLE_ONLY | S3_DOWNSTREAM/1 | HIGH, LONG | BM; Product energy use data; Confirmed product-use activity |
| 32 | `END_OF_LIFE_TAKE_BACK` | End-of-life take-back and recycling | 3 | C12 | ADDRESSABLE_ONLY | S3_DOWNSTREAM/2 | HIGH, LONG | BM; Product end-of-life routes; Confirmed end-of-life activity |
| 33 | `BOILER_UPGRADE` | High-efficiency boiler replacement | 1 | Q1 | ADDRESSABLE_ONLY | S1_HEAT/1 | MEDIUM, MEDIUM | BM; Equipment list; Boiler efficiency by unit |
| 34 | `FLEET_HYBRID` | Hybrid fleet vehicles | 1 | Q2 | TECH_MAX_FUEL_SWITCH | S1_FLEET/2 | MEDIUM, MEDIUM | Fleet list and renewal dates; Vehicle compatibility |
| 35 | `FLEET_GASEOUS_FUEL` | Gas-fuelled fleet vehicles | 1 | Q2 | TECH_MAX_FUEL_SWITCH | S1_FLEET/2 | MEDIUM, MEDIUM | Fleet list and renewal dates; Refuelling availability by site |
| 36 | `FLEET_RIGHTSIZING` | Fleet right-sizing | 1 | Q2 | ADDRESSABLE_ONLY | S1_FLEET/2 | LOW, SHORT | BM; Fleet list and duty cycles |
| 37 | `CAPITAL_GOODS_LOW_CARBON` | Lower-carbon capital goods | 3 | C2 | ADDRESSABLE_ONLY | S3_GOODS/1 | HIGH, LONG | BM; Capital purchases by type |
| 38 | `LEASED_ASSET_ENERGY_EFFICIENCY` | Leased asset energy efficiency | 3 | C8, C13 | ADDRESSABLE_ONLY | S3_LEASED/1 | MEDIUM, MEDIUM | BM; Asset energy use |

Description and steps per family (`:388-419`):

| # | Description | Steps |
|---|---|---|
| 1 | Tune and maintain boilers, furnaces and burners. | Measure combustion efficiency by unit; Tune and service the units with the largest fuel use; Track fuel use per unit of output |
| 2 | Capture waste heat for pre-heating or space heating. | Survey process heat sources and sinks; Size recovery options; Plan installation around shutdowns |
| 3 | Repair steam traps and leaks, improve insulation and condensate return. | Survey traps and insulation; Repair failed items; Set a recurring survey |
| 4 | Replace higher-factor fuels with lower-factor fuels where equipment allows. | List fuels and energy use by site; Check availability of lower-factor fuels; Check equipment compatibility |
| 5 | Heat pumps or electric heating; the net effect depends on your grid factor. | Calculate the break-even performance for your grid factor; Assess heat demand and temperatures; Plan a pilot where break-even is met |
| 6 | Telematics, route planning and driver training. | Collect trip and fuel data by vehicle; Plan routes and loads; Train drivers and track results |
| 7 | Replace fuel vehicles with electric ones; net effect depends on your grid factor. | Classify vehicles by duty cycle; Calculate break-even for your grid factor; Pilot where it holds |
| 8 | Use lower-factor fuels where vehicles and operations allow. | List fuels by vehicle; Check supplier availability; Trial on a subset |
| 9 | Find and fix leaks and keep service records. | List refrigerant equipment and charges; Schedule leak checks; Repair and record |
| 10 | Change refrigerants or equipment to lower-GWP options. | Identify refrigerants by equipment; Check lower-GWP options; Plan changes with equipment renewal |
| 11 | An enabler that shows where electricity is used. | Map meters and loads; Add sub-metering at the largest loads; Review monthly |
| 12 | LED lighting and controls. | Audit lighting by site; Prioritise by operating hours; Retrofit and verify with meters |
| 13 | Schedules, set-points and controls. | Review schedules and set-points; Tune controls; Verify with meters |
| 14 | Variable-speed drives, leak repair and right-sizing. | Inventory large motors and compressors; Survey air leaks; Retrofit drives where the load varies |
| 15 | Rooftop or ground-mounted solar for own use. | Survey roofs and land; Size by load; Choose ownership or lease |
| 16 | Shifts use in time; applicability depends on the recorded Scope 2 accounting basis. | Confirm accounting basis first |
| 17 | Certificates or green tariffs; valid only for a market-based baseline. | Confirm market-based accounting; Compare supply options; Contract and update the inventory |
| 18 | Long-term power purchase agreement; valid only for a market-based baseline. | Confirm market-based accounting; Assess volume and tenor; Tender |
| 19 | Reduce use of purchased heat, steam or cooling. | Review heat use by process; Reduce losses; Track use |
| 20 | Ask major suppliers for targets and primary data; an engagement action, not a counted saving. | Rank suppliers by emissions; Request data and targets; Track response |
| 21 | Replace high-impact inputs with lower-impact ones. | Identify the top materials by emissions; Screen substitutes; Trial on one line |
| 22 | Higher recycled share in inputs and packaging. | Set recycled-content targets by material; Qualify suppliers; Verify certificates |
| 23 | Add emissions criteria to purchasing decisions. | Add criteria to tenders; Train buyers; Report by category |
| 24 | Reduce waste and divert it from landfill. | Segregate streams; Change disposal routes; Track by stream |
| 25 | Reduce water use and treatment load. | Meter major uses; Fix leaks; Reuse where possible |
| 26 | Reduce avoidable business travel and overnight stays while preserving necessary travel needs. | Set approval rules for air, sea and land travel; Offer rail and virtual options where suitable; Review avoidable overnight stays; Report travel modes and hotel nights separately |
| 27 | Better routes, loads and consolidation. | Map freight flows by direction and mode; Consolidate loads where service requirements allow; Review carrier and route performance |
| 28 | Move freight to lower-impact modes or fuels where routes and service requirements allow. | Identify lanes suitable for rail or sea; Pilot changes with carriers; Review fuel options and report each freight flow separately |
| 29 | EV incentives, shuttles, carpooling, flexible work. | Survey commuting modes; Launch incentives; Report annually |
| 30 | Menu and sourcing changes. | Review menus; Change high-impact items; Track uptake |
| 31 | Design products that use less energy in use. | Quantify use-phase energy by product; Set design targets; Redesign priority lines |
| 32 | Reverse logistics and recycling for sold products. | Map end-of-life routes; Set up collection; Report volumes |
| 33 | Replace older boilers and burners with high-efficiency units. | List boilers by age and efficiency; Size replacements to current heat demand; Replace at end of life |
| 34 | Replace fuel-only vehicles with hybrid or plug-in hybrid models at renewal. | Not re-read |
| 35 | Use CNG or LPG vehicles where refuelling is available. | Not re-read |
| 36 | Use smaller vehicles where the duty allows. | Not re-read |
| 37 | Choose lower-emission equipment, buildings and vehicles when buying capital goods. | Not re-read |
| 38 | Reduce fuel and electricity use in leased buildings and equipment. | Not re-read |

Source codes used by the catalog (scope, method, name): Q1 1 Growlity Stationary combustion; Q2 1 Growlity Mobile combustion; Q3 1 Growlity Fugitive emissions; Q4 2 Growlity Purchased electricity; Q5 2 Growlity Purchased heat and steam; Q6 3 DEFRA Water supply; Q7 3 DEFRA Water treatment; Q8 3 DEFRA Purchased goods; Q9 3 DEFRA Waste disposal; Q10 3 DEFRA Business travel (air); Q11 Business travel (sea); Q12 Business travel (land); Q13 Freight transport (Q13); Q14 Hotel accommodation; Q15 Food consumption; Q16 Employee commute; Q17 Transmission and distribution losses; Q18 Freight transport (Q18); and GHG Protocol categories C1 Purchased goods and services; C2 Capital goods; C4 Upstream transportation and distribution; C5 Waste generated in operations; C6 Business travel; C7 Employee commuting; C8 Upstream leased assets; C9 Downstream transportation and distribution; C11 Use of sold products; C12 End-of-life treatment of sold products; C13 Downstream leased assets. `actionSourceReferenceLabel` was removed.

**Version `1.2.0` differences** (`:424-449`): Q18 is named "Downstream activities (broad)"; `WATER_USE_REDUCTION` uses Q7 only; `BUSINESS_TRAVEL_DEMAND_REVIEW` is titled "Business travel policy" ("Rail-first and video-first rules."), sources Q10, Q11, Q12, C6, unlock "Reviewed saving benchmark" and "Trips by mode and distance", steps "Set approval rules for air travel", "Offer rail and virtual options", "Report by mode"; `LOGISTICS_OPTIMISATION` and `FREIGHT_MODE_SHIFT` use Q13, C4, C9; `PRODUCT_USE_PHASE` uses Q18 and C11 and `END_OF_LIFE_TAKE_BACK` uses Q18 and C12, with only C11 and C12 addressable. Q18 is flagged ambiguous for those two ("Q18 records broad downstream activity; confirm product-use [or end-of-life] activity from source detail before assigning this action."), which makes them `NEEDS_DATA` with "Confirm the specific source activity" when Q18 is the matched source.

**Legacy version `1.1.0`** (`:97-265`): eight review-style Actions with no savings, sizing or steps, all `estimateStatus UNAVAILABLE`, delivery fields `UNASSESSED`, and no dependencies: `DIRECT_FUEL_EFFICIENCY_REVIEW` (scope 1, group 1+2, needs a stationary fuel source entry, an identified asset and operating context), `PURCHASED_ENERGY_EFFICIENCY_REVIEW` (2; purchased-energy source entry, facility context, operating context), `RENEWABLE_ELECTRICITY_PROCUREMENT_REVIEW` (2; electricity source entry, relevant sites and reporting boundary, procurement and accounting-basis detail), `MOBILE_FUEL_TRANSITION_REVIEW` (1; fuel or activity by vehicle, ownership and control, operational requirements and charging), `REFRIGERANT_LEAK_MANAGEMENT_REVIEW` (1; refrigerant type and activity, equipment and service context), `BUSINESS_TRAVEL_DEMAND_REVIEW` (3, group 3; travel category, travel source entry, coverage and exclusions), `SCOPE3_CATEGORY_OPPORTUNITY_REVIEW` (3; applicable categories, source-level boundary, known exclusions) and `SUPPLIER_SPECIFIC_ACTION_CAPABILITY` (3; supplier-specific product footprint, intervention evidence, approved evaluation method). The last one is mapped `PRODUCT_GAP` with the reason "Supplier-specific product data and action evaluation are not supported in this phase." The first six codes are reused by current families with different content.

**Catalog validation** (`validateActionCatalog`, `action-catalog.ts:481`) reports: `DUPLICATE_CODE_VERSION`, `INVALID_TARGET_GROUP` (not `SCOPE_1_2` or `SCOPE_3`), `INVALID_SOURCE_TYPE`, `UNKNOWN_DEPENDENCY`, `SELF_DEPENDENCY`, `DEPENDENCY_CYCLE`, `UNKNOWN_MUTUAL_EXCLUSION`, `SELF_MUTUAL_EXCLUSION`, `UNKNOWN_REQUIRED_DATA`. Only `tests/decarbonisation/actions.test.ts` calls it.

## Operations
All Target routes: 401 `Unauthorized` without a session; `TargetError` returns its own message and status (400/403/404/409/422/503); schema failure returns 400 "Invalid target input" with issues; bad JSON returns 400 "Invalid JSON body"; anything else returns 500 "Target request could not be completed" and is logged (`src/models/decarbonisation-models/target.api.ts:5-20`). Id must match `^[1-9]\d*$` else 400 "Invalid target ID" (`target.api.ts:22-27`). All writes use `expectedVersion`; a mismatch is 409 "Target was updated by another session" (`target.service.ts:47-49`).

### List Targets — GET `/api/user/decarbonisation/targets?siteToken=`
`siteToken` required (400 "siteToken is required"). Resolves context (see permissions) and lists the org or site targets (`src/app/api/user/decarbonisation/targets/route.ts:8-19`, `target.service.ts:810-813`). Message "Targets loaded".

### Create Target — POST `/api/user/decarbonisation/targets`
Body is the target input, plus optional `activate: true` (`target.validation.ts`).
1. Validate the schema. A configured group needs a reduction above 0% ("A configured group needs a reduction above 0%.", `target.validation.ts:51`). Base and target year rules moved to `assertTargetYears`: "Target year must be later than the base year and current year, and no later than 2050" (`target.service.ts:1131-1137`).
2. Peer sector, if given, must be in the SBTi peer dataset, else 422 (`target.service.ts:44-46`).
3. A site-scoped context is a locked site Target and refused (Actors). New targets must use `GROWLITY_DECARBONISATION` with `frameworkId` null, groups 1+2 and/or 3, and no `PHYSICAL_INTENSITY` group (`target.service.ts:1143-1151`).
4. Resolve context, then load the baseline (Calculations). Every group needs a baseline, else 422 with the missing scope's reason.
5. Resolve each group's reduction (preset checks, Calculations). `activate` with a provisional baseline gives 422 "Finalize the completed annual baseline before activating this Target".
6. In one transaction: lock the org row if `activate`; insert the target as `DRAFT` version 1; write group percentages; save the baseline; write a `CREATED` revision; if `activate`, activate the draft (`target.service.ts:1157-1158`, `activateDraftInTransaction` `:65-97`).
7. Result: 201 `{target, preview}`; preview is the projection, null if the baseline is provisional. Message "Target created" or "Target created and activated for internal planning".

### Read Target — GET `/targets/[id]`
Authorizes the target against the user's context, then returns details, groups with saved configuration, saved basis, framework context, targeting approach, Scope 3 pathway, company type and peer sector (`target.service.ts:986-1012`). 404 "Target not found".

### Edit Target — PATCH `/targets/[id]`
Body `{expectedVersion, target, activate?}`. `editTarget` is `target.service.ts:1230-1402`.
1. A locked site Target refuses the change (422); the target needs a baseline (422 "Target baseline is missing"); version check (409 "Target was updated by another session", `:49-51`).
2. Baseline is reloaded only if base year, period or Scope 3 source changed; otherwise the saved baseline is reused.
3. A group may become `PHYSICAL_INTENSITY` only if it already was. Archived targets cannot be edited (422). `activate` only works on a `DRAFT`. The targeting approach of a saved target cannot change. Group set must fit the approach; legacy V2 combined 1+2 groups must stay unchanged.
4. An `ACTIVE` target re-runs the activation checks: 422 "Active Target edit is invalid: …".
5. If nothing changed: `{changed:false}`, message "No changes to save"; with `activate` it still activates. A **rename-only** edit does not bump the version and does not reset the Action plan (`:1376-1380,1392,1396`).
6. Any other change updates the row (version +1), replaces groups if changed, saves the baseline if reloaded, writes an `UPDATED` revision, activates if asked, then calls `resetTargetActionPlan` (`:1396-1398`). Before the reset, `keepActionsOnTargetReset` records kept levers (`action-plan-items.service.ts:1145`); the reset soft-deletes every plan item and appends a `SELECTION_SAVED` revision per generation (`target.service.ts:1195-1228`). Messages: "Target saved and activated for internal planning", "Target updated", "No changes to save" (`targets/[id]/route.ts:22-33`).

### Activate — POST `/targets/[id]/activate`
Body `{expectedVersion, confirm:true}` (`target.validation.ts:115-118`). Under an org-row lock:
- baseline must exist (422 "Target baseline is missing");
- status must be `DRAFT` (422 "Only a saved draft can be activated");
- the saved snapshot must exist (422 "Saved Target configuration is unavailable");
- `targetActivationIssue` must be clean (below);
- no other `ACTIVE` target for the same org and site scope, else 409 "Another Target is already active for this organization and site scope. Archive it explicitly before activating this draft." (`target.service.ts:65-97`).
Writes status `ACTIVE`, version +1 and an `UPDATED` revision (`changedFields ["status"]`). Message "Target activated for internal planning". "Active" is internal planning only; it makes no SBTi claim.

### Finalize baseline — POST `/targets/[id]/baseline/finalize`
Body `{expectedVersion, confirm:true}`. Only a `PROVISIONAL` baseline (422 "Only a provisional baseline can be finalized"); reloads the inventory for the saved base period; if the period has not ended, 422 "The reporting period has not ended"; every group must have a baseline; a locked re-check gives 409 "The provisional baseline has already changed" if it moved; an archived Target gives 422 "Archived targets cannot be finalized". Writes the final baseline and a revision with `changedFields ["baseline"]`. Message "Baseline finalized" (`target.service.ts:1414-1483`).

### Baseline change check and refresh — GET/POST `/targets/[id]/baseline`
New on main-dev. GET calls `readTargetBaselineChange`: reloads the base-year emissions and reports whether any scope moved by at least the significance threshold; message "Base-year emissions checked". POST body `{expectedVersion}` calls `refreshTargetBaseline`: 409 "The base-year emissions have not changed significantly" if no scope crossed the threshold; otherwise it saves the new baseline, resets the Action plan and returns "Baseline updated" (`.../targets/[id]/baseline/route.ts:10-31`; `target.service.ts:1500-1634`). 401 without a session.

### Archive — DELETE `/targets/[id]`
Body `{expectedVersion}`. Archive sets `ARCHIVED`; archiving an already archived target is a silent no-op that returns the target. A real change writes a revision. Message "Target archived" (`target.service.ts:1636-1668`, only `archiveTarget` is exported). **Restore no longer exists**: the route and the export are gone, so an archived Target cannot be brought back.

### Revisions — GET `/targets/[id]/revisions?page=`
Page default 1, must be a positive integer (400 "Invalid revision page"); 20 per page (`.../revisions/route.ts`, `target.service.ts:1125-1129`).

### Baseline preview — GET `/targets/baseline`
Query `siteToken`, `baseYear` (int 2015–9999), `reportingPeriod` CY|FY, optional `scope3Method`. Errors 400 "siteToken and a valid baseYear are required", "reportingPeriod must be CY or FY", "scope3Method must be defra or ghg_protocol" (`src/app/api/user/decarbonisation/targets/baseline/route.ts:12-26`). Returns the computed baseline (Calculations).

### Minimum reference — GET `/targets/minimum-reference`
Query `siteToken`, `baseYear`, `targetYear`, `reportingPeriod`, optional `scope3Method`, `companyType` (SME|CORPORATE), `peerSector`, `targetId`. Validation messages: "Select an authorized organization or site.", "Select a CY or FY base year.", "Select a valid base year.", "Select a valid future target year.", "Select a valid Scope 3 source method.", "Select SME or Corporate for the methodology reference.", "Select a valid saved target." (400) (`.../minimum-reference/route.ts:26-33`). Returns SBTi minimum per group (1+2, 3) plus peer-median recommendation (`target.service.ts:445-555`); the V2 approach is unsupported (`:478-481`). With `targetId` the saved period must match the request (422).

### Physical activity — GET `/targets/physical-activity`
Query `siteToken`, `baseYear`, `reportingPeriod`, optional `targetId` (400 "siteToken, valid baseYear, and reportingPeriod are required"). Qualifies production data for intensity targets (Calculations) (`src/app/api/user/decarbonisation/targets/physical-activity/route.ts:18-23`).

### Monthly inventory — GET `/targets/[id]/monthly-inventory?reportingViewMode=`
`reportingViewMode` CY|FY (422 "Reporting view mode must be CY or FY"), default the saved baseline period. Returns monthly source rows from the first inventory year (or base year) to the target-year end, the current reporting position in the organization's timezone, baseline status, captured-through month and Scope 3 method (`.../monthly-inventory/route.ts:13-69`). The earlier 503 "Monthly inventory is unavailable" branch is gone: a failed read goes through the Target error mapping.

### Personal checklist — GET/PUT `/targets/[id]/personal-checklist`
Uses `requireReportSession`, so it needs org_admin, the `decarbonization` feature and a non-impersonated session (`personal-checklist/route.ts:16-19,24-28`). GET returns the user's saved selections for the current target version and site, `revision` 0 and no items when none are saved; message "Saved personal checklist loaded" (`readiness-checklist.server.ts:13-19`). PUT body `{targetVersion, expectedRevision ≥0, selectedItems}`; items unique, ≤10, from the 10 ids in `SBTI_CHECKLIST_ITEMS` (`src/models/decarbonisation-models/readiness-checklist.ts:4-9`, `submission-preparation.ts:12-23`). Bad body or JSON gives 400 "Invalid personal checklist request." (`route.ts:11-15`). Cross-origin writes are refused (403 "Cross-origin checklist writes are not permitted."). Locks the target row; target version or site mismatch gives 409 "Target changed. Reload the saved checklist before editing."; a stored row for another site, or a revision mismatch, gives 409 "Checklist changed in another session. Reload before saving."; success inserts or updates and sets `revision = expectedRevision + 1`; message "Personal checklist saved" (`readiness-checklist.server.ts:21-43`). One row per organization, user, target and target version, so a Target edit (new version) starts a fresh, empty checklist. Checklist items are self-declared ticks, not evidence.

### Submission preparation and SBTi readiness summary
The routes `/targets/[id]/submission-preparation` and `/targets/[id]/sbti-readiness-summary` no longer exist, nor does the unified readiness engine, the Scope 3 evidence model and the company-evidence model. `readSubmissionPreparation` (`submission-preparation.service.ts:138`) is still called, but only by the management report for its SBTi readiness section. The checks are in Calculations, "SBTi readiness checks". The tracking tab shows only the admin's personal checklist (Screens).

### Action plan — GET/POST `/targets/[id]/action-plan`
### Action plan — GET/POST `/targets/[id]/action-plan`
`maxDuration` 800 s. The route needs a session (401), then the service refuses anyone who is not a current, non-impersonated org_admin (403 "Current Actions authorization is required.") and authorizes the Target by org and site.

**GET** `?view=active|display|latest`. Returns `{plan, customPlan, legacyPlans, running, expectedCatalogState?, groups}`; message "Action plan loaded". `running` is true while a background generation holds the target's lock. Locale for generated text comes from the `NEXT_LOCALE` cookie.

**POST** is a discriminated union on `operation`, strict objects:

| Operation | Inputs | Result |
|---|---|---|
| `UPDATE_ITEM`, `RESET_ITEM`, `REMOVE_ITEM` | item id, lever fields, `version` | Edits a generated lever, restores its generated values, or soft-deletes it (a later generation may suggest it again) (`action-plan-items.service.ts:1562,1617,1634`). |
| `ADD_CUSTOM`, `UPDATE_CUSTOM`, `DELETE_CUSTOM` | lever fields | Custom levers (`:1661,1685,1706`). |
| `GENERATE` | `initial?` | Runs AI generation in the background under a per-target lock (`acquireActionGenerationLock`) and returns 202 "Action generation is running" with `{plan:null, groups:[], running:true}`. |
| `CONTINUE` | `generationId`, `expectedRevision` ≥1 | Resumes an unfinished generation. The server chains passes while at least 120 000 ms remain (`minimumChainedPassMs`). |
| `REGENERATE_CATALOG` | `expectedCatalogState` (64 hex) | Replaces a legacy catalog plan. |
| `REGENERATE` | `generationId`, `expectedRevision` ≥1 | Replaces the current generation. |
| `ACTIVATE` | `generationId`, `expectedRevision` | Activates a draft generation. |
| `SAVE_ACTIONS`, `SAVE_SELECTION` | `generationId`, `expectedRevision`, `selectedItemIds`, `plans?`, `customSelectedIds?` | Saves the selection (SAVE_ACTIONS activates first). Message "Action plan saved". |

The old `RESET_*` operations are gone. `selectedItemIds` are positive integers with no repeats, else 422 "Invalid selected Action item set." (`action-plan-items.service.ts:1373,1436`). `GENERATE`, `REGENERATE` and `CONTINUE` are rate limited to 4 per 60 s per org and user, else 429 "Generation was requested too often. Try again shortly." with `Retry-After`.

Rules for levers and dates (`action-plan-items.service.ts`):
- Dates: "New Action plans must start on or after {today}."; "Planned end date must be on or after the start date."; "Planned dates must be within the saved Target's {first} to {last} reporting horizon." (`:138-150`).
- A lever's reduction cannot exceed the base-year emissions of its scope: "Reduction cannot exceed the base year {scope} emissions of X tCO2e." (`:1522-1528`); the percentage must be within the maximum: "Reduction must be between 0 and X%." (`:1562`). A stale version gives 409 "This lever changed. Reload before editing."
- Consent: 403 "Current Actions consent is required." (`:360-361`); archived Target: 422 "Archived targets cannot receive Action plan changes." (`:425`).

Errors: 409 conflict codes `PLAN_INCONSISTENT`, `TARGET_CHANGED`, `SOURCE_CHANGED`, `REVISION_CHANGED`, `PLAN_EXISTS`, `LEVER_CHANGED`; 504 "Action generation exceeded its time limit. Please retry generation."; 422 "Invalid Action plan request."; 503 when a generated value is too long for its column; 503 "Action plan is unavailable. Reload before retrying." for anything else. Responses are `private, no-store`.

### Action recommendations
The route `/targets/[id]/action-recommendations`, its AI refresh flow and its demo no longer exist, and neither do `action-estimation`, `action-predictive-estimates` and `action-scenarios`. Action ideas now come only from the Action plan generation above.

### Action translations — POST `/targets/[id]/action-plan/translations`
Body `{locale, actionIds?, customIds?}`; `locale` is `en` or one of 13 target locales; at most 100 ids, negative ids refer to custom levers, at least one id is required (`.../action-plan/translations/route.ts`; the service is `resolveLocalizedLeverBatch`). Returns titles and descriptions from a cache backed by Google Cloud Translation. `maxDuration` 120 s. 403 "Actions are unavailable for this organization." applies as for GET.

### AI data-sharing consent (applies to Action generation)
Observed behavior: consent is automatic and cannot be changed by a user.
- **Policy.** `AI_CONSENT_POLICY_VERSION` is `2026-10-27-automatic-v1`; there are 7 categories (`GHG_INVENTORY`, `FUEL_ENERGY`, `ACTIVITY_QUANTITIES`, `SOURCE_PROVENANCE`, `STRUCTURED_ESG`, `SITE_EQUIPMENT`, `WORKFORCE_COMMUTING`) and `aiConsentDecision` always returns reason `NONE` (`src/models/user-models/aiConsent.ts`). The block reasons it declares are never returned. `filterActionAiContextByConsent` is removed: there is no per-category filtering of the facts any more.
- **Reading.** `readAiConsentSettings` and `readAiConsentDecisionInTransaction` check only that the user is active in the organization and the session is not impersonated (`aiConsent.server.ts:17-37`; "An organization account is required." when there is none).
- **Where checked.** Generation throws 403 "Current AI data-sharing consent is required." when the decision is not `NONE` (`src/services/decarbonisation/generation-orchestration.server.ts:295-297`); its 403 authorization messages are at `:275,279,291,419`.
- **Provider.** Planning uses `claude-haiku-5-5` (Anthropic, `CLAUDE_API_KEY`) and falls back to `gpt-6-luna` (OpenAI, `OPENAI_API_KEY`) on a provider failure; effort is low for both (`src/services/decarbonisation/action-ai-provider.ts:6-11`). The `ACTION_GENERATION_MODEL` and `OPENAI_MODEL` variables are no longer read. `store: false`; maximum output 12 000 tokens for `decarbonisation_planning_v3` and `decarbonisation_action_level_v1`, otherwise 8000; a refusal gives `PROVIDER_REFUSED` and a token limit `PROVIDER_OUTPUT_LIMIT`. Attempts: 1 normally, 2 for HTTP 5xx, 3 for unavailable or rate-limited; a wait is skipped when `waitMs + 30 000 >= remaining` (`generation-orchestration.server.ts:100-176`). A run times out after 720 000 ms (`generation-orchestration.ts:198`).

### Management summary — GET `/management-summary`
Query `siteToken`, `reportingYear` (2000–2100), `reportingPeriod`, optional `emissionType`, `checklist`; extra keys rejected (`management-report.ts:152-160`). The report always uses the caller's saved personal checklist; a checklist for another Target version gives 409 (`management-report.service.ts:502-503`). The Scope 3 method is forced to the Target's baseline source (`:369-371`). A saved Action generation that does not match the Target revision gives 409 "Saved Action generation does not match this Target revision. Reload and review." (`:505-507`), and a changed baseline is checked at `:508`. Picks the current target (non-archived, `ACTIVE` first, then newest) (`target-selection.ts`). Builds the report and a SHA-256 fingerprint that ignores `generatedAt` (`management-report.service.ts:290,311`). Returns `{report, receipt}`; the receipt is an HMAC-signed token valid 15 minutes bound to user, org, session, query and fingerprint (`management-report-receipt.ts`). With a signing key, GET also stores a 10-minute snapshot keyed by session and fingerprint (`:294-309`; `management-summary/route.ts:26-27`). Without a key the receipt is null and the message is "Summary loaded; secure export signing is unavailable." Optional sections that fail are dropped with a limitation line (`optionalValue`, `:341-357`). The Action plan comes from the dynamic ACTIVE plan; the old selections and scenarios readers are gone. A standing limitation says independent verification is not established (`:421`).

### Management summary export — POST `/management-summary/export`
Body `{format: pdf|docx|pptx, receipt, locale (2–10 chars, default en)}`, strict. `?intent=preview` is allowed for PDF only. `maxDuration` 60 s. Order (`export/route.ts`):
1. Cross-origin refused: 403 "Cross-origin report requests are not permitted." (`assertSameOrigin`, `:76`; passes when no Origin header or `sec-fetch-site` is same-origin).
2. Session, role and feature (`requireReportSession`), then body parse (400 on failure); preview check (`:80-81`).
3. No signing key: 503 "Secure report signing is not configured. Contact your administrator." (`:82-87`).
4. Verify the receipt: 400 invalid, 403 wrong user, org or session, 409 expired (`:88-96`).
5. For `preview`, the cached snapshot is used; otherwise the report is re-read and the fingerprint compared: 409 "Report data changed. Reload the summary and review before exporting." (`:97-111`). The second check after rendering is gone.
6. Non-English locales translate Action titles through `localized-action-plan.service` (`:38-59`); render with the organization logo (`:61-72`); PDF is the Word document converted by `docxToPdf`.
7. Reply with `Content-Disposition` attachment (inline for preview) and `private, no-store`.
File name: `<org-name>-management-target-<id>-v<version>-<yyyy-mm-dd>.<ext>`, built by `managementReportFilename` (`management-report.ts:191-202`; NFKD-normalized, runs outside `A-Z a-z 0-9 _ -` become `-`, trimmed, cut to 60, `organization-<id>` if empty, `none` and `v0` without a Target).

### Dashboard page data (not an API)
`/decarbonisation/targets/[[...slug]]/page.tsx` runs on the server: no session redirects to `/login` (`:27`); more than one slug goes to `allsites` (`:30`); a stale site token (404) goes to `allsites` keeping the query (`:43-49`); a 403 renders a generic translated forbidden card (`:51-61`); otherwise it renders `DecarbonisationTabsClient` with `loadDecarbonisationPageProps`. Switching tabs calls the server action `loadDecarbonisationTab` (Actors). `load-page-props.ts` opens only the data of the loaded tabs: reporting basis from `reporting_year_type` or `yearType`, else the saved Target basis, else the org setting; default year from `defaultReportingYear`; a failing inventory read throws (no empty state); a failing dashboard Target read gives state `UNAVAILABLE`; it also returns the organization `timeZone`. See Screens.

## Calculations
Units: tCO2e unless stated. Floating point except where noted. Today's date for examples is read as 2026.

### Baseline (`loadBaseline`, `target.service.ts:714-806`)
- Base period ≥ 2015 (422 "Base period must start in 2015 or later"); must be a finished period or the current one in the organization's clock (422 "Base year must be a completed historical reporting period").
- Scope 3 source: org setting `defra` or `ghg_protocol` is used as is; `both` needs a requested one; else 422 "Choose DEFRA or GHG Protocol as the Scope 3 baseline source." (`target-baseline.ts:33-40`).
- A current (unfinished) period is `PROVISIONAL` and only counts months up to the current reporting month.
- Rows come from `readInventoryRows` and `summarizeDashboardInventory`; `Q19` is excluded (`:758`).
- Each scope: placeholder rows and `status:"skipped"` rows with null emission are ignored; no remaining rows gives `MISSING`; any null, non-numeric or negative gives `INVALID`; an unreadable aggregate gives `SOURCE_UNAVAILABLE`; otherwise the value is the dashboard aggregate for that scope. Reason codes now come from `because(...)` in `framework-minimum.ts:24`.
- Total is accepted only if all three scopes exist and |sum − dashboard total| ≤ max(1e-6, 1e-8 × total) (`:783-786`).
- Provisional "captured through" is the latest recorded valid month; finalized is the period end (`:789-797`).
- Stored with 6 decimals. Baseline-change threshold: `SIGNIFICANT_BASELINE_CHANGE_PERCENT = 5` (`target-baseline.ts:16`); `baselineThresholdFromPolicy` defaults to 5% and is capped at 5; a company policy is read from the ESG answer `ghg-base-year` when `base_year_recalculation_policy` is "Yes", using `base_year_significance_threshold` (`target.service.ts:1526-1554`). A scope counts as changed when it moves by at least the threshold (`significantBaselineChanges`, `:1500-1523`).

### Reporting periods (`reporting-periods.ts`)
- FY starts in April: month position `((month − 4 + 12) mod 12) + 1`, year is `year − 1` if month < 4. Period range for FY year Y is Apr Y to Mar Y+1.
- **"Now" is the organization's clock**, not Asia/Kolkata: `organizationClock` reads the timezones of the organization's country, uses the most common GMT offset, and falls back to UTC with a logged error (`src/models/decarbonisation-models/organization-clock.ts:14-43`). Functions take a `PlanningClock`: `calendarPositionNow` (`:13`), `getReportingPeriodForDate` (`:73`), `currentReportingPosition(period, clock)` (`:182`).
- Valid target endpoint: `isValidTargetEndpoint(base, target, clock, period)`, target later than both the base year and the current period year, ≤ 2050 (`:153`).
- Period state (`classifyReportingPeriod`, `:339`): `future` after the current period year; current period `partial` if any scope is observed else `unavailable`; finished period `complete` if scopes 1, 2 and 3 are all observed, `partial` if some, `unavailable` if none. The default year is `defaultReportingYear` (`:287`).
- Basis: an organization whose measurement year is "financial year" or "FY" uses `FY`, else `CY`; an explicit request overrides it. Entry months may be numbers 1–12 or month names.

### Target projection (`calculateTarget`, `target-calculations.ts:17-81`)
- Scope 1+2 baseline = S1 + S2 (null if either missing). Total baseline = S1+2 + S3.
- Group baseline: 1+2 → S1+S2; 1 → S1; 2 → S2; 3 → S3.
- Absolute target emission = baseline × (1 − reduction/100).
- Intensity group: baseline intensity = baseline / activity value; target intensity = baseline intensity × (1 − reduction/100); needs a positive activity, unit and production type.
- Absolute reduction = Σ(baseline − target) over groups; total target = total baseline − reduction (null if any intensity group); overall % = (total baseline − total target) / total baseline × 100 when total > 0.
- Projection is complete only if every group has its numbers (`:83-87`).

Example: S1 = 100, S2 = 50, S3 = 850; group 1+2 at 42%, group 3 at 25%. Scope 1+2 baseline 150 → target 150 × 0.58 = 87. Scope 3 target 850 × 0.75 = 637.5. Total baseline 1000; reduction (150 − 87) + (850 − 637.5) = 275.5; total target 724.5; overall 27.55%.

### Reduction percentage rules (`target.validation.ts`, `target-activation.ts`)
Number above 0 and at most 100 for a configured group ("A configured group needs a reduction above 0%.", `target.validation.ts:51`); `target-activation.ts` treats `<= 0` or `> 100` as invalid. At most 3 decimals. Typed input messages in the form: "Enter a reduction from 0% to 100%.", "Enter a valid reduction from 0% to 100%.", "Use at most three decimal places", "Reduction above 100% is not allowed." (not re-read after the rewrite).

### SBTi minimum reference
Rule choice (`framework-minimum.ts:27`, `resolveMinimumRule`): `yearsAhead = targetYear − submissionYear`; `submissionYear` is now required and is the calendar year in the organization's timezone (`sbtiSubmissionYear(clock)`, `reporting-periods.ts:270`), even for FY orgs. Near-term if `targetYear == 2030` or 5 ≤ yearsAhead ≤ 10; long-term if yearsAhead > 10 and targetYear ≤ 2050; anything else unsupported. Reason codes are in `TARGET_REASON_CODES` (`:10-23`).

- **Long term (both routes):** minimum = 90%, target = base × 0.10, annual rate = 90 / (targetYear − baseYear) (`:395-413`).
- **SME near term, Scope 1+2:** minimum = min(100, 4.2 × (targetYear − baseYear)); base 0 gives "not applicable" (maintenance option); Scope 3 is "not applicable" near term (`:100-141`). Example: base 2022, target 2030: 4.2 × 8 = 33.6%.
- **Corporate near term, Scope 1+2 (absolute contraction, "ACA")** (`:275-315,415-457`):
  - Per scope: Scope 1 net-zero share 0.9 by 2050, Scope 2 share 1.0 by 2040, floor 4.2%/yr.
  - Rates: `rate_i = share_i / (netZeroYear_i − MRY)`, where MRY is the most recent inventory year. Initial rate = (S1_MRY × rate1 + S2_MRY × rate2) / (S1_MRY + S2_MRY).
  - Then: initialAmbition = initialRate × (targetYear − MRY); initialTarget = E_MRY × (1 − initialAmbition); converted = (E_base − initialTarget) / E_base; finalRate = max(0.042, converted / (targetYear − baseYear)); reduction = finalRate × (targetYear − baseYear).
  - Guards: target year ≤ 2040 (needs data code `TARGET_AFTER_SCOPE2_NET_ZERO_YEAR`); MRY ≥ submissionYear − 2 (`MOST_RECENT_YEAR_TOO_OLD`); MRY < target year and ≥ base year; MRY total > 0.
  - Example: base 2022 total 100; MRY 2025 with S1 55, S2 35; target 2030; submission 2026. rate1 = 0.9/25 = 0.036; rate2 = 1/15 = 0.066667; initial = (55×0.036 + 35×0.066667)/90 = 0.047926; initialAmbition = 0.23963; initialTarget = 68.43; converted = 0.31567; /8 = 0.03946 < 0.042, so the floor applies: reduction 33.6%, target 66.4.
- **Corporate Scope 3:** pathway `SCOPE3_1_5C` (share 0.9, floor 4.2%) or `SCOPE3_WB2C` (share 0.75, floor 2.5%), net zero 2050; default `SCOPE3_WB2C`; `FLAG` is refused (`framework-minimum.ts:275-279,331-388`, `target-method-registry.ts:24-27`). Same equations as above with that pathway's parameters. Example: base 1000, MRY 2025 = 950, target 2030, WB2C: rate = 0.75/25 = 0.03; initialAmbition 0.15; initialTarget 807.5; converted 0.1925; /8 = 0.02406 < 0.025 so floor: 20%.
- Not supported for `SBTI_V2_0` ("No compatible V2 minimum reference calculator is currently implemented.", `target.service.ts:478-481`) and not defined for Growlity planning.
- Results outside 0–100 become `UNSUPPORTED`. Provisional baseline gives `NEEDS_DATA` `BASELINE_PROVISIONAL`. Company type not chosen gives `NEEDS_DATA` `COMPANY_TYPE_NOT_SELECTED`. `usableTargetMinimum` is at `target.service.ts:277-280`.
- The most recent inventory year must have complete, valid, reconciled annual data for the scope. Scope 3 has a recency guard (`framework-minimum.ts:382`); Scope 1+2 has the 2040 guard (`:439`) and a recency guard (`:440`). The SME minimum is `calculateSmeAbsoluteContractionMinimum` (`:118`, 4.2 × years at `:145`); scope parameters are at `:291-300`; `calculateFrameworkMinimum` is `:333`.
- Comparison: `meetsMinimumReduction` uses a 1e-9 tolerance. `compareUserTargetToMinimum` and its 0.0005 tolerance are removed.

### Peer-median recommendation (`target-peer-median.ts:44-117`)
`peerMedian = annualizedMedian × (targetYear − baseYear)` (must be 0–100); recommendation = max(peerMedian, SBTi minimum if available). Needs an exact sector + company type + group (1+2 or 3), absolute only, a valid baseline. Example: annualized median 3.0%/yr, 6 years → 18%; minimum 16.8% → 18%. Disabled in production unless the environment variable `DECARBONISATION_SBTI_PEER_DATA_COMMERCIAL_APPROVED` is `"true"` (`target.service.ts:421-422`). `target-peer-median.ts` only changed its reason codes.

### Preset checks on save (`resolveGroupConfigurations`, `target.service.ts:557-675`, checks `:623-647`)
- `MINIMUM` preset: only absolute 1+2 or 3; a current minimum must exist; the submitted percent must equal the calculated one rounded **up** to 3 decimals (`ceilReductionPercent`, `target-minimum-comparison.ts`; `matchesPresetReference`, tolerance 1e-9), else 409 "The selected minimum reference changed. Refresh the Target and apply the current value again."
- `RECOMMENDED`: same comparison; 409 "The recommended reduction changed. Refresh the Target and apply the current value again."
- Physical-intensity `MINIMUM` is rejected at schema.

### Physical activity (`physical-intensity.ts:29-82`)
For intensity groups: every site in the context needs a row for each of the 12 months, no duplicates or out-of-period rows; `verified = 1` and data quality `measured` or `third_party`; output ≥ 0 with unit and type present and constant across months; total > 0. Otherwise `UNAVAILABLE` with the matching reason. Value = Σ monthly output.

### Pathway (`pathway.ts`)
- Available only for non-archived, `ABSOLUTE` targets with a finalized baseline, base < target year, baseline year equal to target base year, groups only 1+2 and/or 3 with valid reductions (`buildPathway`, `:261`). `SEPARATE_SCOPE_TARGETS_UNSUPPORTED` is at `:164`.
- Planned annual level (straight line): `planned(year) = baseline − (year − base)/(target − base) × (baseline − targetEmission)`; first point equals baseline, last equals target exactly.
- Viewing in the other period type (CY vs FY) re-aggregates the base year from 12 complete monthly rows; otherwise unavailable `INCOMPLETE_ALTERNATE_PERIOD`. A mismatch message now reads "…does not match the saved base year's CY/FY basis."
- Monthly view (`buildMonthlyPathway`, `:364-419`): `plannedEmission` = annual / 12; `plannedCumulative` = annual × m / 12; `actualCumulative` = the running annualized total entered so far; each point has an `unreadable` flag; a month is `ACTUAL_COMPLETE` when an entered value exists. The earlier `liveGap`, `remainingAnnualAllowance`, `plannedReductionToMonth` and `latestCompletedMonth` fields are gone. `enteredYearTotals` (`:330`) sums whatever months were entered and now reports `unreadable` per month.
- A past year's actual: `addCompletedMonthlyActuals` (`:470-486`) treats an unreadable month as making the past-year actual a lower bound, used only if it exceeds the plan.
- Status: variance = actual − planned; > 0 `ABOVE_PATHWAY`, < 0 `BELOW_PATHWAY`, 0 `ON_PATHWAY`. Actual assessment per group: base year is `BASELINE_ONLY`; different org, site, period or year outside range gives `NOT_COMPARABLE`; `partial` period gives `IN_PROGRESS`; Scope 3 method must equal the baseline's.
- Example: baseline 150, target 87, base 2024, target 2030 (duration 6). 2027: 150 − 0.5 × 63 = 118.5/yr; 9.875/month; planned cumulative through March 29.625.

### Target gap (`target-gap.ts:46-129`)
Comparison year (default the assessed year) must exist on the pathway. States: `COMPARABLE` (gap = actual − planned; `gapPercent` = gap / planned × 100 if planned > 0; `remainingToTarget` = actual − targetEmission; `targetLevelReachedOrExceeded` = remaining ≤ 0), `IN_PROGRESS`, or `NOT_AVAILABLE` with `NO_ACTUAL_DATA`, `ACTUAL_NOT_COMPARABLE`, `INVALID_COMPARISON_YEAR`, `NO_PATHWAY_POINT`. Example: planned 118.5, actual 125 → gap +6.5, `ABOVE_PATHWAY`, 5.49%; remaining to 87 = 38.

### Action portfolio reduction (replaces the earlier action reduction gap)
The lever-level gap, overlap ordering, plan resilience and fuel, refrigerant and electrification helper formulas in `action-reduction.ts` were removed. That file now holds only `calculateAddressableEmissions` (`:29-63`), `scopeTotal`, `procurementApplicability` (`:73-77`) and `maxCoveragePctOfRequired` (`:79-82`). The gap now comes from the saved dynamic Action plan:
- `calculateAnnualPortfolio` (`generationAnnualPlanning.ts:460`) adds up every selected Action's own estimate. `combineOverlaps` defaults to false, so overlapping Actions are not netted. It also returns `targetYearComparableTco2e`. A `reductionScale` applies when the admin edits a percentage.
- `calculateActionPlanReduction` (roadmap screen) computes required reduction, identified reduction and remaining gap from that portfolio. The reduction to the Target year is the AI estimate multiplied by the years between base and target; user-entered amounts count as entered.
- Required reduction = baseline × percent / 100; target = baseline − required.
- Example (group 1+2: baseline 150, target 87, required 63): two selected Actions estimated at 20 and 15 tCO2e a year add to 35; remaining gap 28; coverage 55.6%.

### Planning scenarios (AI-proposed assumptions, exact arithmetic) (`generationScenarioCalculation.ts`)
`calculatePlanningScenario` (`:11`) works in exact rational arithmetic (moved to `generationRational.ts`), 30 decimals for amounts, 12 for percent. Net = baseline × (avoided − replacement − secondary fractions); `counted: false`; a conditional planning scenario, never measured savings. A range check (`generationParameterRanges.ts`) runs on inputs. Results can carry `needs` (what the user must unlock). Methods permitted per Action: `actionPlanningMethods` (`generationScenarioMethods.ts:6`). New mappings: `BOILER_UPGRADE`→`EFFICIENCY_UPGRADE`; `FLEET_HYBRID` and `FLEET_GASEOUS_FUEL`→`VEHICLE_FUEL_SWITCH`; `FLEET_RIGHTSIZING`; `CAPITAL_GOODS_LOW_CARBON`→`MATERIAL_SUBSTITUTION`; `LEASED_ASSET_ENERGY_EFFICIENCY`→`DEMAND_REDUCTION`; `MOBILE_FUEL_TRANSITION_REVIEW` now uses `VEHICLE_FUEL_SWITCH`. `actionAlternatives` limits fleet fuels per Action: hybrid and plug-in hybrid; CNG and LPG; diesel and petrol. Cases:
- Fuel switch (`:80`): avoided = addressedShare; replacement = avoided × (baselineEff / replacementEff) × intensityRatio, the ratio taken from stored alternatives.
- Heat electrification (`:91`): COP from `heatPumpCop`, × grid factor ÷ fuel factor.
- Heat recovery (`:106`): avoided = addressedShare × recoverable × utilization; secondary = addressedShare × auxiliaryFraction.
- Fleet electrification (`:109`): EV kWh/km × grid factor ÷ per-km factor.
- Leak prevention (`:125`) and refrigerant substitution (`:129`); solar self-use (`:133`).
- Renewable procurement (`:137`) and time-shift storage (`:146`): `blockedMethodReasons` (`generationScenarioMethods.ts:34`). Since the rewrite `methodPermittedForSource` (`:162`) permits renewable procurement **only when the source is recorded as market-based** (all `factorScope2Basis` MARKET_BASED, or DISCLOSED_MARKET_BASED with no LOCATION_BASED factor); leased-asset efficiency needs `asset_specific_method`.
- Recycled content (`:158`): mix(share) = 1 − share × (1 − recycledToVirginRatio); replacement = avoided × mix(project) / mix(baseline).
- Vehicle fuel switch and fleet right-sizing (`:165-166`), efficiency upgrade (`:181`), and travel, commute, freight and waste-route changes (`:185`): avoided = addressedShare × improvementFraction.
Rules: baseline must be a valid recorded emission amount, else `NEEDS_DATA` ("missing inputs have not been treated as zero"); evidence refs must include the selected source and pool; net fraction cannot exceed 1; status `ESTIMATED` if net > 0 else `NO_REDUCTION` (status line `:222`). `validAssessmentCheckpoint` is new in the methods file.
Example (fuel switch): baseline 200, addressed 0.5, efficiencies 0.85 → 0.95, intensity ratio 0.6. replacement fraction = 0.5 × (0.85/0.95 × 0.6) = 0.26842; net fraction 0.23158; net 46.316 tCO2e (23.158%).

### Annual planning of an Action (`generationAnnualPlanning.ts`)
- `implementationTiming` (`:106-155`): user dates give timing basis `USER_DATES`; otherwise the recommended horizon (`YEARS_0_2` = 2, `YEARS_3_5` = 5, `YEARS_6_10` = 10 years from the anchor date, month-end clamped), capped at the day before the Target reporting year. Effect starts the day after completion, no ramp-up. `buildAnnualPlanning` is `:156`; `buildCustomAnnualPlanning` handles user-entered levers (pool `edit:<id>`).
- A saved estimate is rejected (`NEEDS_DATA`) when the anchor or Target year is invalid; the basis is not `TARGET_WIDE_V1` (`:250`); the estimate is not scenario version `planning-v3` (`:203,251`); its status is `NEEDS_DATA` or its net is missing; or the component breakdown does not add to the net within 2 exact-decimal units. A `ZERO_DIRECT` estimate with net 0 returns 0.
- Annual basis = the pool's recorded total for the target's base reporting year, summed as entered, never scaled from partial months. Reductions are assumed additional to the saved baseline, with no growth or rebasing modelled (basis text `:101,175-176`).

### Action applicability (`buildActionCandidates`, `src/models/decarbonisation-models/action-applicability.ts:343-462`)
Candidate list state: no Target gives `NO_TARGET` "Configure a target before reviewing target-related opportunities."; a Target that is not `ABSOLUTE` gives `INTENSITY_UNSUPPORTED` "Intensity targets are not supported in Actions Phase 1."; a missing baseline gives `BASELINE_UNAVAILABLE` "Action analysis is unavailable because the saved Target baseline is missing."; otherwise `READY` with one candidate for every catalog family (1.2.1 unless another catalog is passed) (`:353-358,382`). Target context is "known" when every group is 1+2, 1, 2 or 3 and there is at least one group (`:367-373`). Each candidate gets the first matching rule below (`evaluateActionApplicability`, `:103-341`); states are `SUPPORTED`, `NEEDS_DATA`, `NOT_APPLICABLE`, `PRODUCT_GAP`:
1. Target context unknown: `NEEDS_DATA` (`TARGET_CONTEXT_UNKNOWN`, missing "Verified target scope groups").
2. Target compatibility (`action-target-compatibility.ts:12-35`). A Scope 3 Action is `SUPPORTED` when the Target has a Scope 3 group, else `NOT_INCLUDED`. A group 1+2 Action: if the Target uses the separate-scope model (approach `SBTI_V2_0`, framework `CORPORATE_V2_0`, or any Scope 1 or Scope 2 group) it is `PRODUCT_GAP` when the Target has a combined 1+2 group or the relevant separate scope is included (Scope 1 Action needs a Scope 1 group, Scope 2 Action a Scope 2 group, a 1+2 Action either), else `NOT_INCLUDED`; without the separate-scope model it is `SUPPORTED` when the Target has a 1+2 group, else `NOT_INCLUDED`. `PRODUCT_GAP` gives `PRODUCT_GAP` with `UNSUPPORTED_TARGET_GROUP_MODEL` "This action catalog maps to combined Scope 1+2. Growlity cannot yet bind it safely to the separate V2 Scope 1 or Scope 2 target group."; `NOT_INCLUDED` gives `NOT_APPLICABLE`, relevance `OUTSIDE_TARGET`, `TARGET_SCOPE_NOT_COVERED` ("This action has no matching configured target scope." for V2 or separate-scope Targets, else "The saved target does not include Scope 1+2." or "…Scope 3.").
3. Source mapping `PRODUCT_GAP` gives `PRODUCT_GAP` with the catalog reason; mapping `UNKNOWN` gives `NEEDS_DATA` (`SOURCE_UNKNOWN`).
4. The Action has Scope 3 sources, none of them in the saved Scope 3 method, and no Scope 1 or 2 source: `NOT_APPLICABLE` `SOURCE_METHOD_UNMAPPED` "This Action has no DEFRA [GHG Protocol] mapping. Other Scope 3 source methods are not substituted for the saved Target baseline."
5. No source evidence for the mapped source type, or its presence is unknown with no query result and no valid scope: `NEEDS_DATA` `SOURCE_UNKNOWN` "Source presence is unknown; it has not been confirmed as present or absent."; evidence state `ABSENT`: `NOT_APPLICABLE` `SOURCE_ABSENT` "Verified source context confirms the mapped activity is absent."
6. The Action has Scope 3 sources and the Target has no single Scope 3 method: `NEEDS_DATA` "The saved Target does not identify a single Scope 3 source method for this baseline." (missing "Saved Scope 3 source method").
7. None of the Action's active source ids is present in the baseline's recorded sources: `NEEDS_DATA` with `SOURCE_INVALID` ("Matching records for this saved-period source contain invalid emissions; its aggregate is suppressed.") when an id or its scope is invalid, `SOURCE_UNKNOWN` ("A valid recorded aggregate for the mapped scope is unavailable in the saved Target period; source presence cannot be determined.") when the query failed or validity is unresolved, else `REQUIRED_ACTIVITY_MISSING` ("No matching GHG source record exists for the saved Target baseline period. Missing records are not treated as zero.").
8. An ambiguous source (only in 1.2.0) that is present: `NEEDS_DATA` with the family's ambiguity reason and "Confirm the specific source activity".
9. Method `MARKET_BASED_SIZED` by Scope 2 basis: `LOCATION_BASED` gives `NOT_APPLICABLE` `ACCOUNTING_BASIS_NOT_AFFECTED` "Procurement does not change a location-based baseline."; `UNKNOWN` (the default) gives `NEEDS_DATA` `ACCOUNTING_BASIS_UNKNOWN` "Confirm the Scope 2 accounting basis before assessing procurement."; `MARKET_BASED` continues (`action-reduction.ts:94-98`).
10. Method `NOT_UNDER_LOCATION`: `LOCATION_BASED` gives `NOT_APPLICABLE` "Shifting electricity use in time does not change a location-based average-grid baseline."; `UNKNOWN` gives `NEEDS_DATA` "Confirm the Scope 2 accounting basis before assessing whether demand shifting affects this baseline."
11. Catalog requirement ids not defined: `NEEDS_DATA` "The catalog source requirements are not fully defined, so applicability cannot be confirmed." Required details (`requiredData`) not present in the evidence: `NEEDS_DATA` with `OPERATIONAL_DETAIL_MISSING` ("Additional operational detail is required: …"), or `REQUIRED_ACTIVITY_MISSING` ("Additional activity is required: …") only for a family without source references that lacks an ACTIVITY requirement. None missing: `SUPPORTED` `SOURCE_PRESENT` "Verified source evidence satisfies the catalog requirements. This does not provide an emissions-reduction estimate."

Planning block on each candidate (`:394-456`): addressable emissions from the matching source items of the saved baseline (calculation in `calculateAddressableEmissions`, not traced); required reduction for the Action's group or `UNAVAILABLE` "The saved target group's baseline or reduction is unavailable."; `addressableSharePct` = addressable / total of the addressed scopes × 100 when the total is above 0; `maximumCoveragePctOfRequired` = min(max(0, addressable), required) / required × 100 when required > 0 (`action-reduction.ts:100-103`); `countedSaving` is always null; Scope 2 basis defaults to `UNKNOWN`. Evidence requirements list each source (`PRESENT`, `INVALID`, `UNKNOWN`, `MISSING`) and each non-source requirement (`PRESENT` or `NOT_ESTABLISHED`). Group label: "Scope 1 | Scope 2 | Scope 1 / Scope 2 mapping unsupported" for rule 2 gaps, "No compatible V2 target mapping" for a 1+2 Action on a V2 Target, else "Scope 1+2" or "Scope 3".

### SBTi readiness checks (`buildSubmissionPreparation`, `submission-preparation.ts:111`; used only by the management report)
The file grew by about 24 lines, so the line cites inside this section from the earlier checkout are approximate. Ambition rows gained a `NOT_APPLICABLE` result; the SME and long-term minimums are "pathway-free", the Scope 3 pathway must match `target.scope3Pathway ?? DEFAULT_SCOPE3_PATHWAY`, and a row without a minimum reads "(no minimum applies)". The service caches entry reads per context (`entryReads`). Inputs are the saved Target and baseline, the monthly base-year inventory, the authorized GHG records for the base period, the calculated minimum for each group and the Scope 3 data (`submission-preparation.service.ts:138`). Context = org, site, Target id and version, base year, baseline reporting period and Scope 3 method. `requiredMonths` = months of the base period (12). When any scope has rows carrying a synthetic seed, the explanation ends "Source data is synthetic/test-origin; not verified company evidence."
Inputs are the saved Target and baseline, the monthly base-year inventory, the authorized GHG records for the base period, the calculated minimum for each group and the Scope 3 data (`submission-preparation.service.ts:41-146`). Context = org, site, Target id and version, base year, baseline reporting period and Scope 3 method (from the baseline source type). Inventory and minimums count only if their context equals the saved context field for field (`:80-84`). `requiredMonths` = months of the base period (12). Configured scopes: a 1+2 group adds scope 1 and 2, a Scope 3 group adds scope 3. When any scope has rows carrying a synthetic seed, the explanation ends "Source data is synthetic/test-origin; not verified company evidence."

| Check (label) | Status rule |
|---|---|
| `ORGANIZATIONAL_BOUNDARY` Organizational boundary confirmed | Always `NOT_IMPLEMENTED`: "Automatic boundary confirmation not implemented." |
| `BASE_YEAR_INVENTORY` Base-year GHG inventory complete | `COMPLETE` when the inventory is complete for the configured scopes, else `DATA_INCOMPLETE`. Text: "Saved baseline and 12 months reconcile." or "Available: a/12 months; incomplete <scopes>." (or "baseline reconciliation incomplete."). `a` is the smallest month count over the configured scopes. |
| `SCOPE12_COVERAGE` Scope 1 & 2 base-year data coverage | `COMPLETE` when scope 1 and scope 2 each have all 12 months and are complete; text "Scope 1: a/12 months; Scope 2: b/12 months." Evaluated even when no 1+2 group is configured. |
| `SCOPE3_SCREENING` Scope 3 emissions data availability | `NOT_IMPLEMENTED` when the Scope 3 data is unsupported (reason shown) or the saved period or method is missing ("Saved Scope 3 method or reporting period is unavailable."). DEFRA: `COMPLETE` when sites > 0, months > 0 and covered site-months equals required site-months; text "DEFRA · N site(s) · f/12 months across all sites; c/r site-months with Scope 3 data." GHG Protocol: `COMPLETE` when required site-months > 0 and fully covered; text "GHG Protocol · c/r site-months with Scope 3 data · k/15 categories with recorded emissions data." (k = distinct categories C1–C15 seen; informational). Otherwise `DATA_INCOMPLETE`. |
| `SCOPE3_RELEVANCE` Scope 3 relevance threshold assessed | share = Scope 3 / total × 100 when the inventory is complete for all three scopes and total > 0, status `COMPLETE`, text "Scope 3: x.xxxxx%; threshold reached/exceeded." when share ≥ 40, else "below 40% threshold."; otherwise `DATA_INCOMPLETE` "Saved Scope 3 and total baseline emissions are incomplete or zero." |
| `TARGET_CONFIGURATION` Target type and scope selected | `COMPLETE` when type is `ABSOLUTE` or `INTENSITY`, there is at least one group, every group is 1+2 or 3 with no repeats, and every reduction is 0–100; else `DATA_INCOMPLETE` "Saved Target type or scope groups are incomplete." |
| `TARGET_AMBITION` Target ambition passes calculated minimum | Per group (1+2, 3): compare the saved reduction with the calculated minimum. The minimum counts only if it is `SUPPORTED`, same base and target year, and its base emissions equal the saved inventory's group baseline within max(1e-6, 1e-8 × baseline); Scope 3 must be long-term or match the Target's Scope 3 pathway. Otherwise the group is "Matching internal calculated minimum unavailable." Group result: `MEETS_MINIMUM` when `meetsMinimumReduction` (1e-9 tolerance), `BELOW_MINIMUM` when below, `CANNOT_ASSESS` when unavailable, `NOT_APPLICABLE` when no minimum applies. Status: `DATA_INCOMPLETE` if the configuration is incomplete, there are no rows or any row is `CANNOT_ASSESS`; `CHECK_FAILED` if any is below; else `COMPLETE`. Which method versions are accepted was not re-read after the rewrite. |
| `TARGET_WORDING` | Always `NOT_IMPLEMENTED`: "Automatic wording compliance check unavailable." |
| `ACTION_EVIDENCE` | Always `NOT_IMPLEMENTED`: "Action evidence verification unavailable." |
| `SUBMISSION_PACKAGE_CONFIRMATION` | Always `NOT_IMPLEMENTED`: "Management sign-off is not tracked." |

"Inventory complete for scopes" (`preparationInventoryComplete`, `preparationInventoryScopesComplete`, `submission-preparation-sources.ts:31-50`; `submission-preparation.ts:102-110`): baseline status `FINALIZED`, reporting period and Scope 3 method known; for each required scope the saved value and the observed value are non-negative finite and agree within max(1e-6, 1e-8 × saved), source coverage has required site-months > 0 and every site-month covered, and each of the 12 expected months has exactly one monthly row with the right calendar month whose value for that scope is present, valid and non-negative. When scope 3 is required, scope 1, 2, 3, the saved total and the observed total must also be non-negative, and |S1+S2+S3 − total| and |total − observed total| must each be within max(1e-6, 1e-8 × total). Month counts per scope use the smaller of the valid monthly rows and the fully covered months from source evidence (`submission-preparation.ts:86-98`).

Source evidence (`summarizePreparationInventorySources`, `submission-preparation-sources.ts:90-141`): entries of the organization's authorized sites (the target site when site-level) within the base period, excluding `Q19`; scope 1 sources are `Q1`–`Q3`, scope 2 `Q4`–`Q5`, scope 3 DEFRA `Q6`–`Q9` and `Q10`–`Q18`, or GHG Protocol `C1`–`C15`, and only the saved Scope 3 method counts; a record covers a site-month when its source matches the scope and its emission is a non-negative number. Provenance of a scope is `MISSING`, `REPORTED`, `SYNTHETIC` (info has `syntheticSeed`), `UNKNOWN` (no readable info) or `MIXED`. Scope 3 availability (`projectPreparationScope3Availability`, `:52-88`) counts site-months with a valid Scope 3 source record (DEFRA `Q6`–`Q18` with scope "3", GHG Protocol `C1`–`C15`) in the period; fully covered months need every authorized site.

Totals: `completedCount`, `assessableCount` (checks not `NOT_IMPLEMENTED`), `totalCount` 10, `notImplementedCount`, `completionPercentage` = completed / assessable × 100 or null. Four checks are never assessable, so at most 6 of 10 can be `COMPLETE` (`submission-preparation.ts:228-232`). `formatReadinessDetail` turns a check into display text: ambition rows read "Scope 1+2: x.xxx% vs y.yyyyyy% internal calculated minimum", joined with " · ", and `COMPLETE` or `NOT_IMPLEMENTED` checks show no detail, except Scope 3 screening (`:236-273`). The personal checklist uses ten items with the same ids and labels such as "Organisational boundary confirmed (operational control)", "Scope 3 screening complete across 15 categories", "Scope 3 relevance threshold assessed (>40% triggers target)", "Management sign-off on submission package" (`:12-23`).

## Screens
URL pattern `/decarbonisation/{siteToken}[/{segment}]`; tabs `dashboard`, `targets`, `pathway`, `actions`, `roadmap`, `tracking` with segments "", `targets`, `pathway`, `actions`, `roadmap`, `sbti-readiness` (`tab-routes.ts`); `tabsLoadedWith` is `:17-23`. A site token in a Target-tab URL redirects to `allsites` keeping the query (`[siteToken]/[tab]/page.tsx:15-22`).
- **Access and errors:** see Dashboard page data above; tabs load lazily through `loadDecarbonisationTab`.
- **Period and filters:** CY/FY via `reporting_year_type` or `yearType`; else the saved Target basis, then the org's measurement year; the default year comes from `defaultReportingYear`. Scope 3 method via `emissionType`, constrained by the org setting.
- **Dashboard:** inventory for the selected year, year-on-year, existing Target position, actual progress, top emission sources; an unavailable Target read shows state `UNAVAILABLE`.
- **Targets:** create or edit form (`ConfigureTargetForm.tsx`), saved snapshot, revision history drawer, activate, finalize and archive with confirm dialogs; a baseline-change prompt uses the new baseline route. Saving a change to an existing Target opens a confirm dialog before anything is sent: "Reset Generated and Saved Actions?" with buttons "Cancel" and "Proceed & Reset Actions" (text and cites from the earlier checkout, not re-read). The API has no such guard, so the warning is UI only. Site Targets show read-only.
- **Pathway:** annual chart and table, monthly table (Calculations).
- **Actions:** generation panel, selection with priority and planned dates, per-lever edit, reset, remove and custom levers, filters, planning estimate per Action, translations. Generation runs in the background; the screen reads `running` from GET.
- **Roadmap** (`RoadmapView.tsx`): reads the saved Target and the dynamic Action plan. `groupDynamicRoadmapByHorizon` (`:651-656`) keeps selected Actions that do not raise emissions (`raisesEmissions` is a negative net on a source-bound item, `dynamic-action-plan-api.ts:103`) and puts them in three buckets by `item.timeline`: `YEARS_0_2` quick wins, `YEARS_3_5` medium term, `YEARS_6_10` strategic. The seven horizons, the anchor year and the catalog `buildRoadmap` are gone. A "sources changed" warning links to Targets (`:455-458`).
- **Tracking tab** (`SbtiReadinessView.tsx`): shows only the personal checklist from `SBTI_CHECKLIST_ITEMS`. The score is `Math.round(checked.size / checklistItems.length * 100)`, with save, reload and error states. The unified readiness summary and automatic checks are not shown.
- **Report page** `/reports/decarbonisation/[siteToken]`: management summary preview and downloads in PDF, Word and PowerPoint.
- **English copy** (`src/messages/en/decarbonisation.json`): the strings listed in the earlier version of this spec were not re-compared on main-dev (open question 7).

## Reports and exports
One report builds all three formats (`decarbonisation-export-model.ts`, `management-summary/export/route.ts`).
- **Content** (`management-report.ts`): schema version 1; organization and site label; Target block (id, version, name, status, base and target year, period, method, framework, company type, peer sector, whether the Scope 1+2 minimum was applied, and a `groups` array); reporting year and period; sections, limitations, references, visuals, overview, SBTi readiness, action plan. The planning and roadmap sections were removed from the report builder. A report is also produced when no Target exists.
- **Formatting:** numbers use `toLocaleString("en", {maximumFractionDigits: 2})` (`management-report.ts:175`, was `en-IN`); missing or non-finite shows "Unavailable".
- **PDF:** the Word document converted to PDF in headless Chrome.
- **Word and PowerPoint:** `renderDecarbonisationDocx` and `renderDecarbonisationUiPptx`; the Word kit is split into `decarbonisation-report/kit/` (charts, cover, table, logo) with a new `headline.ts`.
- **Language:** non-English locales translate Action titles and descriptions; Word labels use `decarbonisationWordLabels` (`src/server/docx/decarbonisation-report/index.ts:20-28`).
- **Guarantees:** receipt expires in 15 minutes; fingerprint checked before rendering for non-preview exports; private no-store headers.

## Edge cases and quirks
Format: **KEEP** keeps the behavior; **FIX** is a defect or inconsistency to correct; **DECIDE** needs a product decision.

- **KEEP:** optimistic locking with `expectedVersion` everywhere; two simultaneous edits give 409 (`target.service.ts:49-51`).
- **KEEP:** only one `ACTIVE` target per org and site scope; the user must archive explicitly (`target.service.ts:65-97`).
- **KEEP:** editing a target with a non-name change wipes the Action selection; a rename-only edit does not (`target.service.ts:1376-1398`). The warning is UI only.
- **KEEP:** current-year baseline is `PROVISIONAL` and must be finalized after year end before activation or Pathway.
- **KEEP:** a baseline refresh needs a change of at least the (capped 5%) threshold and resets the Action plan (`target.service.ts:1578-1634`).
- **KEEP:** missing months are never treated as zero; an unreadable month makes a past-year actual a lower bound (`pathway.ts:470-486`).
- **KEEP:** renewable procurement counts only when the source is recorded as market-based (`generationScenarioMethods.ts:162`).
- **KEEP:** lever reductions are capped at the base-year emissions of the scope (`action-plan-items.service.ts:1522-1528`). The changelog `DECARBONISATION_CHANGES.md` says there is "no cap"; the code wins.
- **KEEP:** report export refuses to render if the data changed after the summary was loaded.
- **DECIDE:** create refuses SBTi approaches and physical-intensity groups, yet edit, read and readiness still support them for existing targets.
- **FIX:** Pathway and Roadmap do not support intensity or separate Scope 1 and 2 groups, so such targets exist but cannot be planned (`pathway.ts:164`).
- **FIX (new):** an archived Target can no longer be restored: the route and the export were removed (`target.service.ts:1668`). **DECIDE:** whether restore should come back.
- **KEEP (new):** every Target is for All Sites; site Targets are read-only and only archivable (`site-targets.ts:4-15`).
- **DECIDE:** FY always starts in April; no other fiscal start month is possible.
- **DECIDE:** SBTi submission year is the calendar year even for FY organizations (`reporting-periods.ts:270`). The old hard-coded Asia/Kolkata clock is resolved: the organization's timezone is used, with a UTC fallback.
- **FIX:** `aiConsentDecision` always returns `NONE` with every category, so consent is effectively automatic and the block reasons never occur (`aiConsent.ts`). **DECIDE:** whether real consent is wanted before AI sharing.
- **FIX:** no catalog family declares dependencies or exclusions, and `validateActionCatalog` runs only in tests.
- **FIX:** 4 of the 10 readiness checks are always `NOT_IMPLEMENTED`, so the report's readiness cannot reach 100%. The on-screen score now counts only personal ticks, so it can reach 100%.
- **FIX:** `maker_checker_enabled` is read only to build the generation fingerprint.
- **FIX:** the management summary `checklist` query parameter is accepted by the schema but the report uses the saved checklist.
- **FIX:** impersonation handling differs per route: Action plan, generation and the checklist refuse, report and export give 403, Target routes do not block (open question 11).
- **FIX:** the `scenario` field (`CONSERVATIVE`…) is stored and validated, but no calculation reads it in the files traced.
- **FIX:** a 504 from AI generation leaves no partial plan unless the run recorded one. Generation now runs in the background and the 504 maps only to a timeout.
- **DECIDE (new):** selected Actions are summed without netting overlaps (`combineOverlaps` false, `generationAnnualPlanning.ts:460`), so Actions on the same source can add up to more than the source allows.

## Open questions
1. Should Target create, edit, activate, archive and baseline refresh be blocked while impersonating, as the Action and checklist writes are? Source does not block them (`targets/route.ts:21-31`).
2. Does the GHG dashboard reader exclude entries in `review` or `rejected` approval status? The baseline queries do not filter on approval status, so unapproved entries may count in the baseline (not re-read).
3. Closed: the old gap caller question no longer applies; the gap is computed from `calculateAnnualPortfolio`.
4. Where does the `/api/esg-dashboard/environmental/decarbonization` route belong? It is not among this module's 15 APIs; it reads like a decarbonisation dashboard (not re-read).
5. Closed: the catalog is transcribed in Data (38 families in `1.2.1`).
6. Not traced: `explainBaseYearEligibility`, `calculateAddressableEmissions`, `generation-source-projection`, `action-source-evidence.server`, the `dashboard-*` models and `target-method.service`, which also changed on main-dev; the AI planning prompt itself.
7. English copy for Actions, Roadmap, Targets and report strings, Pathway status text, PowerPoint labels and the other 13 locales were not compared on main-dev.
8. Should restore return? Archived Targets are now permanent.
9. Confirm the peer-median data snapshot (`target-peer-median.ts`) is supplied from `target-peer-median-data.ts` and who refreshes it.
10. Which method versions does the readiness ambition row accept after the "pathway-free" change for SME and long-term minimums?
11. Should the management report be refused for impersonated sessions (403 today, `management-report.service.ts:365`) while the Target routes are not?
12. Should user-entered lever amounts be validated beyond the base-year cap, given the changelog says "no cap"?

## Sources
- `src/models/decarbonisation-models/target.service.ts`, `target.repository.ts`, `target.validation.ts`, `target.api.ts`, `target-calculations.ts`, `target-activation.ts`, `target-baseline.ts`, `target-selection.ts`, `site-targets.ts`, `organization-clock.ts`, `targeting-approach.ts`, `target-method-registry.ts`, `framework-minimum.ts`, `target-peer-median.ts`, `target-minimum-comparison.ts`, `physical-intensity.ts`, `reporting-periods.ts`, `pathway.ts`, `target-gap.ts`, `types.ts`, `tab-routes.ts`
- `src/models/decarbonisation-models/action-reduction.ts`, `selected-actions.ts`, `generationScenarioCalculation.ts`, `generationScenarioMethods.ts`, `generationAnnualPlanning.ts`, `action-plan-items.service.ts`, `action-catalog.ts`, `action-applicability.ts`
- `src/models/decarbonisation-models/management-report.ts`, `management-report.service.ts`, `management-report.api.ts`, `management-report-receipt.ts`, `readiness-checklist.ts`, `readiness-checklist.server.ts`, `submission-preparation.ts`, `submission-preparation.service.ts`
- `src/models/user-models/aiConsent.ts`, `aiConsent.server.ts`; `src/services/decarbonisation/generation-orchestration.server.ts`, `action-ai-provider.ts`; `src/server/docx/decarbonisation-report/index.ts`
- `src/app/(user)/decarbonisation/targets/actions.ts`, `targets/[[...slug]]/page.tsx`, `[siteToken]/[tab]/page.tsx`, `load-page-props.ts`, `RoadmapView.tsx`, `SbtiReadinessView.tsx`
- `src/app/api/user/decarbonisation/**/route.ts` (all 15 routes)
- `docs/spec/inventory.md:317-344`, `_platform/auth-and-permissions.md:79-88,106`, `_platform/data-model.md:58-69`
