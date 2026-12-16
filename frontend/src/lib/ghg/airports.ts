/** Airports and flight distances from `airport-data-js` 2.0.0, the library today's app uses.
 * Later versions move airports and so change stored distances, hence the exact pin (ADR 0018).
 * Its data and code are one 3 MB bundle, loaded on first use. */
import type { AirportRecord } from 'airport-data-js'

type Library = typeof import('airport-data-js')

export interface Airport {
  code: string
  name: string
  countryCode: string
}

let library: Promise<Library> | undefined

export function loadAirports(): Promise<Library> {
  library ??= import('airport-data-js').then((mod) => {
    const cjs = mod as Library & { default?: Library }
    return cjs.default ?? cjs
  })
  return library
}

const toAirport = (record: AirportRecord): Airport => ({
  code: record.iata,
  name: record.airport,
  countryCode: record.country_code,
})

/** The first 10 airports whose name or IATA code contains the text; none below 2 characters. */
export async function searchAirports(query: string): Promise<Airport[]> {
  const found = await (await loadAirports()).getAutocompleteSuggestions(query)
  return found.map(toAirport)
}

/** The airport with this IATA code, or null when the code is not an upper-case one the data has. */
export async function findAirport(code: string): Promise<Airport | null> {
  try {
    const record = (await (await loadAirports()).getAirportByIata(code)).at(0)
    return record ? toAirport(record) : null
  } catch {
    return null
  }
}

/** The library's great-circle distance in km (three letters look up IATA, four ICAO), or null
 * when either code is unknown. */
export async function distanceKm(origin: string, destination: string): Promise<number | null> {
  try {
    return await (await loadAirports()).calculateDistance(origin, destination)
  } catch {
    return null
  }
}

/** The distance the form stores in `travel`: whole kilometres, only when above 0
 * (FormEngine.tsx:205-210). */
export async function roundedDistance(origin: string, destination: string): Promise<number | null> {
  const km = await distanceKm(origin.toUpperCase(), destination.toUpperCase())
  return km !== null && km > 0 ? Math.round(km) : null
}
