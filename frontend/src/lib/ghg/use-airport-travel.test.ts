// @vitest-environment jsdom
import { act, renderHook, waitFor } from '@testing-library/react'
import { useForm } from 'react-hook-form'

import { loadAirports } from './airports'
import type { EngineContext, FormConfig, Values } from './form-engine'
import { useAirportTravel } from './use-airport-travel'

const config: FormConfig = {
  fields: [
    { id: 'origin_airport', type: 'airport_autocomplete' },
    { id: 'destination_airport', type: 'airport_autocomplete' },
    { id: 'travel', type: 'number', visibility: { resolver: 'isEditingHistoricalEntry' } },
  ],
  emissionFactors: {},
}

function setup(defaultValues: Values, form: FormConfig = config) {
  const context: EngineContext = { defaultValues }
  return renderHook(() => {
    const methods = useForm<Values>({ defaultValues })
    useAirportTravel(methods, form, 2026, context)
    return methods
  })
}

const settle = () => act(() => new Promise((resolve) => setTimeout(resolve, 50)))

beforeAll(async () => {
  await loadAirports()
}, 30_000)

describe('useAirportTravel', () => {
  it('sets travel once both airports hold IATA codes', async () => {
    const { result } = setup({})
    act(() => result.current.setValue('origin_airport', 'DEL'))
    await settle()
    expect(result.current.getValues('travel')).toBeUndefined()

    act(() => result.current.setValue('destination_airport', 'LHR'))
    await waitFor(() => expect(result.current.getValues('travel')).toBe('6732'))
    expect(result.current.getFieldState('travel').isDirty).toBe(true)
  })

  it('leaves travel alone for codes that are not IATA or not in the list', async () => {
    const { result } = setup({ travel: '10' })
    act(() => {
      result.current.setValue('origin_airport', 'VIDP')
      result.current.setValue('destination_airport', 'LHR')
    })
    await settle()
    expect(result.current.getValues('travel')).toBe('10')
    act(() => result.current.setValue('origin_airport', 'ZZZ'))
    await settle()
    expect(result.current.getValues('travel')).toBe('10')
  })

  it('recalculates travel when an entry with airports opens', async () => {
    const { result } = setup({ origin_airport: 'BOM', destination_airport: 'DEL', travel: 5 })
    await waitFor(() => expect(result.current.getValues('travel')).toBe('1137'))
  })

  it('does nothing while the origin field is hidden or the form has no airports', async () => {
    const hidden: FormConfig = {
      ...config,
      fields: config.fields.map((f) =>
        f.id === 'origin_airport'
          ? {
              ...f,
              visibility: { conditions: [{ field: 'mode', operator: 'equals', value: 'air' }] },
            }
          : f,
      ),
    }
    const { result } = setup({ origin_airport: 'BOM', destination_airport: 'DEL' }, hidden)
    await settle()
    expect(result.current.getValues('travel')).toBeUndefined()

    const single = setup(
      { origin_airport: 'BOM', destination_airport: 'DEL' },
      { ...config, fields: config.fields.filter((f) => f.id !== 'destination_airport') },
    )
    await settle()
    expect(single.result.current.getValues('travel')).toBeUndefined()
  })
})
