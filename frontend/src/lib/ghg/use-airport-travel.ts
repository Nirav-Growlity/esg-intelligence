import { useEffect, useRef } from 'react'
import { type UseFormReturn, useWatch } from 'react-hook-form'

import { roundedDistance } from './airports'
import {
  type EngineContext,
  type FormConfig,
  hasAirportFields,
  isVisible,
  type Values,
} from './form-engine'

const IATA = /^[A-Z]{3}$/i

export const isIata = (code: unknown): code is string => typeof code === 'string' && IATA.test(code)

/** FormEngine.tsx:169-234: once both airports hold IATA codes and the origin field shows,
 * `travel` becomes their rounded distance as text. The last pair is remembered from the first
 * calculation only, so an entry opened with airports gets its distance recalculated. */
export function useAirportTravel(
  form: UseFormReturn<Values>,
  config: FormConfig,
  year: number,
  context: EngineContext,
): void {
  const origin: unknown = useWatch({ control: form.control, name: 'origin_airport' })
  const destination: unknown = useWatch({ control: form.control, name: 'destination_airport' })
  const previous = useRef<{ origin?: unknown; destination?: unknown }>({})

  useEffect(() => {
    if (!hasAirportFields(config)) return
    const originField = config.fields.find((f) => f.id === 'origin_airport')
    if (!originField || !isVisible(config, originField, form.getValues(), year, context)) return
    if (previous.current.origin === origin && previous.current.destination === destination) return
    if (!isIata(origin) || !isIata(destination)) return
    let live = true
    void roundedDistance(origin, destination).then((km) => {
      if (!live) return
      previous.current = { origin, destination }
      if (km !== null) form.setValue('travel', String(km), { shouldDirty: true })
    })
    return () => {
      live = false
    }
  }, [origin, destination, config, year, context, form])
}
