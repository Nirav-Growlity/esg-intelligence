# 0012 Countries and states

- Status: accepted
- Date: 2026-12-14
- Decided by: the owner, during M2
- Overrides: what the site and organization forms store in `country` and `state` (sites.md "Data", organizations.md "Data"), and the source of the two dropdowns (organizations.md, `/api/countries` and `/api/states`)

## Context

The site form needs a country dropdown and a state dropdown that depends on it. Today's app reads them from `countries` and `states` tables. Those tables exist only in the database, with no seed or migration in the old repository, and two routes serve them without a session check. Sites and organizations store the English country name and state name as text. M1's organization form used free text until this decision.

## Options

| Option | Trade-off |
|---|---|
| Copy today's tables from the dev database | Same names as today, but an export from the old app and data nobody maintains |
| pycountry 26.2.16 (Debian iso-codes, LGPL) | The ISO standard with translations, but state names are local spellings ("Mahārāshtra", "Bayern", "Dubayy", "Guangdong Sheng") even in English |
| countrystatecity-countries 3.1.0 (dr5hn, ODbL data) | English names people expect ("Maharashtra", "Bavaria", "Dubai") with ISO 3166-2 codes and country names in 19 languages, but 81 MB with cities and frequent breaking data releases |
| Free text | No list to maintain, but no validation and nothing to translate |

## Decision

- **Data:** countrystatecity-countries, as a development dependency only. `just geo-export` writes countries (ISO 3166-1 alpha-2 code, English name, translated names) and states (ISO 3166-2 code, English name) to `backend/geo/data.json`, which is committed. The app reads that file, so the production image carries no cities and the data changes only when someone reruns the export and reviews the diff.
- **Storage:** sites and organizations store codes: `country` is the alpha-2 code ("IN") and `state` the ISO 3166-2 code ("IN-MH") or empty. Screens show the name in the user's language. The server refuses a code that is not in the list, and a state that does not belong to the chosen country.
- **Serving:** `GET /api/v1/geo/countries` and `GET /api/v1/geo/states?country=` need a signed-in session (security: today's routes need none).
- **Both forms:** the organization form switches to the same dropdowns in M2.
- **Credit:** the data is from the Countries States Cities Database (dr5hn), ODbL 1.0. The credit line lives in `backend/geo/AGENTS.md` next to the data.

## Consequences

- M11 maps each old organization and site's country and state names to codes, and lists any name it can't match for the owner.
- A stored code that later leaves the list (a renamed or retired region) still displays: screens fall back to the stored code.
