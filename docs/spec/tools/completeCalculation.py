from pathlib import Path
import re
p=Path(__file__).resolve().parents[1]/'calculation.md'
s=p.read_text('utf-8-sig')
form='src/app/(user)/sites/[siteId]/assessment/_form'
s=s.replace('Totals never filter on approval status; see D6.', 'Approval filtering depends on the read path. See D6 and the approval example below (src/db/database.tsx:40, src/lib/maker-checker/predicate.ts:12).')
s=s.replace('No total filters on \x60approval_status\x60: \x60review\x60 and \x60rejected\x60 rows count.','Governed dashboard and report reads apply the organization approval setting. The direct site summary omits that test (src/lib/maker-checker/plugin.ts:39, src/lib/maker-checker/predicate.ts:12).')
s=s.replace('### Roll up totals','''### Bulk import

Read scope from the stored question. Calculate each main row before saving. A main-row calculation error stops the request with “Emission calculation failed” and a row reason. Save factor, source, source label, emissions and unit label. The energy field is conditional on a truthy result. For Q4 with DEFRA Scope 3 enabled, compute linked Q17 from its own form and question, with no file. If that calculation fails, the primary row can still proceed. Insert the processed batch and audit rows together under the import identifier. (src/app/api/assessment/v2/bulk-insert/route.ts:141, src/app/api/assessment/v2/bulk-insert/route.ts:174, src/app/api/assessment/v2/bulk-insert/route.ts:290, src/app/api/assessment/v2/bulk-insert/route.ts:310, src/app/api/assessment/v2/bulk-insert/route.ts:317, src/app/api/assessment/v2/bulk-insert/route.ts:368, src/app/api/assessment/v2/bulk-insert/route.ts:392, src/app/api/assessment/v2/bulk-insert/route.ts:405, src/app/api/assessment/v2/bulk-insert/route.ts:413)

### Approval and rollup example

When maker-checker is enabled, normal reads of entries, protocol entries and ESG question values include approved rows only. Otherwise this constraint passes all statuses. The rule covers base and joined sources. It applies to dashboard and report queries even where no status is written beside the other filters. The direct monthly sum instead checks site, month, year and deletion only. Thus for one period with 3 approved, 2 in review and 1 rejected tCO2e, the governed total is 3 with checking enabled and 6 when off. The direct sum is 6 in either case. (src/db/database.tsx:40, src/lib/maker-checker/registry.ts:6, src/lib/maker-checker/plugin.ts:39, src/lib/maker-checker/plugin.ts:46, src/lib/maker-checker/predicate.ts:12, src/models/summary-models/GetGHGDashboardData.ts:83, src/models/report-models/GetReportSummary.tsx:49, src/models/summary-models/GetSummary.tsx:7)

### Roll up totals''')
s=s[:s.index('#### Q6 ')]+'''#### Q6 Water supply

Scope 3 in navigation. Persisted scope comes from the question record. The fallback form takes cubic_meters_water_supply as type and context, unit cubic_meters and consumption. The named source or first available source supplies a factor in kgCO2e per unit. Divide the product by 1,000. See [all fields](question-catalog.md#q6). (src/utils/ghg-slug-resolver.ts:21, src/app/api/assessment/v2/insert/route.ts:209, FORM/config/questions/2026/Q6.json:2, FORM/server/calculate-emission.ts:810, FORM/server/calculate-emission.ts:313, FORM/server/calculate-emission.ts:693)

* 120 m³ × 0.149 / 1,000 = 0.01788 tCO2e.
* 0.5 m³ × 0.2 / 1,000 = 0.0001 tCO2e.
* Edge case at calculation time after factor selection, an empty string becomes zero, yielding 0 tCO2e. Required-field validation is separate.

#### Q7 Water treatment

Scope 3 in navigation, with stored scope from the question record. Context million_litres_cubic_meters uses the spelling cubic_metres for its unit. Multiply consumption by the selected source factor and divide by 1,000. See [all fields](question-catalog.md#q7). (src/utils/ghg-slug-resolver.ts:22, src/app/api/assessment/v2/insert/route.ts:209, FORM/config/questions/2026/Q7.json:2, FORM/server/calculate-emission.ts:811, FORM/server/calculate-emission.ts:313, FORM/server/calculate-emission.ts:693)

* 80 m³ × 0.272 / 1,000 = 0.02176 tCO2e.
* 5 m³ × 0.4 / 1,000 = 0.002 tCO2e.
* Edge case with a valid factor and −1 m³, calculation rejects negative consumption.

'''+s[s.index('#### Q8 '):]
s=s.replace('#### Q13 and Q18','#### Q13').replace('#### Q19 Renewable','''#### Q18 Freighting goods

Scope 3. The fallback form uses type.fuel_type.class for vans, type.class.air_type for freight flights and type.class otherwise. Select the unit and its source under that key. Tonne-distance units use tonnes times distance. Other units use distance. Apply the factor and divide by 1,000. See [all fields](question-catalog.md#q18). (src/utils/ghg-slug-resolver.ts:33, FORM/config/questions/2026/Q18.json:6, FORM/server/calculate-emission.ts:339, FORM/server/calculate-emission.ts:388, FORM/server/calculate-emission.ts:824)

* 4 tonnes × 50 km × 0.2 / 1,000 = 0.04 tCO2e.
* 2.5 tonnes × 120 km × 0.3 / 1,000 = 0.09 tCO2e.
* Edge case for tonne_km with both weight inputs zero and 30 km at 0.4 yields 0 tCO2e.

#### Q19 Renewable''')
s=s.replace('Excluded from every scope total in dashboard and report','Excluded from the dashboard and report totals identified below').replace('Bulk-insert path (\x60src/app/api/assessment/v2/bulk-insert/route.ts\x60) and ','').replace('Does form validation block NaN, blank and zero consumption before calculation? Validator not traced.','See [form validation](question-catalog.md#how-to-use-this-reference) for the disabled minimum check. Should zero count as reported consumption?')
s=s.replace('FORM/',''+form+'/')
s=re.sub(r'(?<!/)\bQ(\d+)\.json:',form+r'/config/questions/2026/Q\1.json:',s)
s=re.sub(r'(?:\.\.\./)?(?<!/)\b(insert|update|bulk-insert)/route.ts:',r'src/app/api/assessment/v2/\1/route.ts:',s)
p.write_text(s,encoding='utf-8')

