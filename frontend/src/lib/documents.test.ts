import { describe, expect, it } from 'vitest'

import { emissionOf, monthsOf } from './documents'

describe('monthsOf', () => {
  it('lists every month the period touches, over a year end', () => {
    expect(monthsOf('2025-12-14', '2026-02-13')).toEqual([
      { year: 2025, month: 12 },
      { year: 2026, month: 1 },
      { year: 2026, month: 2 },
    ])
  })

  it('lists none for a missing, reversed or overlong period', () => {
    expect(monthsOf('', '2026-02-13')).toEqual([])
    expect(monthsOf('2026-03-01', '2026-02-13')).toEqual([])
    expect(monthsOf('2020-01-01', '2026-02-13')).toEqual([])
  })
})

describe('emissionOf', () => {
  it('adds the entries a proposal would save', () => {
    expect(emissionOf({ entries: [{ emission: '0.25' }, { emission: '0.5' }] })).toBe(0.75)
    expect(emissionOf(null)).toBeNull()
  })
})
