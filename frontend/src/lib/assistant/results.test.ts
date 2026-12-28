import { describe, expect, it } from 'vitest'

import type { EmissionsResult } from '@/api/generated/model'

import { amount, columnsOf, headline, methodsIn, percentOf, rowsOf, stacks } from './results'

const row = (key: string, values: Record<string, string>) => ({ key, label: '', values })

const BOTH = {
  scope1: '1',
  scope2: '2',
  scope3Defra: '3',
  scope3Protocol: '40',
  totalDefra: '6',
  totalProtocol: '43',
}

const result = (over: Partial<EmissionsResult>): EmissionsResult => ({
  groupBy: 'month',
  start: '2025-01',
  end: '2025-02',
  sites: [],
  siteCount: 2,
  approvedOnly: false,
  measures: Object.keys(BOTH),
  rows: [row('2025-01', BOTH), row('2025-02', { ...BOTH, avoided: '9' })],
  total: row('', { ...BOTH, avoided: '9' }),
  at: '2026-12-24T09:00:00Z',
  ...over,
})

describe('the two Scope 3 methods', () => {
  it('never stand in one view', () => {
    const both = result({})
    expect(methodsIn(both)).toEqual(['defra', 'ghg_protocol'])
    expect(columnsOf(both, 'defra')).toEqual([
      'scope1',
      'scope2',
      'scope3Defra',
      'totalDefra',
      'avoided',
    ])
    expect(columnsOf(both, 'ghg_protocol')).toEqual([
      'scope1',
      'scope2',
      'scope3Protocol',
      'totalProtocol',
      'avoided',
    ])
  })

  it('share Scopes 1 and 2 when emissions are listed by category', () => {
    const byCategory = result({
      groupBy: 'category',
      rows: [
        row('C1', { emission: '40' }),
        row('Q8', { emission: '3' }),
        row('Q4', { emission: '2' }),
      ],
    })
    expect(columnsOf(byCategory, 'defra')).toEqual(['emission'])
    expect(rowsOf(byCategory, 'defra').map((r) => r.key)).toEqual(['Q8', 'Q4'])
    expect(rowsOf(byCategory, 'ghg_protocol').map((r) => r.key)).toEqual(['C1', 'Q4'])
  })

  it('rank the sites each in its own order', () => {
    const sites = result({
      groupBy: 'site',
      rows: [row('a', BOTH), row('b', { ...BOTH, totalDefra: '5', totalProtocol: '90' })],
    })
    expect(rowsOf(sites, 'defra').map(({ key }) => key)).toEqual(['a', 'b'])
    expect(rowsOf(sites, 'ghg_protocol').map(({ key }) => key)).toEqual(['b', 'a'])
  })

  it('leave no choice to an organization on one', () => {
    const { scope1, scope2, scope3Protocol, totalProtocol } = BOTH
    const total = row('', { scope1, scope2, scope3Protocol, totalProtocol })
    expect(methodsIn(result({ total }))).toEqual(['ghg_protocol'])
  })
})

it('measures bars by the total, or by the category’s own figure', () => {
  expect(headline(result({}), 'ghg_protocol')).toBe('totalProtocol')
  expect(headline(result({ groupBy: 'category' }), 'defra')).toBe('emission')
})

it('stacks the scopes of the method on show', () => {
  expect(stacks(result({}), 'ghg_protocol')).toEqual({
    scope1: [1, 1],
    scope2: [2, 2],
    scope3: [40, 40],
  })
})

describe('figures', () => {
  it('read as the answer writes them', () => {
    expect(amount('1234.505', 'en')).toBe('1,234.51')
    expect(amount('1234.5', 'de')).toBe('1.234,50')
    expect(amount('0.0034', 'en')).toBe('0.0034')
    expect(amount('0', 'en')).toBe('0.00')
  })

  it('keep every digit of a large one', () => {
    expect(amount('12345678901234567.89', 'en')).toBe('12,345,678,901,234,567.89')
  })

  it('say how much a figure changed, and nothing from zero', () => {
    const compared = { ...row('', { scope1: '110' }), percent: { scope1: '10.00', scope2: null } }
    expect(percentOf(compared, 'scope1', 'en')).toBe('+10.0%')
    expect(percentOf(compared, 'scope2', 'en')).toBeNull()
    expect(percentOf(row('', { scope1: '1' }), 'scope1', 'en')).toBeNull()
  })
})
