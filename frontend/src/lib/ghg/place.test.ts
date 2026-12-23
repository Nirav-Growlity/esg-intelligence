import { resolveFilters } from '@/lib/dashboard/filters'

import { pageScope, type Place, summaryLinkSearch } from './place'

const NOW = new Date('2026-12-16T06:30:00Z')

describe('pageScope', () => {
  it('finds the scope of a question, a category and a scope summary, and none for the site', () => {
    expect(pageScope({ kind: 'question', step: { code: 'Q19' } })).toBe('2')
    expect(pageScope({ kind: 'question', step: { code: 'C4' } })).toBe('3-ghg')
    expect(pageScope({ kind: 'scope', scope: '3' })).toBe('3')
    expect(pageScope({ kind: 'energy' })).toBeNull()
    expect(pageScope({ kind: 'site' })).toBeNull()
  })
})

describe('summaryLinkSearch', () => {
  const place: Place = {
    siteId: 's1',
    page: { kind: 'question', step: { code: 'Q1' } },
    month: 5,
    year: 2025,
  }

  it('opens the entry month’s calendar year from an entry page', () => {
    expect(summaryLinkSearch(place, NOW)).toEqual({ year: 2025, entryMonth: 5, entryYear: 2025 })
  })

  it('keeps the period on show from another summary', () => {
    const filters = resolveFilters({ year: '2024-25' }, NOW)
    expect(summaryLinkSearch({ ...place, page: { kind: 'site' }, filters }, NOW)).toEqual({
      year: '2024-25',
      entryMonth: 5,
      entryYear: 2025,
    })
  })
})
