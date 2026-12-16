# Travel distances: flights between airports and other travel questions

Status: research note; for now the owner chose option a, today's library pinned to 2.0.0 (ADR 0018) · Scope: GHG release 1 (Q10 and the C6 air rows now; C4, C6, C7, C9 with M5) · Date: 2026-12-15

**Rule this note follows:** stored values do not change. Today's app stores `travel` as a rounded whole number of kilometres and calculates emissions from it. Any new way of producing `travel` must give the same integer for the same two airports.

Old-code citations refer to the main-dev snapshot at `D:/esgtech-maindev`. `<form>` is short for `src/app/(user)/sites/[siteId]/assessment/_form`. Measurements (marked *measured*) come from throwaway scripts run outside this repository against the npm tarballs of `airport-data-js` 2.0.0, 3.1.0 and 4.1.2. The 2.0.0 tarball's SHA-512 matches the integrity hash in the old app's `bun.lock:1151`. Nothing was installed into either repository.

---

## 1. Question and short answer

**Question:** what is the best way to work out travel distances, both flights between airports and every other travel question that takes a distance?

**Recommendation:** option **(c)**: a server-side airport table and a server-side distance function, both pinned to `airport-data-js@2.0.0`.

- **The table:** the 9,039 IATA airports in 2.0.0, with their coordinates. It is reference data, not org data.
- **The distance:** a Python port of the library's haversine. It runs in binary64 and rounds like `Math.round`, as `ghg/calc/jsnum.py` already does (ADR 0016).
- **Who calls it:** two read-only operations, *search airports* and *airport distance*. The entry screen, the bulk dialog and agents all call them to pre-fill `travel`, which is exactly where today's browser does it. The create and update operations keep trusting `travel`, as today.
- **Why it is safe:**
  - *Measured:* the Python port gives the same rounded kilometres as the library for 200,000 of 200,000 sampled routes.
  - *Measured:* across all 81,694,482 ordered airport pairs, no distance comes closer than 1.3e-8 km to a .5 rounding boundary. The largest Python and JavaScript float difference seen was 2.9e-11 km, about 400 times smaller than that margin.
  - No new library is needed.

**Every other distance is typed in by the user today.** That covers sea, land, freight, commuting, C4, C6 sea and land, C7 and C9. Adding road, rail or sea route lookups would be new behaviour and would need an ADR. Section 4 lists the options for that case.

## 2. Today's behaviour

### 2.1 Where a distance is computed

| # | Place | Question / field | How | Units, rounding | Stored or pre-fill |
|---|---|---|---|---|---|
| 1 | Entry form, new entry | Q10 `travel`; C6 distance-based air rows `travel` | The user picks two airports from an autocomplete (`AirportAutocomplete.tsx:129`, minimum 2 characters, 300 ms debounce in `AirportSelector.tsx:126-142`). The selected IATA code is stored (`AirportAutocomplete.tsx:148`). A form effect then calls `calculateDistance(origin, destination)` when both codes match `/^[A-Z]{3}$/i` (`<form>/components/form-engine/FormEngine.tsx:169-234`). | km, `Math.round(distance).toString()`; set only when `distance > 0` (`FormEngine.tsx:209-210`) | Pre-fills `travel`. The field is hidden for new entries (`<form>/config/questions/2026/Q10.json:178`, visibility `isEditingHistoricalEntry`), so the user cannot override it. |
| 2 | Entry form, "Flight Route Calculator (Optional)" widget | Q10 historical entries, meaning entries with an id and no airport codes (`<form>/lib/form-engine/resolvers.ts:295-299`) | `AirportSelector` calls `calculateDistance` (`src/components/AirportSelector.tsx:190-210`) and hands the result to `handleDistanceCalculated` (`FormEngine.tsx:433-440`). | km, `Math.round`. The widget also shows miles as `Math.round(distance * 0.621371)`, for display only (`AirportSelector.tsx:423-425`). | Pre-fills `travel`, which the user can edit on a historical entry (`Q10.json:178`, visible and required only then). |
| 3 | Entry form, editing an entry that has airports | Q10, C6 air | The same effect as row 1 runs on open: `prevAirportsRef` starts empty, so the airports count as changed and `travel` is recalculated and marked dirty (`FormEngine.tsx:175-226`). Airport fields are visible for such entries (`resolvers.ts:302-310`; `Q10.json:120`). From code reading; not run. | as row 1 | Saving the edit stores the recalculated `travel`. |
| 4 | Bulk import (`.xlsx` upload) | Q10, and C6 `distance_based_method` | Airport columns are read even though the template omits them (`hideInExcel`, `<form>/components/BulkImportGrid.tsx:1541-1542`). When `travel` is null or 0 and both airports are present, it calls `calculateDistance` (`BulkImportGrid.tsx:1788-1811`). | km, `Math.round` | Writes the rounded distance to **both** `travel` and `consumption` (`BulkImportGrid.tsx:1804-1805`), as `entries.md` notes. |
| 5 | Bulk grid, editing an airport cell | Q10, C6 | Same as row 4 (`BulkImportGrid.tsx:1016-1045`) | km, `Math.round` | Same: `travel` and `consumption` |
| 6 | Dev fixtures and a scratch script | none (tooling) | `scripts/dev/action-fixtures-contracts.ts:188-200` (DEL to LHR); `scratch/check_distance.js:1-12` | `String(Math.round(distance))` | Not product behaviour |

**Searches that found nothing.** Searching `src/` for `haversine`, `geolib`, `distancematrix`, `maps.googleapis`, `google.maps`, `mapbox`, `osrm`, `openrouteservice`, `graphhopper`, `6371` and `deg2rad` finds no other distance code. The only matches are the `airport-data-js` imports in `BulkImportGrid.tsx:55`, `FormEngine.tsx:5`, `AirportAutocomplete.tsx:5` and `AirportSelector.tsx:5`. **The server never computes a distance.**

### 2.2 How the server uses the distance

- **Q10:** quantity = `consumption` if it is present, else `no_of_passenger x (travel || kilo_meters_travelled)`; emission = quantity x factor / 1000 (`<form>/server/calculate-emission.ts:156-169`). The server takes `travel` as given (`entries.md:378`).
- **C6 air:** quantity = `travel x (no_of_passenger || 1)`. `consumption` is not read (`<form>/server/calculate-ghg-emission.ts:433-438`).
- **Return flight:** the second row is the first payload with the airports swapped, so it reuses the same `travel` (`src/app/api/assessment/v2/insert/route.ts:307-315`). *Measured:* the library's haversine gives exactly the same result in both directions for all 2.0.0 pairs.
- **Bulk rows pass through unchanged.** The dialog sends grid rows as they are, minus `_rowId`, `_errors`, `_submitError` and `_displayIndex` (`<form>/components/AssessmentFormDetailV2.tsx:409-414`). The bulk route calculates on that payload and stores it (`src/app/api/assessment/v2/bulk-insert/route.ts:281-323`).
  - **Consequence (code reading, not run):** a bulk-imported Q10 row whose distance came from airports carries `consumption = distance`. Q10 therefore stores emission = distance x factor and **ignores `no_of_passenger`**.
  - `entries.md` records that both fields are written, but not this consequence. It is today's behaviour and stays. The spec's `reviews/` file should record it.
- **Unknown codes.** An airport code missing from the dataset makes `calculateDistance` return `null`, so `travel` stays empty. The form autocomplete only offers dataset airports. An API or bulk row with an unknown code and no `travel` calculates to `passengers x 0 = 0`.

### 2.3 Every other distance field is typed in

All of these fields are plain `number` inputs with no lookup, from a scan of the 2026 configurations. The factor unit decides how each number is read: `km`, `miles`/`mile`, `passenger_km` or `tonne.km`. Nothing converts miles to km. The miles factor is used instead.

| Question | Field(s) | Calculation |
|---|---|---|
| Q11 Sea | `travel` (Distance Travelled) | `no_of_passenger x travel` (`calculate-emission.ts:195-196`) |
| Q12 Land | `travel`, `consumption` | `passenger_km`: passengers x travel; otherwise `consumption` (`calculate-emission.ts:488-495`) |
| Q13 / Q18 Freight | `travel` (or `distance`) | `tonne.km`: tonnes x distance; otherwise distance (`calculate-emission.ts:388-393`) |
| Q16 Commute | `travel`, `consumption` (both labelled "Distance Travelled") | as Q12 (`calculate-emission.ts:607-615`). The bulk import moves the value between the two by unit (`BulkImportGrid.tsx:1688-1712`). |
| C4 / C9 distance-based | `db_travel` | per `calculation.md` |
| C6 distance-based, sea and land | `sea_travel`, `land_consumption` | `calculate-ghg-emission.ts:439-449` |
| C7 distance-based | `db_consumption` | `(db_consumption || db_travel) x (db_no_of_passenger || 1)` (`calculate-ghg-emission.ts:543`) |
| C7 average-data | `ad_one_way_distance` typed in. `ad_round_trip_distance = one_way x 2` and `ad_monthly_passenger_distance = employees x round_trip x working_days` are form formulas, not lookups (`<form>/config/ghg-protocol-questions/2026/c7/average_data_method.json:180-230`). | `calculate-ghg-emission.ts:523` |

The DEFRA flight band (domestic, short-haul, long-haul, international) is the user's `type` choice. The app never derives it from distance (`Q10.json`, field `type`).

## 3. Flights

### 3.1 What `airport-data-js@2.0.0` actually does

- **Version in use.** `package.json:86` declares `^2.0.0`, and `bun.lock:1151` pins 2.0.0. The caret range cannot pull in 3.x or 4.x.
- **Formula** (`lib/index.js` in the tarball). This is haversine on a sphere with R = 6371 km and no uplift:
  ```js
  w = r => r*Math.PI/180
  n = sin(w(la2-la1)/2)^2 + cos(w(la1))*cos(w(la2))*sin(w(lo2-lo1)/2)^2
  d = 2*Math.atan2(Math.sqrt(n), Math.sqrt(1-n)) * 6371   // km
  ```
  Coordinates go through `parseFloat`. They are already numbers in the 2.0.0 data (*measured*), so `parseFloat` changes nothing.
- **Lookup.** A 3-character upper-case code matches `iata`. A 4-character code matches `icao`. The first match wins, and a miss returns `null`. *Measured:* there are no duplicate IATA codes in 2.0.0.
- **Autocomplete.** `getAutocompleteSuggestions` returns the first 10 records, in dataset order, whose `airport` name or `iata` contains the lower-cased query (2 characters minimum).
- **Dataset** (*measured*): 9,040 records, 9,039 of them with an IATA code. Coordinates have 0 to 8 decimals, most often 6. Fields include `iata`, `icao`, `time`, `country_code`, `continent`, `airport`, `latitude`, `longitude`, elevation, type, `scheduled_service` and links.
- **Size.** Data and code ship as one bundle: `dist/airport-data.min.js` is 3.04 MB, 730 KB gzipped (*measured*). It depends on `jsonpack ^1.1.5`. The npm metadata for jsonpack 1.1.5 has no `license` field (*unverified*).
- **Licence.** The package, code and data together, is **CC BY 4.0** (`LICENSE`, `package.json` `license`). Reuse requires credit, a link to the licence and a note of changes. Neither the 2.0.0 README nor the 4.x README names the upstream source of the 2.0.0 data ("a comprehensive dataset ... with regular updates").
  - The 4.x README and changelog describe syncing with OurAirports from 4.1.0 onwards. Where the 2.0.0 data came from is *unverified*.
- **Known data gaps in 2.0.0** (*measured* against 4.1.2):
  - AVR (Amravati, India) and PHH (Pokhara, Nepal) are missing.
  - JIO is "Jos Orno Imsula Airport, ID" in 2.0.0 but "Ontario International Heliport, US" in 4.1.2.
  - The 4.0.0 changelog fixes the AVR and PHH reassignments.

### 3.2 What changed in 3.x and 4.x

- **The formula is unchanged.** 3.1.0 and 4.1.2 still use haversine with R = 6371 (*measured*, from the published `lib/index.js`).
- **The data changed a lot:**
  - 3.x has 18,771 records and 4.1.2 has 18,765, with 10,238 IATA codes in 4.1.2.
  - 8,836 of 2.0.0's 9,039 IATA airports have different coordinates in 4.1.2.
  - FRU and HBE are not found in 4.1.2's listing.
- **Airport moves from 2.0.0 to 4.1.2** (*measured*): the median airport moved 0.75 km and the 90th percentile 12.4 km. 1,098 airports moved more than 10 km, and the largest move was a code reassignment of about 17,000 km.
- **Effect on stored values** (*measured*, 200,000 random pairs of 2.0.0 codes): **72.5% of routes get a different rounded `travel`**. The worst case is JIO to USI at 19,169 km in 2.0.0 and 6,551 km in 4.1.2. Named examples:

  | Route | 2.0.0 | 3.1.0 / 4.1.2 | Rounded change |
  |---|---|---|---|
  | DEL to LHR | 6,731.61 | 6,731.37 | 6,732 to 6,731 |
  | LHR to JFK | 5,539.70 | 5,540.66 | 5,540 to 5,541 |
  | BOM to DEL | 1,136.82 | 1,137.00 | 1,137 (same) |
  | BLR to DXB | 2,695.16 | 2,696.18 | 2,695 to 2,696 |
  | SIN to LHR | 10,883.29 | 10,881.52 | 10,883 to 10,882 |
- **4.0.0 type change.** 4.0.0 changes the TypeScript type of `latitude`/`longitude` from `string` to `number` (CHANGELOG 4.0.0). The values were already numbers, so this alone changes no distance.
- **4.1.0 autocomplete change.** 4.1.0 re-ranks `getAutocompleteSuggestions`: codes, cities and major airports come first, and partial ICAO codes match (CHANGELOG 4.1.0). The suggestions list would no longer match today's.
- **Dates.** npm publish times are 2.0.0 2025-07-24, 3.0.0 2025-12-05, 4.0.0 2026-09-12 and 4.1.2 2026-12-04. The GitHub CHANGELOG dates 2.0.0 to 2024-07-24, which disagrees with npm.
- **Licence.** Still CC BY 4.0; the SPDX string `CC-BY-4.0` appears from 4.1.1.

### 3.3 Is haversine "right"?

- **DESNZ asks for great-circle distance, with the 8% already in the factors.** Paragraph 8.38 of the 2025 methodology paper says an 8% uplift scales up Great Circle distances for indirect flight paths and delays. Paragraph 8.39 says adding 8% to Great Circle distances is the recommended principle and "is applied already to the conversion factors presented in the 2025 GHG Conversion factors set." Paragraph 8.18 says the paper's intermediate Table 38 excludes both the 8% and the RF uplift.
  - **So the user enters the plain great-circle distance, which is what today's app stores.** Adding 8% in the app would count it twice.
- **Flight bands are geographic.** Paragraph 8.9 calls the old "<3,700 km short-haul, >3,700 km long-haul" rule "relatively simplistic". Paragraph 8.10 defines short-haul and long-haul by geography: UK to Europe and North Africa is short-haul, other destinations are long-haul. Domestic means start and end in the UK. Distance does not drive the band, which matches today's user-chosen `type`.
- **ICAO uses a different correction.** The ICAO calculator (methodology v13.1, section 4.2) takes great-circle distance from ICAO Doc 7910 coordinates and **adds** 50 km below 550 km, 100 km from 550 to 5,500 km, and 125 km above 5,500 km. Applied to DESNZ factors this would double-count, so it is for comparison only.
- **GHG Protocol is less specific.** The Scope 3 Technical Guidance asks for distance by mode for C6 (p. 83) and commuting distance by mode for C7 (pp. 88-89). For C4 and C9 it allows "online maps or calculators" and "the shortest theoretical distance" when the actual distance is unavailable (p. 57). It prescribes no flight-distance formula.
- **Sphere versus ellipsoid** (*measured*, 200,000 pairs, haversine R=6371 against Vincenty on WGS84):

  | Statistic | Relative difference | Absolute difference |
  |---|---|---|
  | Median | 0.12% | 9.7 km |
  | 99th percentile | 0.45% | 31 km |
  | Maximum | 0.54% | 38 km |

  - This is 20 to 75 times larger than the ±0.5 km that `Math.round` absorbs. **Switching to Vincenty or Karney would change almost every stored `travel`**, so it is excluded by the overriding rule.
  - Vincenty failed to converge on 1 nearly antipodal pair. Karney's algorithm (GeographicLib, MIT, Python package 2.1) is the robust choice if an ellipsoid is ever wanted, but that would need an ADR.

### 3.4 Parity risks for any new implementation

1. **Different coordinates** (any dataset other than 2.0.0's): changes about 72% of routes.
2. **A different formula or radius**, such as an ellipsoid or R = 6371.0088: changes most routes.
3. **Rounding:**
   - `Math.round` rounds halves up. Python's `round` rounds halves to even, and `Decimal` rounding depends on its mode.
   - *Measured:* across all 81.7 million ordered pairs, the closest fractional part to .5 is 1.26e-8 km away, so the choice is moot for this dataset. Use `jsnum.math_round` anyway.
4. **libm differences:**
   - CPython 3.14.5 on Windows matched V8 bit for bit on 80.7% of sampled pairs, and the rest differed by at most 2.9e-11 km. *Measured:* the rounded result matched on 200,000 of 200,000.
   - Production runs on Linux glibc with Python 3.15. That combination was not measured (*unverified*), but it needs to stay within the 1.26e-8 margin.
5. **Distance only when greater than 0, and empty on a miss.** Today `travel` is set only when the raw distance is above 0, and stays empty when a code is unknown. 24 co-located ordered pairs round to 0 (*measured*).
6. **Text versus number.** The form stores `travel` as text (`"6732"`) and bulk import stores a number. `jsnum.number` already treats both alike.
7. **Recalculation on edit** (§2.1 row 3). If the dataset ever changes, opening and saving an old entry would rewrite its `travel`.

### 3.5 Options

| Option | What | Parity | Agents and API | Bulk | Stack and licence | Trade-off |
|---|---|---|---|---|---|---|
| **a. Pin `airport-data-js@2.0.0` in the browser** | Same calls as today, in the React form and the bulk dialog | Exact, because it is the same code | Agents cannot run browser code, so they must supply `travel` themselves | Browser-side, as today | Outside the stack table, so it needs owner approval. CC BY 4.0 attribution is required. A 730 KB gzipped bundle needs lazy loading. Dataset frozen at mid-2025, with AVR and PHH missing. | Least work, but distance logic lives only in the browser, against the one-operation-layer rule. The dependency never gets updates. |
| **b. `airport-data-js@4.x` in the browser** | As (a), current data | **Breaks parity**: about 72% of new routes differ. Editing an old entry rewrites its `travel` (§3.4 item 7). | As (a) | As (a) | As (a), plus changes to suggestion ranking | Better data, but it changes stored values. It needs an ADR that overrides the spec, and a rule for old entries. |
| **c. Server-side airport table plus Python haversine reproducing 2.0.0** (recommended) | Extract the 2.0.0 records (code, ICAO, name, country, lat, lon) once into a versioned data file loaded into a reference table. Add read operations *search airports* and *airport distance*. The frontend and bulk dialog call them. | Same rounded `travel` on every pair (*measured* on 200k, margin argument for all 81.7M). Autocomplete reproduces 2.0.0's first-10 substring rule. | Agents call the same read operation, then propose a write as usual | The bulk dialog asks the server for distances in one batch call before submit. It keeps today's `travel` and `consumption` fill. | No new library (`math` only). Data is CC BY 4.0, so attribution must appear in the app. Float use needs ADR 0016 extended, or the function placed in `ghg/calc/jsnum.py`. | One source of truth, testable with golden data. Dataset updates become a deliberate, versioned act. |
| **d. Defer** | Q10 new-entry screen stays unfinished. The API takes `travel` as today (`docs/adr/README.md`, carried-forward list). | No change | API callers send `travel` | Airport-only rows get no distance | none | Today's users lose the airport picker, which is a visible regression. |

Notes on (c):

- **Updates can add but not move.** New IATA codes (AVR, PHH, LTH, ...) can be added without changing any existing route. Changing the coordinates or meaning of an existing code changes future and re-edited routes, so it needs an owner ADR. A per-version table, like factor sets, would let old entries keep the version they used.
- **Where the code lives.** The table has no `org_id`, so no RLS. Reads require sign-in. The *airport distance* operation is read-only, so agent tokens can call it under the existing agent-write block.
- **Rebuild instead of 2.0.0.** OurAirports (public domain, refreshed nightly) is an alternative source if the owner later rebuilds the table rather than freezing 2.0.0. OpenFlights is ODbL with share-alike for public derived databases, and its GitHub copy is a "sporadically updated static snapshot". IATA's official code list (Airline Coding Directory) is a paid subscription.

## 4. Other travel distances

Today every non-flight distance is typed in (§2.3). Any lookup would be **new behaviour**. It would need an ADR, and the stored value would become a snapshot of the service's answer on that day. These are options only.

| Service | Cost / limits | Licence and storage | Self-host | Notes |
|---|---|---|---|---|
| Google Routes API, Compute Route Matrix | Essentials: 10,000 elements free per month, then $5 per 1,000. Pro: $10 per 1,000. India accounts get higher caps. Distance Matrix is legacy and cannot be enabled for new projects from October 2026. | Terms §3.2.3(a): do not "pre-fetch, index, store ... directions, distance matrix results ... outside the services". §3.2.3(b): no caching unless the service terms allow it. Routes service terms §20.3 allow caching lat/lng for 30 days only. §20.1 allows use without a Google map; §20.2 forbids use with a non-Google map. | No | Storing a distance in an entry permanently, for audit, conflicts with §3.2.3(a). Data residency for Indian customers is *unverified*. |
| Mapbox Matrix API | Billed per element; 25 coordinates (625 elements) per request; 60 requests per minute | Storage and display rules are in the Product Terms PDF, which was not read (*unverified*) | No | |
| openrouteservice (HeiGIT) | Free Standard plan: Directions 2,000 per day, Matrix 500 per day (from the plans page, via search; *unverified* directly). On-premise has no limits. | Software GPL-3.0 / LGPL-3.0; OpenStreetMap data under ODbL (attribution) | Yes, Docker | |
| OSRM | Free | BSD-2-Clause; OSM data | Yes | Many-to-many table service. The project's public demo server has a usage policy and is not for production. |
| GraphHopper | Engine free; Matrix API is part of the commercial Directions API | Apache-2.0 | Yes, routing; matrix not in the open-source feature list | |

- **Rail and sea.** No first-party rail-distance service was evaluated. OSM-based engines can route rail only with custom profiles (*unverified*). GHG Protocol mentions "published port-to-port travel distances" for shipping (p. 57). No source was evaluated (*unverified*).
- **Residency.** A self-hosted OSRM or openrouteservice in the production region keeps addresses on our own servers. Hosted services send addresses to a third party.

## 5. Recommendation and what the ADR needs to say

**Recommendation:** option (c).

An ADR, for example "Airport list and flight distance", should record:

1. **Source and version.** `airport-data-js@2.0.0`, tarball SHA-512 as in `bun.lock:1151`. CC BY 4.0, with the required attribution and the place it is shown.
2. **Data shape and storage.** Fields kept, IATA codes only, the one record without IATA (KCDD) dropped. Stored as a versioned data file plus a reference table. Not org-scoped.
3. **Formula.** Haversine, R = 6371, degrees to radians as `r*pi/180`, in today's operand order, binary64, rounded with `jsnum.math_round`. This extends ADR 0016's float exception to this one function, or places it in `ghg/calc/jsnum.py`. The AGENTS.md stack table is unchanged.
4. **Behaviour kept:**
   - `travel` is pre-filled by the read operation, never computed inside create or update.
   - Set only when the distance is above 0. No uplift. Miles shown only in the widget.
   - Autocomplete returns the first 10 name or IATA substring matches in 2.0.0 order.
   - Recalculation on edit (§2.1 row 3).
   - Bulk fills `travel` and `consumption` for Q10 and C6 airport rows with no distance.
5. **Tests.**
   - A parity test of the Python function against values exported from 2.0.0. A fixed sample in CI, plus a one-off run over all 81.7M pairs on the production image (Linux, Python 3.15).
   - Golden Q10 rows that have airports must keep their `travel` when re-derived. How many golden rows carry airports is *unverified*; the golden data was not opened.
6. **Update policy.** Adding new codes is allowed. Moving or re-meaning an existing code needs a new ADR that states what happens to old entries.
7. **Out of scope.** Road, rail and sea lookups (section 4) stay user-entered.

## 6. Sources

Old app (`D:/esgtech-maindev`, main-dev d4a35ffd2):

- `package.json:86`; `bun.lock:37`, `bun.lock:1151`
- `src/components/AirportSelector.tsx:5, 96, 106, 126-176, 178-210, 423-425`
- `src/components/AirportAutocomplete.tsx:5, 82, 129, 148`
- `<form>/components/form-engine/FormEngine.tsx:5, 122-125, 169-234, 433-487, 560-566, 614-616, 662-682`
- `<form>/lib/form-engine/resolvers.ts:288-310`
- `<form>/config/questions/2026/Q10.json:107, 120, 138, 156, 178, 208`; `<form>/config/questions/2015/Q10.json:123-213`
- `<form>/config/ghg-protocol-questions/2026/c6/distance_based_method.json:243-386`; `.../2026/c7/average_data_method.json:180-230`
- `<form>/components/BulkImportGrid.tsx:55, 416, 1016-1045, 1541-1542, 1688-1712, 1788-1811`
- `<form>/components/AssessmentFormDetailV2.tsx:396-436`
- `src/app/api/assessment/v2/bulk-insert/route.ts:281-323`; `src/app/api/assessment/v2/insert/route.ts:305-330`
- `<form>/server/calculate-emission.ts:156-169, 195-196, 388-393, 488-495, 607-615`
- `<form>/server/calculate-ghg-emission.ts:423-449, 523, 543`
- `scripts/dev/action-fixtures-contracts.ts:186-200`; `scratch/check_distance.js:1-12`

This repository:

- `AGENTS.md`
- `docs/spec/entries.md:376-386, 524`; `docs/spec/calculation.md:174-180`
- `docs/adr/0016-entry-arithmetic-and-period.md`; `docs/adr/0017-spreadsheets-in-the-browser.md`
- `docs/adr/README.md` (carried-forward Q10 item)
- `backend/ghg/calc/jsnum.py` (`math_round`)

airport-data-js:

- npm registry metadata and tarballs: https://registry.npmjs.org/airport-data-js (2.0.0, 3.1.0, 4.1.2). Files read: `package.json`, `LICENSE`, `README.md`, `lib/index.js`.
- CHANGELOG: https://github.com/aashishvanand/airport-data-js/blob/main/CHANGELOG.md
- Package page: https://www.npmjs.com/package/airport-data-js

Guidance:

- DESNZ, *2025 Government greenhouse gas conversion factors for company reporting: Methodology paper*, paras 8.9, 8.10, 8.18, 8.37-8.39 (pp. 95-107): https://assets.publishing.service.gov.uk/media/6846b0870392ed9b784c0187/2025-GHG-CF-methodology-paper.pdf
- ICAO, *Carbon Emissions Calculator Methodology* v13.1 (Aug 2024), section 4.2: https://icec.icao.int/Documents/Methodology%20ICAO%20Carbon%20Emissions%20Calculator_v13_Final.pdf
- GHG Protocol, *Technical Guidance for Calculating Scope 3 Emissions* v1.0, pp. 51-60 (C4), 82-85 (C6), 87-89 (C7): https://ghgprotocol.org/sites/default/files/standards/Scope3_Calculation_Guidance_0.pdf
- Karney, *Algorithms for geodesics*, J. Geodesy 87 (2013): https://arxiv.org/abs/1109.4448; GeographicLib Python 2.1 (MIT): https://pypi.org/project/geographiclib/

Airport data:

- OurAirports open data (public domain, nightly): https://ourairports.com/data/
- OpenFlights data (ODbL / DbCL): https://openflights.org/data.php
- IATA codes and the Airline Coding Directory: https://www.iata.org/en/services/codes

Routing services:

- Google Maps Platform Terms §3.2.3: https://cloud.google.com/maps-platform/terms
- Service Specific Terms §5, §20: https://cloud.google.com/maps-platform/terms/maps-service-terms
- Pricing: https://developers.google.com/maps/billing-and-pricing/pricing
- Routes billing: https://developers.google.com/maps/documentation/routes/usage-and-billing
- Distance Matrix (legacy): https://developers.google.com/maps/documentation/distance-matrix/overview
- Mapbox Matrix API: https://docs.mapbox.com/api/navigation/matrix/; terms: https://www.mapbox.com/legal/tos
- openrouteservice: https://github.com/GIScience/openrouteservice; plans: https://account.heigit.org/info/plans
- OSRM: https://github.com/Project-OSRM/osrm-backend
- GraphHopper: https://github.com/graphhopper/graphhopper
