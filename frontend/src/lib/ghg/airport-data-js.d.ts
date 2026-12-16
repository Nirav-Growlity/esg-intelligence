// airport-data-js 2.0.0 ships no types; only the calls the app makes are declared.
declare module 'airport-data-js' {
  export interface AirportRecord {
    iata: string
    icao: string
    airport: string
    country_code: string
    latitude: number
    longitude: number
  }
  export function getAutocompleteSuggestions(query: string): Promise<AirportRecord[]>
  export function getAirportByIata(code: string): Promise<AirportRecord[]>
  export function calculateDistance(origin: string, destination: string): Promise<number | null>
}
