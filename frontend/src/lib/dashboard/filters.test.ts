import {
  apiParams,
  baselineOptions,
  clampYearMonth,
  currentFyStart,
  effectiveEmissionType,
  monthsBetween,
  needsRedirect,
  parseDashboardSearch,
  parseMonth,
  resolveFilters,
  switchYearType,
  timeframeBounds,
  toSearch,
  windowYears,
  withEmissionType,
  yearOptions,
  yearsBetween,
} from './filters'

// 16 December 2026 in Asia/Kolkata.
const NOW = new Date('2026-12-16T06:30:00Z')
const resolve = (search: Record<string, unknown>) =>
  resolveFilters(parseDashboardSearch(search), NOW)

describe('parseDashboardSearch', () => {
  it('reads both of today’s vocabularies into one', () => {
    expect(
      parseDashboardSearch({
        from_year: 2024,
        from_month: 'March',
        to_year: '2025',
        to_month: 2,
        reporting_year_type: 'custom',
      }),
    ).toEqual({
      fromYear: '2024',
      fromMonth: 'March',
      toYear: '2025',
      toMonth: '2',
      yearType: 'custom',
    })
  })

  it('prefers the camelCase name and drops what the dashboard does not read', () => {
    expect(parseDashboardSearch({ fromYear: 2023, from_year: 2020, print_mode: 'true' })).toEqual({
      fromYear: '2023',
    })
  })
})

describe('resolveFilters: period type (O1 rule 4)', () => {
  it('defaults to this calendar year', () => {
    expect(resolve({})).toMatchObject({
      yearType: 'CY',
      fromYear: 2026,
      fromMonth: 1,
      toYear: 2026,
      toMonth: 12,
    })
  })

  it('reads a calendar year', () => {
    expect(resolve({ year: 2024 })).toMatchObject({ yearType: 'CY', fromYear: 2024, toYear: 2024 })
  })

  it('reads a financial year from its label, April to March', () => {
    expect(resolve({ year: '2024-25' })).toMatchObject({
      yearType: 'FY',
      fromYear: 2024,
      fromMonth: 4,
      toYear: 2025,
      toMonth: 3,
    })
  })

  it('lets an explicit CY win over a financial label', () => {
    expect(resolve({ yearType: 'CY', year: '2024-25' })).toMatchObject({
      yearType: 'CY',
      fromYear: 2024,
    })
  })

  it('treats from-dates, CUSTOM and TIMEFRAME as a timeframe', () => {
    expect(resolve({ fromYear: 2025 }).yearType).toBe('TIMEFRAME')
    expect(resolve({ yearType: 'custom', year: 2025 }).yearType).toBe('TIMEFRAME')
    expect(resolve({ yearType: 'TIMEFRAME' }).yearType).toBe('TIMEFRAME')
  })
})

describe('resolveFilters: future and invalid years (O1 rules 5-6, Asia/Kolkata)', () => {
  it('sends a future calendar year back to this one', () => {
    expect(resolve({ year: 2027 }).fromYear).toBe(2026)
  })

  it('sends a future financial year back to the current one', () => {
    expect(resolve({ year: '2027-28' })).toMatchObject({ yearType: 'FY', fromYear: 2026 })
  })

  it('sends a year that does not parse or is out of range to this one', () => {
    expect(resolve({ year: 'abc' }).fromYear).toBe(2026)
    expect(resolve({ year: 1800 }).fromYear).toBe(2026)
  })

  it('uses the Kolkata clock at the year boundary', () => {
    // 31 Dec 2026 20:00 UTC is already 1 Jan 2027 in Kolkata.
    const newYear = new Date('2026-12-31T20:00:00Z')
    expect(resolveFilters({ year: 2027 }, newYear).fromYear).toBe(2027)
    // 31 Mar 2027 20:00 UTC is 1 Apr 2027 in Kolkata: FY 2027-28 has begun.
    expect(currentFyStart(new Date('2027-03-31T20:00:00Z'))).toBe(2027)
    expect(currentFyStart(new Date('2027-03-31T17:00:00Z'))).toBe(2026)
  })
})

describe('resolveFilters: timeframe (O1 rules 6-8)', () => {
  it('reads months as numbers or English names', () => {
    expect(
      resolve({ fromYear: 2025, fromMonth: 'March', toYear: 2025, toMonth: 11 }),
    ).toMatchObject({ fromYear: 2025, fromMonth: 3, toYear: 2025, toMonth: 11 })
  })

  it('falls back to January and December for a month it cannot read', () => {
    expect(resolve({ fromYear: 2025, fromMonth: 'Smarch', toMonth: 13 })).toMatchObject({
      fromMonth: 1,
      toYear: 2025,
      toMonth: 12,
    })
  })

  it('collapses a start after the end to the end month', () => {
    expect(resolve({ fromYear: 2025, fromMonth: 9, toYear: 2025, toMonth: 3 })).toMatchObject({
      fromYear: 2025,
      fromMonth: 3,
      toYear: 2025,
      toMonth: 3,
    })
    expect(resolve({ fromYear: 2026, fromMonth: 1, toYear: 2024, toMonth: 6 })).toMatchObject({
      fromYear: 2024,
      fromMonth: 6,
    })
  })

  it('never compares a timeframe with a baseline', () => {
    expect(resolve({ fromYear: 2025, baselineYear: 2023 }).baselineYear).toBeNull()
  })
})

describe('resolveFilters: baseline, method and views', () => {
  it('keeps a baseline year for CY and FY', () => {
    expect(resolve({ year: 2025, baselineYear: 2023 }).baselineYear).toBe(2023)
    expect(resolve({ year: '2025-26', baselineYear: 'none' }).baselineYear).toBeNull()
  })

  it('honours only an explicit ghg_protocol emission type', () => {
    expect(resolve({ emissionType: 'ghg_protocol' }).emissionType).toBe('ghg_protocol')
    expect(resolve({ emissionType: 'defra' }).emissionType).toBeNull()
  })

  it('reads view modes, including the names today’s links carry', () => {
    expect(resolve({ scope1ViewMode: 'Mobile Combustion', scope2ViewMode: 'Q19' })).toMatchObject({
      scope1: 'Q2',
      scope2: 'Q19',
    })
    expect(resolve({ scope1ViewMode: 'Q19' }).scope1).toBe('total')
  })
})

describe('toSearch and needsRedirect', () => {
  it('writes the URL as today’s page does', () => {
    expect(toSearch(resolve({ year: 2025, baselineYear: 2022 }))).toEqual({
      year: 2025,
      baselineYear: 2022,
    })
    expect(toSearch(resolve({ year: '2025-26' }))).toEqual({ year: '2025-26' })
    expect(toSearch(resolve({ from_year: 2025, from_month: 2, to_year: 2025 }))).toEqual({
      fromYear: 2025,
      fromMonth: 2,
      toYear: 2025,
      toMonth: 12,
    })
  })

  it('keeps non-default views and method', () => {
    expect(
      toSearch(resolve({ year: 2025, emissionType: 'ghg_protocol', scope2ViewMode: 'breakdown' })),
    ).toEqual({ year: 2025, emissionType: 'ghg_protocol', scope2ViewMode: 'breakdown' })
  })

  it('redirects an empty, future or collapsed URL, and leaves a canonical one alone', () => {
    const check = (raw: Record<string, unknown>) => {
      const search = parseDashboardSearch(raw)
      return needsRedirect(search, resolveFilters(search, NOW))
    }
    expect(check({})).toBe(true)
    expect(check({ year: 2030 })).toBe(true)
    expect(check({ fromYear: 2025, fromMonth: 9, toYear: 2025, toMonth: 3 })).toBe(true)
    expect(check({ year: 2025 })).toBe(false)
    expect(check({ year: '2025' })).toBe(false)
    expect(check({ year: '2025-26', baselineYear: 2023 })).toBe(false)
    expect(check({ fromYear: 2025, fromMonth: 2, toYear: 2025, toMonth: 5 })).toBe(false)
  })
})

describe('switchYearType (O3 rule 5)', () => {
  const cy = resolve({ year: 2025, baselineYear: 2023 })

  it('resets CY to January-December and FY to April-March of the from-year', () => {
    expect(switchYearType(cy, 'FY', NOW)).toMatchObject({
      fromYear: 2025,
      fromMonth: 4,
      toYear: 2026,
      toMonth: 3,
      baselineYear: 2023,
    })
    expect(switchYearType(resolve({ year: '2024-25' }), 'CY', NOW)).toMatchObject({
      fromYear: 2024,
      fromMonth: 1,
      toYear: 2024,
      toMonth: 12,
    })
  })

  it('starts a timeframe in January, ending this month in the current year, and clears the baseline', () => {
    expect(switchYearType(cy, 'TIMEFRAME', NOW)).toMatchObject({
      fromMonth: 1,
      toYear: 2025,
      toMonth: 12,
      baselineYear: null,
    })
    expect(switchYearType(resolve({ year: 2026 }), 'TIMEFRAME', NOW)).toMatchObject({
      toYear: 2026,
      toMonth: 12,
    })
    const june = new Date('2026-06-10T06:00:00Z')
    expect(switchYearType(resolveFilters({ year: 2026 }, june), 'TIMEFRAME', june).toMonth).toBe(6)
  })
})

describe('pickers', () => {
  it('offers this year and the nine before, FY from the current financial year', () => {
    const cy = yearOptions('CY', NOW)
    expect(cy).toHaveLength(10)
    expect(cy[0]).toEqual({ value: '2026', label: '2026' })
    expect(cy[9].value).toBe('2017')
    const feb = new Date('2027-02-10T06:00:00Z')
    expect(yearOptions('FY', feb)[0]).toEqual({ value: '2026', label: '2026-27' })
  })

  it('labels FY baselines as financial years', () => {
    expect(baselineOptions('FY', NOW)[1]).toEqual({ value: '2025', label: '2025-26' })
    expect(baselineOptions('CY', NOW)[1]).toEqual({ value: '2025', label: '2025' })
  })

  it('bounds From by To and this month, and To by From and this month', () => {
    const filters = resolve({ fromYear: 2025, fromMonth: 3, toYear: 2026, toMonth: 2 })
    const bounds = timeframeBounds(filters, NOW)
    expect(bounds.from.max).toEqual({ year: 2026, month: 2 })
    expect(bounds.to).toEqual({ min: { year: 2025, month: 3 }, max: { year: 2026, month: 12 } })
    expect(monthsBetween(2026, bounds.from.min, bounds.from.max)).toEqual([1, 2])
    expect(monthsBetween(2025, bounds.to.min, bounds.to.max)).toEqual([
      3, 4, 5, 6, 7, 8, 9, 10, 11, 12,
    ])
    expect(yearsBetween(bounds.to.min, bounds.to.max, { year: 2026, month: 2 })).toEqual([
      2026, 2025,
    ])
  })

  it('moves a month outside the bounds to the nearest one', () => {
    const min = { year: 2025, month: 3 }
    const max = { year: 2026, month: 2 }
    expect(clampYearMonth({ year: 2026, month: 7 }, min, max)).toEqual(max)
    expect(clampYearMonth({ year: 2025, month: 1 }, min, max)).toEqual(min)
    expect(clampYearMonth({ year: 2025, month: 8 }, min, max)).toEqual({ year: 2025, month: 8 })
  })

  it('lists the calendar years of the window', () => {
    expect(windowYears(resolve({ year: '2024-25' }))).toEqual([2024, 2025])
    expect(windowYears(resolve({ year: 2024 }))).toEqual([2024])
  })

  it('parses months', () => {
    expect(parseMonth('12')).toBe(12)
    expect(parseMonth('January')).toBe(1)
    expect(parseMonth('jan')).toBeNull()
    expect(parseMonth('0')).toBeNull()
  })
})

describe('API and method', () => {
  it('asks the API for the window and the baseline', () => {
    expect(apiParams(resolve({ year: '2025-26', baselineYear: 2023 }), 'allsites')).toEqual({
      site: 'allsites',
      fromYear: 2025,
      fromMonth: 4,
      toYear: 2026,
      toMonth: 3,
      baselineYear: 2023,
    })
    expect(apiParams(resolve({ year: 2025 }), 'x')).not.toHaveProperty('baselineYear')
  })

  it('shows DEFRA unless the org or the URL asks for GHG Protocol (A8)', () => {
    const plain = resolve({ year: 2025 })
    expect(effectiveEmissionType(plain, 'both')).toBe('defra')
    expect(effectiveEmissionType(plain, '')).toBe('defra')
    expect(effectiveEmissionType(plain, 'ghg_protocol')).toBe('ghg_protocol')
    expect(effectiveEmissionType(resolve({ emissionType: 'ghg_protocol' }), 'defra')).toBe(
      'ghg_protocol',
    )
  })

  it('writes the switch to the URL only when it differs from the org default', () => {
    const plain = resolve({ year: 2025 })
    expect(withEmissionType(plain, 'ghg_protocol', 'both').emissionType).toBe('ghg_protocol')
    expect(withEmissionType(plain, 'defra', 'both').emissionType).toBeNull()
    expect(withEmissionType(plain, 'ghg_protocol', 'ghg_protocol').emissionType).toBeNull()
  })
})
