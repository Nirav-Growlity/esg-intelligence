/** Countries and states as ISO codes with names (ADR 0012). The lists never change while
 * the app runs, so they are fetched once. */
import { useMemo } from 'react'
import { useLocale } from 'use-intl'

import { useGeoCountries, useGeoStates } from '@/api/generated/geo/geo'
import type { Option as GeoOption } from '@/api/generated/model'
import type { Option } from '@/components/simple-select'

const FOREVER = { staleTime: Infinity, gcTime: Infinity }

const asOptions = (rows: GeoOption[] | undefined): Option[] =>
  (rows ?? []).map((row) => ({ value: row.code, label: row.name }))

export function useCountryOptions(): Option[] {
  const lang = useLocale()
  return asOptions(useGeoCountries({ lang }, { query: FOREVER }).data)
}

export function useStateOptions(country: string): Option[] {
  return asOptions(
    useGeoStates({ country }, { query: { ...FOREVER, enabled: country !== '' } }).data,
  )
}

/** Names in English, as the forms' own lists write them, by code. */
export function useEnglishCountries(): ReadonlyMap<string, string> {
  const { data } = useGeoCountries({ lang: 'en' }, { query: FOREVER })
  return useMemo(() => new Map(data?.map((row) => [row.code, row.name])), [data])
}

/** A stored code the list no longer has still shows, as the code. */
export function useCountryName(): (code: string) => string {
  const countries = useCountryOptions()
  const names = new Map(countries.map((c) => [c.value, c.label]))
  return (code) => names.get(code) ?? code
}
