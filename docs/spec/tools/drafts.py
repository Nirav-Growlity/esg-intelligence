from pathlib import Path
import re
base=Path(__file__).resolve().parents[1]
def edit(name,fn):
 p=base/name
 s=p.read_text('utf-8-sig')
 p.write_text(fn(s),encoding='utf-8')
edit('calculation.md',lambda s:s.replace('bulk-src/app/api/assessment/v2/insert/','bulk-insert/').replace('Scope 3 by code path','Scope 3 in navigation, src/utils/ghg-slug-resolver.ts:23').replace('key becomes \x60type\x60 only ->','key becomes \x60type\x60 only. If that context lacks the requested unit and year, expect'))
edit('sync.md',lambda s:re.sub(r'^.*\| One-off script \|.*\n','',s,flags=re.M).replace(', \x60scripts/esg-sections/split-climate-targets-section.ts:132-139\x60','').replace('outside the tools and one script','outside the tools'))
edit('_platform/json-shapes.md',lambda s:re.sub(r'^6\. .*literal .*\n','',s,flags=re.M))
edit('entries.md',lambda s:s.replace('### Q13 Freighting Goods and Q18 Freighting goods (shared logic)','### Q13 Freighting goods').replace('Q18 comparison (same activity', '''### Q18 Freighting goods

Scope 3. See [all Q18 options and conditions](question-catalog.md#q18). Choose type, fuel_type for vans, class, and air_type for freight flights. The context joins type.fuel_type.class for vans, type.class.air_type for flights or type.class otherwise. Choose unit, no_of_tonne for tonne-distance, travel, optional remark and supporting_document. Use the requested emissionSource or default source. For tonne_km multiply tonnes by distance, otherwise use distance. Multiply by factor and divide by 1,000. (src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q18.json:1, src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:339, src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:388, src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:824)

1. Rail, 10 tonnes × 50 km × 0.03 / 1,000 = 0.015 tCO2e.
2. A distance-only option, 25 km × 0.4 / 1,000 = 0.01 tCO2e.
3. Edge case at calculation time, 5 tonnes × zero travel × 0.2 / 1,000 = 0 tCO2e.

Q18 comparison (same activity''') if '### Q18 ' not in s else s)

