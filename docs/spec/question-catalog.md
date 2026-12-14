# GHG question catalog

## How to use this reference

These are the shipped fallback definitions for the 19 Q codes. They establish the choices and numeric reference factors present in the checkout. They cannot establish the effective production catalog. Each linked year lists the complete declared fields in order, condition and reset rules, fixed and dependent choices, then factors by selection combination. The source column cites the start of the corresponding definition. Empty objects and absent properties carry no additional declared constraint.

1. Short C codes follow a separate protocol path. A Q code uses the stored form with the latest start year at or before the requested year. If absent, try that year's file, then the undated file. No readable definition means no form. (src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:27, src/services/database-form-engine/getFormSchemaForYear.ts:10, src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:40, src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:53)
2. Stored factor contexts replace same-key file contexts. A missing year inherits the nearest numeric earlier year within that context, if one exists; the inherited value is the same object, not a copy. The merge is shallow by context key. Inheritance runs only while the hard-coded switch `USE_DB_EMISSION_FACTORS` is true (it is, `src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:11`); when false, only the requested year is kept per context (`get.ts:100-118`). Translation follows the merge. See [factor rules](factors.md) for exceptions. (src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:73, src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:80, src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:87, src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:121)
3. Fixed choices take precedence. For unit choices, evaluate dependencies in order, omit empty values and join with dots. Try exact then case-insensitive context for the requested year. Return no choices on a miss. A missing label falls back to the unit code. Source lookup removes the unit field from the key and uses the unit separately. Multiple sources means more than one source code for that unit. (src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/resolvers.ts:38, src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/resolvers.ts:133, src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/resolvers.ts:145, src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/resolvers.ts:157, src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/resolvers.ts:202, src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/resolvers.ts:224)
4. Hidden fields and fields excluded from spreadsheets in bulk mode skip validation. Visible numbers use “<label> must be a number”. Required fields use their declared message or “<label> is required”. Required, maximum and pattern checks run only for a field that has a `validation` object; a field without one is always optional (validators.ts:49-85). The maximum message defaults to “<label> must be at most <max>”, the pattern message to “<label> format is invalid”. Maximum and text pattern checks apply when configured. The minimum check is commented out in this validator even when the catalog lists a minimum. (src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/validators.ts:22, src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/validators.ts:34, src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/validators.ts:52, src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/validators.ts:61, src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/validators.ts:78)
5. A select value may equal either code or label. Empty input and empty choice lists bypass membership checking. Required checks still apply separately. Month aliases also match the numeric month or short month name. The membership check exists only when the validator is given the resolvers. The month alias branch applies only to a field with id `month` or `_month`, or label “month”. Otherwise the message is “<label> is invalid: "<value>"”. (src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/validators.ts:101, src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/validators.ts:112, src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/validators.ts:116, src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/validators.ts:132)

## Coverage

Each year link opens a complete reference for that question. The embedded identifier can differ from the directory year. Scope and activity names below are those of the file when supplied. Compare [navigation names](_platform/glossary.md) separately.


## Q1

Stationary Combustion · type, unit, consumption, remark, supporting_document (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q1.json:6`)

[2015](catalog/Q1-2015.md) · [2016](catalog/Q1-2016.md) · [2017](catalog/Q1-2017.md) · [2018](catalog/Q1-2018.md) · [2019](catalog/Q1-2019.md) · [2020](catalog/Q1-2020.md) · [2021](catalog/Q1-2021.md) · [2022](catalog/Q1-2022.md) · [2023](catalog/Q1-2023.md) · [2024](catalog/Q1-2024.md) · [2025](catalog/Q1-2025.md) · [2026](catalog/Q1-2026.md)

## Q2

Mobile Combustion · type, unit, consumption, remark, supporting_document (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q2.json:6`)

[2015](catalog/Q2-2015.md) · [2016](catalog/Q2-2016.md) · [2017](catalog/Q2-2017.md) · [2018](catalog/Q2-2018.md) · [2019](catalog/Q2-2019.md) · [2020](catalog/Q2-2020.md) · [2021](catalog/Q2-2021.md) · [2022](catalog/Q2-2022.md) · [2023](catalog/Q2-2023.md) · [2024](catalog/Q2-2024.md) · [2025](catalog/Q2-2025.md) · [2026](catalog/Q2-2026.md)

## Q3

Fugitive Emissions · type, unit, consumption, remark, supporting_document (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q3.json:6`)

[2015](catalog/Q3-2015.md) · [2016](catalog/Q3-2016.md) · [2017](catalog/Q3-2017.md) · [2018](catalog/Q3-2018.md) · [2019](catalog/Q3-2019.md) · [2020](catalog/Q3-2020.md) · [2021](catalog/Q3-2021.md) · [2022](catalog/Q3-2022.md) · [2023](catalog/Q3-2023.md) · [2024](catalog/Q3-2024.md) · [2025](catalog/Q3-2025.md) · [2026](catalog/Q3-2026.md)

## Q4

Imported Electricity · type, unit, source, consumption, remark, supporting_doc (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q4.json:6`)

[2015](catalog/Q4-2015.md) · [2016](catalog/Q4-2016.md) · [2017](catalog/Q4-2017.md) · [2018](catalog/Q4-2018.md) · [2019](catalog/Q4-2019.md) · [2020](catalog/Q4-2020.md) · [2021](catalog/Q4-2021.md) · [2022](catalog/Q4-2022.md) · [2023](catalog/Q4-2023.md) · [2024](catalog/Q4-2024.md) · [2025](catalog/Q4-2025.md) · [2026](catalog/Q4-2026.md)

## Q5

Imported Energy · type, unit, consumption, remark, supporting_doc (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q5.json:6`)

[2015](catalog/Q5-2015.md) · [2016](catalog/Q5-2016.md) · [2017](catalog/Q5-2017.md) · [2018](catalog/Q5-2018.md) · [2019](catalog/Q5-2019.md) · [2020](catalog/Q5-2020.md) · [2021](catalog/Q5-2021.md) · [2022](catalog/Q5-2022.md) · [2023](catalog/Q5-2023.md) · [2024](catalog/Q5-2024.md) · [2025](catalog/Q5-2025.md) · [2026](catalog/Q5-2026.md)

## Q6

Q6 · type, unit, consumption, remark, supporting_document (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q6.json:2`)

[2015](catalog/Q6-2015.md) · [2016](catalog/Q6-2016.md) · [2017](catalog/Q6-2017.md) · [2018](catalog/Q6-2018.md) · [2019](catalog/Q6-2019.md) · [2020](catalog/Q6-2020.md) · [2021](catalog/Q6-2021.md) · [2022](catalog/Q6-2022.md) · [2023](catalog/Q6-2023.md) · [2024](catalog/Q6-2024.md) · [2025](catalog/Q6-2025.md) · [2026](catalog/Q6-2026.md)

## Q7

Q7 · type, unit, consumption, remark, supporting_document (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q7.json:2`)

[2015](catalog/Q7-2015.md) · [2016](catalog/Q7-2016.md) · [2017](catalog/Q7-2017.md) · [2018](catalog/Q7-2018.md) · [2019](catalog/Q7-2019.md) · [2020](catalog/Q7-2020.md) · [2021](catalog/Q7-2021.md) · [2022](catalog/Q7-2022.md) · [2023](catalog/Q7-2023.md) · [2024](catalog/Q7-2024.md) · [2025](catalog/Q7-2025.md) · [2026](catalog/Q7-2026.md)

## Q8

Q8 · type, loop, unit, consumption, remark, supporting_document (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q8.json:2`)

[2015](catalog/Q8-2015.md) · [2016](catalog/Q8-2016.md) · [2017](catalog/Q8-2017.md) · [2018](catalog/Q8-2018.md) · [2019](catalog/Q8-2019.md) · [2020](catalog/Q8-2020.md) · [2021](catalog/Q8-2021.md) · [2022](catalog/Q8-2022.md) · [2023](catalog/Q8-2023.md) · [2024](catalog/Q8-2024.md) · [2025](catalog/Q8-2025.md) · [2026](catalog/Q8-2026.md)

## Q9

Waste Disposal · type, loop, unit, consumption, remark, supporting_document (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q9.json:6`)

[2015](catalog/Q9-2015.md) · [2016](catalog/Q9-2016.md) · [2017](catalog/Q9-2017.md) · [2018](catalog/Q9-2018.md) · [2019](catalog/Q9-2019.md) · [2020](catalog/Q9-2020.md) · [2021](catalog/Q9-2021.md) · [2022](catalog/Q9-2022.md) · [2023](catalog/Q9-2023.md) · [2024](catalog/Q9-2024.md) · [2025](catalog/Q9-2025.md) · [2026](catalog/Q9-2026.md)

## Q10

Business Travel (Air) · type, class, air_type, unit, no_of_passenger, origin_airport, destination_airport, return_flight, travel, remark, airport_selector, supporting_document (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q10.json:6`)

[2015](catalog/Q10-2015.md) · [2016](catalog/Q10-2016.md) · [2017](catalog/Q10-2017.md) · [2018](catalog/Q10-2018.md) · [2019](catalog/Q10-2019.md) · [2020](catalog/Q10-2020.md) · [2021](catalog/Q10-2021.md) · [2022](catalog/Q10-2022.md) · [2023](catalog/Q10-2023.md) · [2024](catalog/Q10-2024.md) · [2025](catalog/Q10-2025.md) · [2026](catalog/Q10-2026.md)

## Q11

Business Travel (Sea) · type, unit, no_of_passenger, travel, remark, supporting_document (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q11.json:6`)

[2015](catalog/Q11-2015.md) · [2016](catalog/Q11-2016.md) · [2017](catalog/Q11-2017.md) · [2018](catalog/Q11-2018.md) · [2019](catalog/Q11-2019.md) · [2020](catalog/Q11-2020.md) · [2021](catalog/Q11-2021.md) · [2022](catalog/Q11-2022.md) · [2023](catalog/Q11-2023.md) · [2024](catalog/Q11-2024.md) · [2025](catalog/Q11-2025.md) · [2026](catalog/Q11-2026.md)

## Q12

Business Travel (Land) · type, unit, consumption, no_of_passenger, travel, remark, supporting_document (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q12.json:6`)

[2015](catalog/Q12-2015.md) · [2016](catalog/Q12-2016.md) · [2017](catalog/Q12-2017.md) · [2018](catalog/Q12-2018.md) · [2019](catalog/Q12-2019.md) · [2020](catalog/Q12-2020.md) · [2021](catalog/Q12-2021.md) · [2022](catalog/Q12-2022.md) · [2023](catalog/Q12-2023.md) · [2024](catalog/Q12-2024.md) · [2025](catalog/Q12-2025.md) · [2026](catalog/Q12-2026.md)

## Q13

Freighting Goods · type, fuel_type, class, air_type, unit, no_of_tonne, travel, remark, supporting_document (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q13.json:6`)

[2015](catalog/Q13-2015.md) · [2016](catalog/Q13-2016.md) · [2017](catalog/Q13-2017.md) · [2018](catalog/Q13-2018.md) · [2019](catalog/Q13-2019.md) · [2020](catalog/Q13-2020.md) · [2021](catalog/Q13-2021.md) · [2022](catalog/Q13-2022.md) · [2023](catalog/Q13-2023.md) · [2024](catalog/Q13-2024.md) · [2025](catalog/Q13-2025.md) · [2026](catalog/Q13-2026.md)

## Q14

Hotel Stay · type, no_of_rooms, no_of_nights, remark, supporting_document (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q14.json:6`)

[2015](catalog/Q14-2015.md) · [2016](catalog/Q14-2016.md) · [2017](catalog/Q14-2017.md) · [2018](catalog/Q14-2018.md) · [2019](catalog/Q14-2019.md) · [2020](catalog/Q14-2020.md) · [2021](catalog/Q14-2021.md) · [2022](catalog/Q14-2022.md) · [2023](catalog/Q14-2023.md) · [2024](catalog/Q14-2024.md) · [2025](catalog/Q14-2025.md) · [2026](catalog/Q14-2026.md)

## Q15

Food Consumption · type, unit, consumption, remark, supporting_document (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q15.json:8`)

[2015](catalog/Q15-2015.md) · [2016](catalog/Q15-2016.md) · [2017](catalog/Q15-2017.md) · [2018](catalog/Q15-2018.md) · [2019](catalog/Q15-2019.md) · [2020](catalog/Q15-2020.md) · [2021](catalog/Q15-2021.md) · [2022](catalog/Q15-2022.md) · [2023](catalog/Q15-2023.md) · [2024](catalog/Q15-2024.md) · [2025](catalog/Q15-2025.md) · [2026](catalog/Q15-2026.md)

## Q16

Employee Commute · type, class, air_type, unit, consumption, no_of_passenger, travel, remark, supporting_document (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q16.json:6`)

[2015](catalog/Q16-2015.md) · [2016](catalog/Q16-2016.md) · [2017](catalog/Q16-2017.md) · [2018](catalog/Q16-2018.md) · [2019](catalog/Q16-2019.md) · [2020](catalog/Q16-2020.md) · [2021](catalog/Q16-2021.md) · [2022](catalog/Q16-2022.md) · [2023](catalog/Q16-2023.md) · [2024](catalog/Q16-2024.md) · [2025](catalog/Q16-2025.md) · [2026](catalog/Q16-2026.md)

## Q17

Transmission & Distribution Loss · type, unit, consumption, remark, supporting_doc (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q17.json:9`)

[2015](catalog/Q17-2015.md) · [2016](catalog/Q17-2016.md) · [2017](catalog/Q17-2017.md) · [2018](catalog/Q17-2018.md) · [2019](catalog/Q17-2019.md) · [2020](catalog/Q17-2020.md) · [2021](catalog/Q17-2021.md) · [2022](catalog/Q17-2022.md) · [2023](catalog/Q17-2023.md) · [2024](catalog/Q17-2024.md) · [2025](catalog/Q17-2025.md) · [2026](catalog/Q17-2026.md)

## Q18

Freighting goods · type, fuel_type, class, air_type, unit, no_of_tonne, travel, remark, supporting_document (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q18.json:6`)

[2015](catalog/Q18-2015.md) · [2016](catalog/Q18-2016.md) · [2017](catalog/Q18-2017.md) · [2018](catalog/Q18-2018.md) · [2019](catalog/Q18-2019.md) · [2020](catalog/Q18-2020.md) · [2021](catalog/Q18-2021.md) · [2022](catalog/Q18-2022.md) · [2023](catalog/Q18-2023.md) · [2024](catalog/Q18-2024.md) · [2025](catalog/Q18-2025.md) · [2026](catalog/Q18-2026.md)

## Q19

Renewable Electricity Generation – Avoided Emission · type, unit, source, consumption, remark, supporting_doc (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q19.json:6`)

[2015](catalog/Q19-2015.md) · [2016](catalog/Q19-2016.md) · [2017](catalog/Q19-2017.md) · [2018](catalog/Q19-2018.md) · [2019](catalog/Q19-2019.md) · [2020](catalog/Q19-2020.md) · [2021](catalog/Q19-2021.md) · [2022](catalog/Q19-2022.md) · [2023](catalog/Q19-2023.md) · [2024](catalog/Q19-2024.md) · [2025](catalog/Q19-2025.md) · [2026](catalog/Q19-2026.md)

## Open questions

DECIDE which deployed form versions and reference factors supersede these files. The form selection and factor merge paths permit differences (src/services/database-form-engine/getFormSchemaForYear.ts:14, src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:80).

DECIDE how to reconcile the question routes with the fallback forms. For example Q17 is labeled end-of-life treatment in navigation but the shipped 2026 definition describes electricity transmission and distribution loss (src/utils/ghg-slug-resolver.ts:32, src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q17.json:1). The mismatch is not limited to Q17. Navigation names (src/utils/ghg-slug-resolver.ts:17-35) differ from the shipped titles for Q3, Q4, Q5 and Q6 to Q17: for example Q10 is “Waste Generated in Operations” in navigation but Business Travel (Air) in its definition, Q11 is Business Travel against Sea, Q12 Employee Commuting against Land, Q14 Downstream Transportation against Hotel Stay. Only Q1, Q2 and Q19 match, with Q13 and Q18 close. Q6, Q7 and Q8 carry no title in the file, so the Coverage heading shows only the code; their first choices are water supply, water treatment and goods types.
