import { describe, expect, it } from 'vitest'

import { dashboardSearch, openPlace } from './place'

const SITE = '0192f0c1-7b1a-7c3d-9e2f-5a6b7c8d9e0f'

describe('openPlace', () => {
  it('names the page, its site and its month', () => {
    expect(
      openPlace(`/ghg-emission/${SITE}/scope-2/purchased-electricity`, { month: 4, year: 2025 }),
    ).toEqual({ page: 'entries-q4', siteId: SITE, start: '2025-04', end: '2025-04' })
  })

  it('names a GHG Protocol category', () => {
    expect(
      openPlace(`/ghg-emission/${SITE}/scope-3/business-travel/distance-based`, {
        month: '12',
        year: '2025',
      }),
    ).toMatchObject({ page: 'entries-c6', start: '2025-12', end: '2025-12' })
  })

  it("reads the dashboard's period: a year, a financial year or a timeframe", () => {
    const at = '/ghg-emission/dashboard/allsites'
    expect(openPlace(at, { year: 2025 })).toEqual({
      page: 'dashboard',
      start: '2025-01',
      end: '2025-12',
    })
    expect(openPlace(at, { year: '2024-25' })).toMatchObject({ start: '2024-04', end: '2025-03' })
    expect(openPlace(at, { fromYear: 2025, fromMonth: 2, toYear: 2025, toMonth: 6 })).toMatchObject(
      { start: '2025-02', end: '2025-06' },
    )
    expect(openPlace(`/ghg-emission/dashboard/${SITE}`, { year: 2025 })).toMatchObject({
      siteId: SITE,
    })
  })

  it("reads the Measure page's month, in a financial year too", () => {
    expect(openPlace('/sites', { month: '4', year: '2025' })).toEqual({
      page: 'sites',
      start: '2025-04',
      end: '2025-04',
    })
    expect(openPlace('/sites', { month: '2', year: '2024-25' })).toMatchObject({
      start: '2025-02',
      end: '2025-02',
    })
  })

  it('says which settings are open over a page', () => {
    expect(openPlace('/sites', { month: '4', year: '2025' }, 'operational-data')).toEqual({
      page: 'settings-operational-data',
    })
  })

  it('names other pages without a period', () => {
    expect(openPlace('/intensity-metrics', {})).toEqual({ page: 'intensity' })
    expect(openPlace('/approval/pending-review', {})).toEqual({ page: 'approvals' })
    expect(openPlace('/ghg-emission/report', {})).toEqual({ page: 'report' })
    expect(openPlace(`/ghg-emission/${SITE}/energy`, { month: 4, year: 2025 })).toMatchObject({
      page: 'energy',
      siteId: SITE,
    })
    expect(openPlace('/somewhere', {})).toEqual({ page: '' })
  })
})

describe('dashboardSearch', () => {
  it('opens the dashboard on the period a result covers', () => {
    expect(dashboardSearch('2025-01', '2025-12')).toEqual({ year: 2025 })
    expect(dashboardSearch('2024-04', '2025-03')).toEqual({ year: '2024-25' })
    expect(dashboardSearch('2025-02', '2025-06')).toEqual({
      fromYear: 2025,
      fromMonth: 2,
      toYear: 2025,
      toMonth: 6,
    })
    expect(dashboardSearch(null, null)).toEqual({})
  })
})
