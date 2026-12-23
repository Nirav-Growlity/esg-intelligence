import type { ScopeSummary } from '@/api/generated/model'
import { withEmissionType } from '@/lib/dashboard/filters'

import {
  categoryShare,
  completion,
  inventoryCsv,
  monthlyValues,
  parseSummarySearch,
  previousRatio,
  scopeFromSlug,
  summaryAmount,
  summaryScopeSlug,
  summarySearch,
  summaryView,
  tableShare,
} from './summary'

// 16 December 2026 in Asia/Kolkata.
const NOW = new Date('2026-12-16T06:30:00Z')
const view = (search: Record<string, unknown>) => summaryView(parseSummarySearch(search), NOW)

describe('the summary address', () => {
  it('keeps the period on show apart from the month the entry pages return to', () => {
    const shown = view({ year: '2025-26', entryMonth: 3, entryYear: 2026 })
    expect(shown.filters).toMatchObject({
      yearType: 'FY',
      fromYear: 2025,
      fromMonth: 4,
      toYear: 2026,
      toMonth: 3,
    })
    expect(shown.entry).toEqual({ month: 3, year: 2026 })
    expect(shown.redirect).toBe(false)
  })

  it('reads an old link, whose month is the entry month, as the canonical address', () => {
    const shown = view({ year: 2025, month: 7 })
    expect(shown.filters).toMatchObject({ yearType: 'CY', fromYear: 2025 })
    expect(shown.entry).toEqual({ month: 7, year: 2025 })
    expect(shown.redirect).toBe(false)
    expect(summarySearch(shown.filters, shown.entry)).toEqual({
      year: 2025,
      entryMonth: 7,
      entryYear: 2025,
    })
  })

  it('opens the current year and month without a period', () => {
    const shown = view({})
    expect(shown.filters).toMatchObject({ yearType: 'CY', fromYear: 2026 })
    expect(shown.entry).toEqual({ month: 12, year: 2026 })
    expect(shown.redirect).toBe(true)
  })

  it('replaces a future entry month with the current one', () => {
    expect(view({ year: 2026, entryMonth: 5, entryYear: 2027 })).toMatchObject({
      entry: { month: 12, year: 2026 },
      redirect: true,
    })
  })

  it('never carries the dashboard’s baseline or chart views', () => {
    const shown = view({
      year: 2026,
      baselineYear: 2025,
      scope1ViewMode: 'breakdown',
      entryMonth: 1,
      entryYear: 2026,
    })
    expect(summarySearch(shown.filters, shown.entry)).toEqual({
      year: 2026,
      entryMonth: 1,
      entryYear: 2026,
    })
  })

  it('keeps the Scope 3 method picked on the site summary', () => {
    const { filters, entry } = view({ year: 2026, entryMonth: 1, entryYear: 2026 })
    const picked = withEmissionType(filters, 'ghg_protocol', 'both')
    expect(summarySearch(picked, entry)).toMatchObject({ emissionType: 'ghg_protocol' })
  })
})

describe('scope slugs', () => {
  it('names each scope as today’s summary addresses do', () => {
    expect(summaryScopeSlug('1')).toBe('scope-1')
    expect(summaryScopeSlug('3-ghg')).toBe('scope-3-ghg')
    expect(scopeFromSlug('scope-3-ghg')).toBe('3-ghg')
    expect(scopeFromSlug('Scope-2')).toBe('2')
    expect(scopeFromSlug('scope-4')).toBeNull()
  })
})

describe('figures', () => {
  it('shows two decimals, and six for an amount under 0.01', () => {
    expect(summaryAmount(1777.451, 'en')).toBe('1,777.45')
    expect(summaryAmount(0, 'en')).toBe('0.00')
    expect(summaryAmount(0.0012345, 'en')).toBe('0.001235')
    expect(summaryAmount(-4.5, 'en')).toBe('-4.50')
  })

  it('shows a category’s share with one decimal, and says when it is under 0.1 %', () => {
    expect(categoryShare(115.64, 222.67, 'en')).toBe('51.9%')
    expect(categoryShare(0.05, 100, 'en')).toBe('< 0.1%')
    expect(categoryShare(0, 0, 'en')).toBe('0.0%')
  })

  it('shows a table share with two decimals', () => {
    expect(tableShare(115.64, 222.67, 'en')).toBe('51.93%')
    expect(tableShare(5, 0, 'en')).toBe('0.00%')
  })

  it('completes in whole percents, never past 100 and never 100 while a question is open', () => {
    expect(completion({ answered: 2, total: 3 })).toBe(67)
    expect(completion({ answered: 3, total: 3 })).toBe(100)
    expect(completion({ answered: 299, total: 300 })).toBe(99)
    expect(completion({ answered: 0, total: 0 })).toBe(0)
  })
})

describe('monthlyValues', () => {
  it('follows the window across the year end, oldest month first', () => {
    const cells = (values: Record<number, string>) =>
      Array.from({ length: 12 }, (_, i) => values[i + 1] ?? '0')
    const summary = {
      window: { fromYear: 2025, fromMonth: 11, toYear: 2026, toMonth: 2 },
      years: [
        { year: 2025, total: cells({ 11: '3', 12: '4' }), monthly: { Q1: cells({ 12: '4' }) } },
        { year: 2026, total: cells({ 1: '5' }), monthly: { Q1: cells({ 1: '5' }) } },
      ],
    } as unknown as ScopeSummary
    expect(monthlyValues(summary)).toEqual([3, 4, 5, 0])
    expect(monthlyValues(summary, 'Q1')).toEqual([0, 4, 5, 0])
    expect(monthlyValues(summary, 'Q2')).toEqual([0, 0, 0, 0])
  })
})

describe('previousRatio', () => {
  it('compares the exact totals, also ones that show as 0.00', () => {
    expect(previousRatio(1284.33, 1420.5)).toBe(-0.096)
    expect(previousRatio(0.004, 0.003)).toBe(0.333)
    expect(previousRatio(0, 5)).toBe(-1)
  })

  it('has none after a period with nothing, and 0 for a change that rounds to it', () => {
    expect(previousRatio(5, 0)).toBeNull()
    expect(Object.is(previousRatio(99.99999, 100), 0)).toBe(true)
  })
})

describe('inventoryCsv', () => {
  it('writes today’s columns, with names quoted and amounts unrounded', () => {
    const csv = inventoryCsv(
      [
        { code: 'Q3', name: 'Fugitive Emissions', emission: '115.6412345', entryCount: 4 },
        { code: 'Q1', name: 'Fuel, "own" boilers', emission: '0', entryCount: 0 },
      ],
      222.67,
    )
    // Excel reads the names as UTF-8 only with the mark in front.
    expect(csv.split('\n')).toEqual([
      '\uFEFFCategory Code,Category Name,Emissions (tCO2e),Contribution %,Entries Count',
      'Q3,"Fugitive Emissions",115.6412345,51.93,4',
      'Q1,"Fuel, ""own"" boilers",0,0.00,0',
    ])
  })
})
