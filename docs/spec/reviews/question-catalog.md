# Review: question-catalog.md

Reviewer: independent, fresh. Selection method: the five numbered rules of question-catalog.md were split into sub-claims (11 read at source), plus 4 catalog-file claims. Five catalog files sampled with `shuf -n 5 --random-source=<(yes 42)` over the 228 files in catalog/. Sampled: `Q19-2022.md`, `Q10-2018.md`, `Q11-2015.md`, `Q13-2015.md`, `Q10-2026.md`. Source paths are relative to `src/app/(user)/sites/[siteId]/assessment/_form/` unless they start with `src/`. D:/esgtech-main-dev read only. No live requests.

## Claims checked

|#|Claim|Citation|Verdict|
|---|---|---|---|
|1|Q code: stored form with latest start year at or before requested year, then year file, then undated file, else no form|server/get.ts:35-66; src/services/database-form-engine/getFormSchemaForYear.ts:10-24|CONFIRMED|
|2|Short C codes (starts with C, length 3 or less) use a separate path|server/get.ts:27|CONFIRMED|
|3|Stored factor contexts replace same-key file contexts|server/get.ts:80-83|CONFIRMED, shallow by context key (added)|
|4|Missing year inherits nearest earlier numeric year|server/get.ts:86-98|CONFIRMED, only when `USE_DB_EMISSION_FACTORS` is true; shares the object (added)|
|5|Fixed choices take precedence over resolver|lib/form-engine/resolvers.ts:34-40|CONFIRMED|
|6|Unit choices: dependencies in order, empty omitted, dot-joined|lib/form-engine/resolvers.ts:127-137|CONFIRMED|
|7|Exact then case-insensitive context, no choices on miss, label falls back to unit code|resolvers.ts:139-160|CONFIRMED|
|8|Source lookup removes the unit field from the key; multiple sources means more than one source code|resolvers.ts:165-206|CONFIRMED|
|9|Hidden fields and `hideInExcel` fields in bulk mode skip validation|lib/form-engine/validators.ts:22-26|CONFIRMED|
|10|Number message “<label> must be a number”; required message default|validators.ts:35, :52-54|CONFIRMED, but only inside `if (validation)` (added)|
|11|Minimum check commented out; maximum and pattern apply|validators.ts:61-83|CONFIRMED|
|12|Select accepts code or label; empty value and empty list pass|validators.ts:101-117|CONFIRMED, only when resolvers are supplied (added)|
|13|Month alias matches numeric month or short name|validators.ts:118-130|CONFIRMED, limited to id `month`/`_month` or label “month” (added)|
|14|Q17 navigation label is end-of-life treatment, shipped definition is T&D loss|src/utils/ghg-slug-resolver.ts:32; config/questions/2026/Q17.json:5|CONFIRMED, but the mismatch is wider (added)|
|15|228 catalog files = 19 codes x 12 years (2015 to 2026)|catalog/ listing; config/questions/*/Q*.json|CONFIRMED|
|16|Catalog file `Q19-2022.md`: 6 fields, 220 fixed country choices, 275 factor rows, header metadata|config/questions/2022/Q19.json:1-1195|CONFIRMED, 0 mismatches|
|17|Catalog file `Q10-2018.md`: 12 fields, 6 and 2 fixed choices, 2 dependent resolvers (getFlightClasses, getRadiativeForcingOptions), 28 factor rows|config/questions/2018/Q10.json|CONFIRMED, 0 mismatches|
|18|Catalog file `Q11-2015.md`: 6 fields, 3 ferry choices, 3 factors (0.01871, 0.12933, 0.1127), label “passenger.km”|config/questions/2015/Q11.json:11-171|CONFIRMED, 0 mismatches|
|19|Catalog file `Q13-2015.md`: 9 fields, 3 resolvers, 135 factor rows|config/questions/2015/Q13.json|CONFIRMED, 0 mismatches|
|20|Catalog file `Q10-2026.md`: 12 fields, 36 factor rows, field order and types|config/questions/2026/Q10.json|CONFIRMED, 0 mismatches|

Catalog-file method: a script parsed each sampled markdown file and compared, field by field, id, type, label, metadata JSON (validation, visibility, resetOnChange, options other than `static`), source line (the cited line holds the field id), every fixed choice code and label in order, dependent-choice row counts, and every factor row (context, year, unit, unit label, source map, cited line holds the context key) against the source JSON. 0 differences in all five.

## Corrections applied to question-catalog.md

1. Rule 2: inheritance and the shallow merge only run while `USE_DB_EMISSION_FACTORS` is true (`server/get.ts:11`, :72); otherwise only the requested year is kept (`get.ts:100-118`). Inherited value is a shared reference.
2. Rule 4: required, maximum and pattern checks apply only to fields with a `validation` object; default max and pattern messages added.
3. Rule 5: the membership check only exists when resolvers are passed; month alias is limited to fields named month.
4. Open question 2 widened: navigation names differ from shipped titles for most codes (Q3, Q4, Q5, Q6 to Q17), not only Q17. Q6 to Q8 have no title in the file.

## Generator observations (not fixed, by instruction)

- `tools/catalog.py` renders a static option list and drops any other keys of `options` when `static` is present (line 49 and 50 branch). No sampled file or source file had such a case (checked), so no bug in the sample.
- The Coverage heading falls back to the code when a file has no `title` (Q6, Q7, Q8), so the heading reads `Q6 ·`.
- Source column for a field cites the line of the first `"id": "<id>"` match after the previous field, which is right for all sampled files. Fixed choice sections cite the field line, not the options line.

## Residual gaps

- Line numbers in the rules were checked to within a line or two for rules 1, 3 and 5; no further drift found.
- Only 5 of 228 catalog files sampled; the other 223 rely on the generator being uniform.
- Whether production form versions differ from the shipped files needs the database (already an open question).

## main-dev update (d4a35ffd2)

Drift list: 0 of 24 cited files differ. `git diff --stat 344299c81 origin/main-dev -- src/data` shows only `src/data/decarbonisation/action-qualitative-alternatives.ts` (deleted) and `src/data/kpi-master.json` (added); no question config changed, and the `_form/config` directory has no changes. No doc edit was needed. `catalog/` does not need regenerating. Gaps: none.
