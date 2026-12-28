import { describe, expect, it } from 'vitest'

import type { Values } from '@/lib/ghg/form-engine'

import { addUp, tooFar } from './add-up'
import type { BuiltRow } from './rows'

const always = () => true
const rowsOf = (...values: Values[]): BuiltRow[] =>
  values.map((v, n) => ({ rows: [n + 2], values: v }))
const fuel = (consumption: unknown, over: Values = {}): Values => ({
  site: 'pune',
  year: '2025',
  month: '4',
  type: 'diesel',
  unit: 'litres',
  consumption,
  remark: null,
  ...over,
})

describe('adding rows up', () => {
  it('makes one entry per month, site and answer, exact to the last digit', () => {
    const rows = rowsOf(
      fuel(0.1),
      fuel(5, { month: '5' }),
      fuel(0.2),
      fuel(1200.05),
      fuel(7, { site: 'goa' }),
      fuel(2, { month: '5' }),
    )
    expect(addUp(rows, 'Q1', always)).toEqual([
      { rows: [2, 4, 5], values: fuel(1200.35) },
      { rows: [3, 7], values: fuel(7, { month: '5' }) },
      { rows: [6], values: fuel(7, { site: 'goa' }) },
    ])
  })

  it('adds the smallest amounts too', () => {
    const [{ values }] = addUp(rowsOf(fuel(1e-7), fuel(2.5e-7), fuel(3)), 'Q1', always)
    expect(values.consumption).toBe(3.00000035)
  })

  it('keeps a remark only when all the rows have it', () => {
    const [same] = addUp(
      rowsOf(fuel(1, { remark: 'Boiler' }), fuel(2, { remark: 'Boiler' })),
      'Q1',
      always,
    )
    expect(same.values).toMatchObject({ consumption: 3, remark: 'Boiler' })
    const [other] = addUp(
      rowsOf(fuel(1, { remark: 'Boiler' }), fuel(2, { remark: 'DG set' })),
      'Q1',
      always,
    )
    expect(other.values).toMatchObject({ consumption: 3, remark: null })
  })

  it('leaves out of the sum what the form refuses, credits and what is no number', () => {
    const rows = rowsOf(fuel(1), fuel(-3), fuel('12 lbs'), fuel(null), fuel(2), fuel(999))
    const fits = ({ consumption }: Values) => typeof consumption === 'number' && consumption !== 999
    expect(addUp(rows, 'Q1', fits).map((row) => [row.rows, row.values.consumption])).toEqual([
      [[2, 6], 3],
      [[3], -3],
      [[4], '12 lbs'],
      [[5], null],
      [[7], 999],
    ])
  })

  it('adds up one of two amounts that are multiplied, the one that leaves fewer rows', () => {
    const trip = (no_of_tonne: number, travel: number) => ({
      type: 'hgv',
      unit: 'tonne.km',
      no_of_tonne,
      travel,
    })
    const byRoute = addUp(rowsOf(trip(2.5, 400), trip(3, 400), trip(1.2, 90)), 'Q13', always)
    expect(byRoute.map(({ values: v }) => [v.no_of_tonne, v.travel])).toEqual([
      [5.5, 400],
      [1.2, 90],
    ])
    const byLoad = addUp(rowsOf(trip(9, 100), trip(9, 250), trip(9, 30)), 'Q13', always)
    expect(byLoad.map(({ values: v }) => [v.no_of_tonne, v.travel])).toEqual([[9, 380]])
    const stays = addUp(
      rowsOf({ no_of_rooms: 2, no_of_nights: 3 }, { no_of_rooms: 1, no_of_nights: 3 }),
      'Q14',
      always,
    )
    expect(stays.map((row) => row.values)).toEqual([{ no_of_rooms: 3, no_of_nights: 3 }])
  })

  it('never adds up the passengers of a car, whose distance counts once', () => {
    const drive = (consumption: number, no_of_passenger: number) => ({
      type: 'car',
      unit: 'km',
      consumption,
      no_of_passenger,
    })
    expect(addUp(rowsOf(drive(10, 1), drive(10, 2)), 'Q16', always)).toHaveLength(2)
    expect(addUp(rowsOf(drive(10, 2), drive(30, 2)), 'Q16', always)[0].values).toMatchObject({
      consumption: 40,
      no_of_passenger: 2,
    })
    const ride = (travel: number, no_of_passenger: number) => ({
      type: 'train',
      unit: 'passenger_km',
      travel,
      no_of_passenger,
    })
    expect(addUp(rowsOf(ride(500, 1), ride(500, 2)), 'Q12', always)[0].values).toMatchObject({
      travel: 500,
      no_of_passenger: 3,
    })
  })

  it('makes as many entries as the form’s own limits need', () => {
    const rows = rowsOf(fuel(400), fuel(500), fuel(300), fuel(100))
    const fits = ({ consumption }: Values) => Number(consumption) <= 1000
    expect(addUp(rows, 'Q1', fits).map((row) => [row.rows, row.values.consumption])).toEqual([
      [[2, 3], 900],
      [[4, 5], 400],
    ])
  })

  it('keeps one entry per row for a category', () => {
    const rows = rowsOf(fuel(1), fuel(2))
    expect(addUp(rows, 'C1', always)).toEqual(rows)
  })
})

it('takes a freight distance no single trip can have for a total', () => {
  expect(tooFar('Q13', { travel: 25_001, unit: 'tonne.km' })).toBe(true)
  expect(tooFar('Q18', { travel: 25_000, unit: 'tonne_km' })).toBe(false)
  expect(tooFar('Q18', { travel: 16_000, unit: 'miles' })).toBe(true)
  expect(tooFar('Q12', { travel: 90_000 })).toBe(false)
  expect(tooFar('Q13', { travel: null })).toBe(false)
})
