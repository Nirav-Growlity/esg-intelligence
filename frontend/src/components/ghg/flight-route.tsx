import { useQuery } from '@tanstack/react-query'
import { RotateCcw } from 'lucide-react'
import { useState } from 'react'
import { useTranslations } from 'use-intl'

import { AirportCombobox } from '@/components/ghg/airport-combobox'
import { Button } from '@/components/ui/button'
import { Field, FieldLabel, FieldLegend, FieldSet } from '@/components/ui/field'
import { distanceKm } from '@/lib/ghg/airports'

/** The "Flight Route Calculator" widget on an entry saved without airports
 * (AirportSelector.tsx): each pick hands both codes to the form, which fills `travel`; the
 * distance shows in km and miles, the miles for display only. */
export function FlightRoute({
  label,
  onRoute,
}: {
  label: string
  onRoute: (origin: string | null, destination: string | null) => void
}) {
  const t = useTranslations('ghg.airports')
  const [origin, setOrigin] = useState<string | null>(null)
  const [destination, setDestination] = useState<string | null>(null)
  const distance = useQuery({
    queryKey: ['airports', 'distance', origin, destination],
    queryFn: () => distanceKm(origin ?? '', destination ?? ''),
    enabled: Boolean(origin && destination),
    staleTime: Infinity,
  })
  const km = origin && destination ? distance.data : null

  return (
    <FieldSet className="col-span-full gap-2">
      <FieldLegend variant="label" className="mb-0">
        {label}
      </FieldLegend>
      <div className="grid gap-3 rounded-xl border p-3">
        <div className="grid gap-x-4 gap-y-4 sm:grid-cols-2">
          <Field>
            <FieldLabel htmlFor="route-origin">{t('origin')}</FieldLabel>
            <AirportCombobox
              id="route-origin"
              value={origin ?? ''}
              onChange={(code) => {
                setOrigin(code)
                onRoute(code, destination)
              }}
            />
          </Field>
          <Field>
            <FieldLabel htmlFor="route-destination">{t('destination')}</FieldLabel>
            <AirportCombobox
              id="route-destination"
              value={destination ?? ''}
              onChange={(code) => {
                setDestination(code)
                onRoute(origin, code)
              }}
            />
          </Field>
        </div>
        <div className="flex flex-wrap items-center justify-end gap-3">
          {km !== null && km !== undefined && (
            <output aria-live="polite" className="mr-auto text-sm text-muted-foreground">
              {t('distance', {
                origin: origin ?? '',
                destination: destination ?? '',
                km: Math.round(km),
                miles: Math.round(km * 0.621371),
              })}
            </output>
          )}
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => {
              setOrigin(null)
              setDestination(null)
              onRoute(null, null)
            }}
          >
            <RotateCcw data-icon="inline-start" />
            {t('reset')}
          </Button>
        </div>
      </div>
    </FieldSet>
  )
}
