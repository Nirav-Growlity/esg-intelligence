import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslations } from 'use-intl'

import {
  Combobox,
  ComboboxContent,
  ComboboxEmpty,
  ComboboxInput,
  ComboboxItem,
  ComboboxList,
} from '@/components/ui/combobox'
import { useFieldErrorId } from '@/components/ui/field'
import { useCountryName } from '@/lib/geo'
import { type Airport, findAirport, searchAirports } from '@/lib/ghg/airports'
import { useDebounced } from '@/lib/use-debounced'
import { cn } from '@/lib/utils'

const FOREVER = { staleTime: Infinity, gcTime: Infinity }

/** An airport picked by name or IATA code (AirportAutocomplete.tsx): suggestions from 2
 * characters, 300 ms after typing stops; the value is the IATA code. A code the list lacks
 * shows as the code. */
export function AirportCombobox({
  id,
  value,
  onChange,
  placeholder,
  disabled,
  invalid,
  className,
}: {
  id?: string
  value: string
  onChange: (code: string | null) => void
  placeholder?: string
  disabled?: boolean
  invalid?: boolean
  className?: string
}) {
  const t = useTranslations('ghg.airports')
  const errorId = useFieldErrorId()
  const countryName = useCountryName()
  const [query, setQuery] = useState('')
  const settled = useDebounced(query, 300)
  const search = useQuery({
    queryKey: ['airports', 'search', settled],
    queryFn: () => searchAirports(settled),
    enabled: settled.length >= 2 && !disabled,
    placeholderData: keepPreviousData,
    ...FOREVER,
  })
  const lookup = useQuery({
    queryKey: ['airports', 'code', value],
    queryFn: () => findAirport(value),
    enabled: value !== '',
    ...FOREVER,
  })
  const selected: Airport | null = value
    ? (lookup.data ?? { code: value, name: '', countryCode: '' })
    : null
  const items = query.length >= 2 && search.data ? search.data : []
  const searched = query.length >= 2 && query === settled && search.isSuccess

  const label = (airport: Airport) =>
    airport.name
      ? `${airport.code} - ${airport.name}, ${countryName(airport.countryCode)}`
      : airport.code

  return (
    <Combobox<Airport>
      items={items}
      filter={null}
      value={selected}
      onValueChange={(next) => onChange(next?.code ?? null)}
      onInputValueChange={(text, details) =>
        setQuery(details.reason === 'input-change' ? text : '')
      }
      itemToStringLabel={label}
      isItemEqualToValue={(a, b) => a.code === b.code}
      disabled={disabled}
    >
      <ComboboxInput
        id={id}
        placeholder={placeholder ?? t('search')}
        disabled={disabled}
        showClear={selected !== null && !disabled}
        aria-invalid={invalid || undefined}
        aria-describedby={invalid ? errorId : undefined}
        className={cn('w-full', className)}
      />
      <ComboboxContent className={cn(!searched && 'data-empty:hidden')}>
        <ComboboxEmpty>{t('noResults')}</ComboboxEmpty>
        <ComboboxList>
          {(airport: Airport) => (
            <ComboboxItem key={airport.code} value={airport}>
              <span className="w-8 shrink-0 font-medium tabular-nums">{airport.code}</span>
              <span className="min-w-0 flex-1 truncate">{airport.name}</span>
              <span className="shrink-0 text-xs text-muted-foreground">
                {countryName(airport.countryCode)}
              </span>
            </ComboboxItem>
          )}
        </ComboboxList>
      </ComboboxContent>
    </Combobox>
  )
}
