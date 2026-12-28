import { describe, expect, it } from 'vitest'

import { type ReadTotals, repeatsOf } from './repeats'

const read = (id: string, byMonth: Record<string, number>, over: Partial<ReadTotals> = {}) => ({
  id,
  code: 'Q1',
  unit: 'litres',
  byMonth: new Map(Object.entries(byMonth)),
  ...over,
})
const found = (...reads: ReadTotals[]) => Object.fromEntries(repeatsOf(reads))

describe('reads that repeat others', () => {
  const months = { '2025-04': 120.5, '2025-05': 80, '2026-01': 99.5 }

  it('finds the later of two with the same months', () => {
    expect(found(read('a', months), read('b', months))).toEqual({ b: 'a' })
    expect(found(read('part', { '2025-05': 80 }), read('all', months))).toEqual({ part: 'all' })
    expect(found(read('a', months), read('b', { ...months, '2025-05': 81 }))).toEqual({})
  })

  it('finds a yearly total, by the calendar or from April to March', () => {
    expect(found(read('year', { '2025-04': 300 }), read('months', months))).toEqual({
      year: 'months',
    })
    expect(
      found(
        read('months', { '2025-01': 10, '2025-04': 20, '2025-12': 30 }),
        read('years', { '2025-04': 60 }),
      ),
    ).toEqual({ years: 'months' })
    // Over a year of its own.
    expect(
      found(
        read('months', { '2024-11': 10, '2025-04': 20, '2025-10': 30 }),
        read('whole', { '2025-04': 60 }),
      ),
    ).toEqual({ whole: 'months' })
  })

  it('takes two months that hold as much for two months', () => {
    expect(found(read('april', { '2025-04': 100 }), read('may', { '2025-05': 100 }))).toEqual({})
  })

  it('compares reads of one entry type and unit only', () => {
    expect(
      found(
        read('a', months),
        read('b', months, { code: 'Q2' }),
        read('c', months, { unit: 'kg' }),
        read('d', { '2025-04': 0 }),
        read('e', {}),
      ),
    ).toEqual({})
  })

  it('finds the sum of the others', () => {
    expect(
      found(
        read('pune', { '2025-04': 10, '2025-05': 15 }),
        read('delhi', { '2025-04': 5, '2025-05': 7 }),
        read('goa', { '2025-04': 1, '2025-05': 2 }),
        read('all', { '2025-04': 16, '2025-05': 24 }),
      ),
    ).toEqual({ all: '' })
    // And of two of them, with another table after it.
    expect(
      found(
        read('pune', { '2025-04': 1200.5 }),
        read('delhi', { '2025-04': 217.93 }),
        read('north', { '2025-04': 1418.43 }),
        read('goa', { '2025-04': 77 }),
      ),
    ).toEqual({ north: '' })
    // By chance.
    expect(
      found(
        read('a', { '2025-04': 10 }),
        read('b', { '2025-04': 20 }),
        read('c', { '2025-04': 30 }),
      ),
    ).toEqual({})
  })

  it('names the first of three, and counts none of them twice in a sum', () => {
    expect(
      found(
        read('a', months),
        read('b', months),
        read('c', months),
        read('d', { '2025-04': 1.25 }),
        read('sum', { '2025-04': 121.75, '2025-05': 80, '2026-01': 99.5 }),
      ),
    ).toEqual({ b: 'a', c: 'a', sum: '' })
  })
})
