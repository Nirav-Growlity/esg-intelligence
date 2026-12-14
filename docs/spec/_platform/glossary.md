# Glossary

Citation prefix: `FORM` = `src/app/(user)/sites/[siteId]/assessment/_form`. All other paths are relative to the product repository root.

## Code vocabularies

Four vocabularies look alike and must not be merged.

|Vocabulary|Examples|Meaning|Evidence|
|---|---|---|---|
|Form question code|Q1 to Q19|One assessment form. Rows go to `entries`. Mixes Scope 1, 2 and 3 sources. Not a GHG Protocol category number.|`src/app/api/assessment/v2/insert/route.ts:223`, `src/app/api/assessment/v2/update/route.ts:69`|
|Protocol category code|C1 to C15|One GHG Protocol Scope 3 category with alternative methods. Rows go to `ghg_protocol_entries`.|`src/utils/ghg-slug-resolver.ts:38`, `src/app/api/assessment/v2/insert/route.ts:223`|
|Form `category` string|"Scope 1", "Category 5" and so on|Label inside each form config. Its numbers follow neither the C series nor the Q number (Q10 is "Category 5", Q13 is "Category 8"). Treat as display data only.|`FORM/config/questions/2026/Q10.json:233`, `FORM/config/questions/2026/Q13.json:288`|
|Route slug|`stationary-combustion`|URL segment under `/ghg-emission/{site token}/{scope slug}/{category slug}`. Maps back to a Q or C code.|`src/utils/ghg-slug-resolver.ts:76`, `src/utils/ghg-slug-resolver.ts:185`|

A matching suffix never implies the same activity: Q8 and C8 are unrelated (`src/utils/ghg-slug-resolver.ts:23`, `src/utils/ghg-slug-resolver.ts:46`).

## Form questions Q1 to Q19

"Form title" is the `title` in the 2026 form config and is what a user fills in. "Route label" is the name the route resolver gives the same code. They disagree for most of Q3 to Q18, so the route label must not be used to describe a form. Scope is the config `scope` unless noted. Persisted scope is the `scope` column of the `questions` table copied onto the row (`src/app/api/assessment/v2/insert/route.ts:209`).

|Code|Scope|Form title|Other names in use|Route label (resolver)|Evidence|
|---|---|---|---|---|---|
|Q1|1|Stationary Combustion|none|Stationary Combustion|`FORM/config/questions/2026/Q1.json:4`, `FORM/config/questions/2026/Q1.json:5`, `src/utils/ghg-slug-resolver.ts:16`|
|Q2|1|Mobile Combustion|none|Mobile Combustion|`FORM/config/questions/2026/Q2.json:5`, `src/utils/ghg-slug-resolver.ts:17`|
|Q3|1|Fugitive Emissions|refrigerants (column header "Type of Refrigerant")|Process & Fugitive Emissions|`FORM/config/questions/2026/Q3.json:5`, `src/config.tsx:61`, `src/utils/ghg-slug-resolver.ts:18`|
|Q4|2|Imported Electricity|"Purchased Electricity" in totals and decarbonisation screens|Purchased Electricity|`FORM/config/questions/2026/Q4.json:5`, `src/models/entries-models/get.ts:225`, `src/utils/ghg-slug-resolver.ts:19`|
|Q5|2|Imported Energy (heat, steam, cooling)|"Purchased Heat and Steam" in totals|Purchased Steam, Heat & Cooling|`FORM/config/questions/2026/Q5.json:5`, `src/models/entries-models/get.ts:226`, `src/utils/ghg-slug-resolver.ts:20`|
|Q6|3 (totals grouping; config has no scope)|none in config|Water Supply|Purchased Goods & Services|`FORM/config/questions/2026/Q6.json:1`, `src/models/entries-models/get.ts:233`, `src/utils/ghg-slug-resolver.ts:21`|
|Q7|3 (totals grouping)|none in config|Water Treatment|Capital Goods|`FORM/config/questions/2026/Q7.json:1`, `src/models/entries-models/get.ts:234`, `src/utils/ghg-slug-resolver.ts:22`|
|Q8|3 (totals grouping)|none in config|Purchased Goods; "Purchase of Goods" in the factor clone dialog|Purchased Goods|`FORM/config/questions/2026/Q8.json:1`, `src/models/entries-models/get.ts:235`, `src/components/admin/CloneEfModal.tsx:24`, `src/utils/ghg-slug-resolver.ts:23`|
|Q9|3|Waste Disposal|none|Upstream Transportation & Distribution|`FORM/config/questions/2026/Q9.json:5`, `src/utils/ghg-slug-resolver.ts:24`|
|Q10|3|Business Travel (Air)|none|Waste Generated in Operations|`FORM/config/questions/2026/Q10.json:5`, `src/utils/ghg-slug-resolver.ts:25`|
|Q11|3|Business Travel (Sea)|the factor clone dialog calls it "Business Travel (Land)"|Business Travel|`FORM/config/questions/2026/Q11.json:5`, `src/components/admin/CloneEfModal.tsx:27`, `src/utils/ghg-slug-resolver.ts:26`|
|Q12|3|Business Travel (Land)|the factor clone dialog calls it "Business Travel (Accommodation)"|Employee Commuting|`FORM/config/questions/2026/Q12.json:5`, `src/components/admin/CloneEfModal.tsx:28`, `src/utils/ghg-slug-resolver.ts:27`|
|Q13|3|Freighting Goods|"Upstream Activities" in totals|Upstream Transportation of Goods|`FORM/config/questions/2026/Q13.json:5`, `src/models/entries-models/get.ts:240`, `src/utils/ghg-slug-resolver.ts:28`|
|Q14|3|Hotel Stay|"Hotel stay" in totals|Downstream Transportation & Distribution|`FORM/config/questions/2026/Q14.json:5`, `src/models/entries-models/get.ts:241`, `src/utils/ghg-slug-resolver.ts:29`|
|Q15|3|Food Consumption|none|Processing of Sold Products|`FORM/config/questions/2026/Q15.json:5`, `src/utils/ghg-slug-resolver.ts:30`|
|Q16|3|Employee Commute|"Employee Commuting" in the factor clone dialog|Use of Sold Products|`FORM/config/questions/2026/Q16.json:5`, `src/components/admin/CloneEfModal.tsx:32`, `src/utils/ghg-slug-resolver.ts:31`|
|Q17|2 in config; listed under Scope 3 (DEFRA) in totals|Transmission & Distribution Loss|created automatically from Q4 (see `calculation.md`)|End-of-Life Treatment of Sold Products|`FORM/config/questions/2026/Q17.json:3`, `FORM/config/questions/2026/Q17.json:5`, `src/models/entries-models/get.ts:244`, `src/utils/ghg-slug-resolver.ts:32`|
|Q18|3|Freighting goods|"Downstream Activities" in totals; "Freighting Goods (WTT)" in the factor clone dialog|Downstream Transportation of Goods|`FORM/config/questions/2026/Q18.json:5`, `src/models/entries-models/get.ts:245`, `src/components/admin/CloneEfModal.tsx:34`, `src/utils/ghg-slug-resolver.ts:33`|
|Q19|2|Renewable Electricity Generation – Avoided Emission|"Renewable - Avoided Emission" in the factor clone dialog|Renewable & Avoided Emissions|`FORM/config/questions/2026/Q19.json:4`, `FORM/config/questions/2026/Q19.json:5`, `src/components/admin/CloneEfModal.tsx:35`, `src/utils/ghg-slug-resolver.ts:34`|

Q6 to Q8 titles and scope come from the `questions` table and the totals grouping, not from the form configs (open question below). Totals grouping puts Q1 to Q3 under Scope 1, Q4, Q5 and Q19 under Scope 2, and Q6 to Q18 (including Q17) under "3 (DEFRA)" (`src/models/entries-models/get.ts:213`, `src/models/entries-models/get.ts:222`, `src/models/entries-models/get.ts:230`).

Entry-grid column sets differ by form. Examples: Q4 adds "Supporting Document"; Q10 and Q11 carry passenger and kilometre columns; Q14 has rooms and nights; Q19's emission column is headed "Avoided Emissions (TCO2Eq)" while every other form uses "GHG Emissions (TCO2Eq)" (`src/config.tsx:69`, `src/config.tsx:137`, `src/config.tsx:191`, `src/config.tsx:254`).

## Protocol categories C1 to C15

Rows are stored with `ques_code` C1 to C15 (a bare number 1 to 15 is also accepted by the calculator). Every category belongs to Scope 3. Names are the resolver names; the totals screens use the shorter wording in the last column.

|Code|Resolver name|Methodology values in form order|Evidence|
|---|---|---|---|
|C1|Category 1: Purchased Goods & Services|average_data_method, spend_based_method, supplier_specific_method, hybrid_method|`src/utils/ghg-slug-resolver.ts:39`, `src/utils/ghg-slug-resolver.ts:58`|
|C2|Category 2: Capital Goods|average_product_based_method, average_spend_based_method, supplier_specific_method, hybrid_method|`src/utils/ghg-slug-resolver.ts:40`, `src/utils/ghg-slug-resolver.ts:59`|
|C3|Category 3: Fuel & Energy Activities|average_data_method, supplier_specific_method|`src/utils/ghg-slug-resolver.ts:41`, `src/utils/ghg-slug-resolver.ts:60`|
|C4|Category 4: Upstream Transportation & Distribution|distance_based_method, spend_based_method, fuel_based_method|`src/utils/ghg-slug-resolver.ts:42`, `src/utils/ghg-slug-resolver.ts:61`|
|C5|Category 5: Waste Generated in Operations|waste_type_specific_method, supplier_specific_method, average_data_method|`src/utils/ghg-slug-resolver.ts:43`, `src/utils/ghg-slug-resolver.ts:62`|
|C6|Category 6: Business Travel|distance_based_method, spend_based_method, fuel_based_method|`src/utils/ghg-slug-resolver.ts:44`, `src/utils/ghg-slug-resolver.ts:63`|
|C7|Category 7: Employee Commuting|distance_based_method, spend_based_method, fuel_based_method, average_data_method|`src/utils/ghg-slug-resolver.ts:45`, `src/utils/ghg-slug-resolver.ts:64`|
|C8|Category 8: Upstream Leased Assets|asset_specific_method, lesor_specific_method, average_data_method|`src/utils/ghg-slug-resolver.ts:46`, `src/utils/ghg-slug-resolver.ts:65`|
|C9|Category 9: Downstream Transportation & Distribution|distance_based_method, spend_based_method, fuel_based_method|`src/utils/ghg-slug-resolver.ts:47`, `src/utils/ghg-slug-resolver.ts:66`|
|C10|Category 10: Processing of Sold Products|site_specific_method, average_data_method|`src/utils/ghg-slug-resolver.ts:48`, `src/utils/ghg-slug-resolver.ts:67`|
|C11|Category 11: Use of Sold Products|site_specific_method, average_data_method|`src/utils/ghg-slug-resolver.ts:49`, `src/utils/ghg-slug-resolver.ts:68`|
|C12|Category 12: End-of-Life Treatment of Sold Products|waste_type_specific_method, average_data_method|`src/utils/ghg-slug-resolver.ts:50`, `src/utils/ghg-slug-resolver.ts:69`|
|C13|Category 13: Downstream Leased Assets|asset_specific_method, lesor_specific_method, average_data_method|`src/utils/ghg-slug-resolver.ts:51`, `src/utils/ghg-slug-resolver.ts:70`|
|C14|Category 14: Franchises|franchise_specific_method, average_data_method|`src/utils/ghg-slug-resolver.ts:52`, `src/utils/ghg-slug-resolver.ts:71`|
|C15|Category 15: Investments|investment_specific_method, average_data_method|`src/utils/ghg-slug-resolver.ts:53`, `src/utils/ghg-slug-resolver.ts:72`|

- `lesor_specific_method` is the stored spelling (lessor misspelt). The URL slug converter has no mapping for it, so a `lesor-specific` slug falls through to `lesor_specific` without the `_method` suffix (`src/utils/ghg-slug-resolver.ts:149`, `src/utils/ghg-slug-resolver.ts:171`). The same converter has no entries for franchise, investment or lessor slugs. KEEP the stored value, FIX the slug mapping.
- The totals screens label methods differently from the form values: C11 shows "Direct Use Phase Emissions", "Indirect Use Phase Method" and "Average data method"; C12 shows "Material Composition method", "Waste specific method" and "Average data method" (`src/models/entries-models/get.ts:261`, `src/models/entries-models/get.ts:262`). The form lists for C11 and C12 differ (`src/utils/ghg-slug-resolver.ts:68`, `src/utils/ghg-slug-resolver.ts:69`). DECIDE which set is canonical.

## Route resolution rules

- Question code to route: an unknown code returns `scope-1` and `stationary-combustion`. A C code always returns `scope-3` (`src/utils/ghg-slug-resolver.ts:76`, `src/utils/ghg-slug-resolver.ts:90`).
- Route to question code: three older Scope 3 slugs keep their Q code so old bookmarks open the same form: `fuel-energy-related-activities` gives Q8, `upstream-leased-assets` gives Q13, `downstream-leased-assets` gives Q18 (`src/utils/ghg-slug-resolver.ts:99`, `src/utils/ghg-slug-resolver.ts:101`).
- After the Q-code search, any slug that matches a C category slug returns that C code regardless of scope; unmatched slugs fall back to Q4 (scope-2), Q6 (scope-3) or Q1 (anything else) (`src/utils/ghg-slug-resolver.ts:112`, `src/utils/ghg-slug-resolver.ts:119`).
- The protocol route `/scope-3/{category}/{methodology}` uses a separate lookup that returns C1 when nothing matches, because the generic lookup would return a Q code first (`src/utils/ghg-slug-resolver.ts:127`, `src/utils/ghg-slug-resolver.ts:137`, `src/app/(user)/ghg-emission/[site_token]/scope-3/[category_slug]/[methodology_slug]/page.tsx:46`).
- Scope 3 URLs include the methodology segment only when a methodology is passed and the scope is `scope-3` (`src/utils/ghg-slug-resolver.ts:187`).
- Site token is the encoded site id. The dashboard route uses `allsites` when no site token is given (`src/utils/ghg-slug-resolver.ts:182`, `src/utils/ghg-slug-resolver.ts:204`).

## Financial year and reporting periods

- Financial year (FY) runs April to March. A label such as `FY 2024-25` means April 2024 to March 2025. The first year in the label is the start year (`src/utils/format-year.ts:36`, `src/utils/format-year.ts:83`, `src/utils/questions-response/cea-fy-utils.tsx:5`).
- Calendar year (CY) runs January to December and is labelled `CY 2024` (`src/utils/format-year.ts:41`, `src/utils/format-year.ts:83`).
- Label forms:
  - Display label: `FY {start}-{last two digits of start+1}`, for example `FY 2031-32` (`src/utils/format-year.ts:38`).
  - Plain string: `2031-32` (`src/utils/format-year.ts:48`).
  - Display with en dash: `FY 2031–32`; only the first hyphen is replaced (`src/utils/format-year.ts:50`).
  - CEA period key: `FY2031-32`, no space and no `FY ` prefix (`src/utils/questions-response/cea-fy-utils.tsx:26`, `src/utils/questions-response/cea-fy-utils.tsx:32`).
- Month to financial year: months 1 to 3 belong to the FY that started the previous calendar year; months 4 to 12 belong to the FY starting that year. Example: January 2024 is FY 2023-24, April 2024 is FY 2024-25 (`src/utils/questions-response/cea-fy-utils.tsx:21`, `src/utils/questions-response/cea-fy-utils.tsx:27`).
- Current FY start year: the current year when the month is April or later, otherwise the previous year (`src/utils/format-year.ts:3`, `src/utils/format-year.ts:6`).
- Entry month and year are stored as strings on each row. Filters cast the month to a number (`src/models/entries-models/get.ts:113`).
- Reporting period types used by entry queries and dashboards: `CY`, `FY` and `CUSTOM` (default `CY` when none is given). For `FY` the year parameter is the start year and the window is April of that year to March of the next (`src/models/entries-models/get.ts:597`, `src/models/entries-models/get.ts:606`, `src/models/entries-models/get.ts:112`, `src/models/entries-models/get.ts:117`). For `CUSTOM` the window is from and to month and year (`src/models/entries-models/get.ts:601`).
- The annual breakdown for `FY` builds month buckets for both calendar years of the FY (`src/models/entries-models/get.ts:607`).
- The ESG completeness check maps a month to its calendar year with the same April rule: for FY, month 4 or later uses the start year and months 1 to 3 use the following year (`src/models/ESG_Data_Management-models/geterrormodal.ts:287`).
- Decarbonisation baselines with reporting period `FY` apply the same rule: months before April belong to year+1 (`src/models/decarbonisation-models/action-supplemental-evidence.server.ts:278-279`). Packets explicitly tagged `FY` use the same shift for January to March (`:292-293`)..
- Several stored columns hold a reporting year type string with values `FY` or `CY` (`src/db/db-types.ts:458`, `src/db/db-types.ts:885`, `src/db/db-types.ts:995`, `src/db/db-types.ts:1114`). `kpi_historical_actuals` also had one, defaulting to `FY` (`src/db/db-types.ts:1313`, `migrations/2026_10_30_create_kpi_historical_actuals.sql:11`); main-dev copies its rows into `kpi_custom_values` (`migrations/2026_11_28_kpi_new_tables.sql:5`, `:137-139`), whose column has no default (`:82`), and no application code reads the old table (see [data-model.md](data-model.md)).
- Year pickers: comparison and measurement year lists start at 2015 and end at the current calendar year; materiality FY options start at FY 2020-21 by default and run down from the current FY start (`src/utils/format-year.ts:14`, `src/utils/format-year.ts:65`).
- Measurement type names are the strings "Financial Year" and "Calendar Year"; short labels FY and CY; period text "Apr - Mar" and "Jan - Dec" (`src/utils/format-year.ts:1`, `src/utils/format-year.ts:77`, `src/utils/format-year.ts:83`).

## Measurement language

- Emission = consumption × factor ÷ 1000, giving tCO2e. Factors are kg CO2e per unit. The grid header is "GHG Emissions (TCO2Eq)" (`src/config.tsx:44`, [calculation.md](../calculation.md) line 39).
- Emission factor: numeric value for one unit under one context key and year, with a named source. Source keys seen in samples are `defra` and `cea` (`src/utils/questions-response/emission-factor-utils.tsx:37`, `docs/spec/catalog/Q13-2015.md:69`).
- Context key: identifies a selection combination such as `gaseous_fuels_butane`, built from the fields a form's `dependsOn` lists. A factor record carries a question code, a year and a map of units; each unit has a label and named sources with numeric factors. The schema comment says dot-joined but its example uses underscores; calculation docs write keys such as `type.loop` (`src/db/db-types.ts:1130`, `src/db/db-types.ts:1137`, [calculation.md](../calculation.md) line 147). DECIDE which historical encodings stay valid.
- DEFRA: the published emission-factor set the standard forms use, named with versions such as "Defra v 1.1". "Scope 3 (DEFRA)" in totals means Q6 to Q18 rows (`docs/spec/catalog/Q13-2015.md:69`, `src/models/entries-models/get.ts:230`).
- Scope 3 (GHG Protocol): the C1 to C15 rows, shown as a separate group in totals (`src/models/entries-models/get.ts:248`).
- CEA: the India electricity grid factor source, handled specially for `country_india`. The source files read here do not spell the acronym out. Two stores exist:
  - Entry path: a JSON table of FY factors keyed by period key like `FY2023-24`. When no factor exists for the entry's FY the source is dropped and the factor is 0 (`src/utils/questions-response/cea-fy-utils.tsx:43`, `src/utils/questions-response/emission-factor-utils.tsx:37`, `src/utils/questions-response/emission-factor-utils.tsx:50`).
  - `exceptional_emission_factors` rows: valid-from month and year are required, valid-to month and year are optional (null means open-ended) (`src/models/exceptional-emission-factors/create.ts:70`, `src/models/exceptional-emission-factors/create.ts:72`). Compare D10 in [calculation.md](../calculation.md).
- Calorific value (CV), net and gross: used to turn physical fuel quantities into energy in GJ; sites may override CV per fuel and unit (`site_fuel_cv_overrides`). Electricity kWh converts at 0.0036 GJ per kWh ([calculation.md](../calculation.md) lines 35, 94, 116).
- Avoided emissions: Q19. It sits in Scope 2 navigation and config, is plotted beside Q4 and Q5 in the annual breakdown, and is excluded from GHG totals (`src/utils/ghg-slug-resolver.ts:34`, `src/models/entries-models/get.ts:310`, `src/models/entries-models/get.ts:322`, `src/models/entries-models/get.ts:614`). Do not subtract it from Scope 2.
- Approval status on a row: `approved`, `rejected` or `review`. Maker-checker is the organisation setting that makes non-admin entries start as `review`; readers that need approved data filter on `approved` (`src/db/db-types.ts:843`, `src/db/db-types.ts:953`, `src/db/db-types.ts:1245`, [calculation.md](../calculation.md) line 26, `src/lib/maker-checker/predicate.ts:12`).

## Platform vocabulary

- Roles: `org_admin` (Org Admin), `owner`, `manager` (`src/config.tsx:13`). Role abbreviations used in specs are listed in [auth-and-permissions.md](auth-and-permissions.md) line 92.
- Site types: head_quarter, factory, warehouse, corporate_office, sales_office, rd_lab, branch_office (`src/config.tsx:4`).
- Subscription tiers: basic, pro, premium, enterprise, custom (`src/config.tsx:18`).
- Export types on reports: PDF and Excel; dashboard export is Excel only (`src/config.tsx:29`, `src/config.tsx:33`).
- ESG data status: in_progress ("In progress"), in_review ("Review"), ready_for_publish ("Ready To Publish"), published ("Published"). A fifth state, ready_for_review, is commented out (`src/config.tsx:266`). ESG report status: preview and published (`src/config.tsx:277`).
- ESG maturity labels, lowest to highest: Beginner, Struggler, Intermediate, Organized, Achiever, World Class (`src/config.tsx:281`). The scoring rule behind them is in the score spec.

## BRSR principles

* PRINCIPLE 1: ETHICS, TRANSPARENCY & ACCOUNTABILITY (`src/data/brsr-metrics.ts:945`)
* PRINCIPLE 2: PRODUCT LIFE CYCLE SUSTAINABILITY (`src/data/brsr-metrics.ts:946`)
* PRINCIPLE 3: EMPLOYEE WELL-BEING (`src/data/brsr-metrics.ts:947`)
* PRINCIPLE 4: STAKEHOLDER ENGAGEMENT (`src/data/brsr-metrics.ts:948`)
* PRINCIPLE 5: HUMAN RIGHTS (`src/data/brsr-metrics.ts:949`)
* PRINCIPLE 6: ENVIRONMENT (`src/data/brsr-metrics.ts:950`)
* PRINCIPLE 7: PUBLIC POLICY & ADVOCACY (`src/data/brsr-metrics.ts:951`)
* PRINCIPLE 8: INCLUSIVE GROWTH (`src/data/brsr-metrics.ts:952`)
* PRINCIPLE 9: CUSTOMER VALUE (`src/data/brsr-metrics.ts:953`)

Short keys P1 to P9 map to these labels (`src/data/brsr-metrics.ts:945`). BRSR is the Indian business responsibility and sustainability report; see [brsr.md](../brsr.md).

## Open questions

1. Which historical context key encodings must remain readable (dot-joined, underscore-joined)?
2. The route resolver maps slugs such as `waste-generated-operations` to Q10, whose form is Business Travel (Air), and `business-travel` to Q11, whose form is Business Travel (Sea). The route layout uses this lookup to choose the form (`src/app/(user)/ghg-emission/[site_token]/[scope_slug]/[category_slug]/layout.tsx:28`). Confirm whether navigation ever links Q6 to Q18 through these slugs, or only C1 to C15 and Q1 to Q5 (`src/utils/ghg-slug-resolver.ts:24`, `src/utils/ghg-slug-resolver.ts:25`, `src/utils/ghg-slug-resolver.ts:26`).
3. Titles and scope for Q6, Q7 and Q8 exist only in the `questions` table, not in the form configs. Confirm the stored values.
4. Q17 is Scope 2 in config but grouped under Scope 3 (DEFRA) in totals. Which one do reports use? See D7 in [calculation.md](../calculation.md).
5. The factor clone dialog labels Q11 to Q18 differently from the forms (Land, Accommodation, WTT). Is it a display-only list (`src/components/admin/CloneEfModal.tsx:16`)?
6. Which C11 and C12 methodology set is canonical: the form values or the totals labels?
