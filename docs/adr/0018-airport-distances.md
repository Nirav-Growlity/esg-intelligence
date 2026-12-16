# 0018 Airport distances

- Status: accepted
- Date: 2026-12-16
- Decided by: the owner, after M4

## Context

Q10 (flights) stores the IATA codes of two airports and a `travel` distance in whole kilometres. Today's app fills `travel` in the browser with `airport-data-js` 2.0.0: airport search, and `Math.round` of the library's haversine distance (R = 6371 km, no uplift). The server takes `travel` as given. The research is in `docs/proposals/travel-distances.md`. Versions 3.x and 4.x move the coordinates of 8,836 airports, which changes the rounded distance on about 72% of routes, and editing an entry with airports recalculates `travel`.

## Options

| Option | Trade-off |
|---|---|
| `airport-data-js` 2.0.0 in the browser, pinned | The same search, data and distance as today; a 3 MB bundle loaded only for flight forms; no server-side distance for agents or API rows |
| `airport-data-js` 4.x | Maintained, but changes stored distances |
| Server-side airport table with the same formula in Python | Distances for agents and bulk rows too; more work now |
| Calculated distances for every travel question (road, rail, sea) through a routing service | What the owner wants eventually; new behaviour, a paid service or a large self-hosted one |

## Decision

For now, `airport-data-js` pinned to exactly 2.0.0, loaded lazily in the browser, reproduces today's airport search, flight distance, edit-time recalculation and bulk fill. Renovate is switched off for the package. Its CC BY 4.0 credit is in `frontend/public/third-party-notices.txt`.

## Consequences

- Upgrading the package changes stored flight distances, so it needs a new ADR.
- Agents and API callers still send `travel` themselves, as today.
- Calculating every travel distance from start and end points worldwide stays open (`docs/proposals/travel-distances.md`, sections 4 and 5); it would replace this decision for new entries only.
