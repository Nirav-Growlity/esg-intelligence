import { calendarNow, entryPeriod, nextMonth, parsePeriodSearch, sitesPeriod } from './period'

// 14 June 2026, 10:00 in Kolkata.
const JUNE = new Date('2026-06-14T04:30:00Z')

describe('calendarNow', () => {
  it('reads the date in Kolkata, not in the browser', () => {
    // 31 March 20:00 UTC is already 1 April in Kolkata.
    expect(calendarNow(new Date('2026-03-31T20:00:00Z'))).toEqual({ year: 2026, month: 4 })
  })
})

describe('sitesPeriod', () => {
  it('redirects a URL without a period to this month', () => {
    expect(sitesPeriod({}, JUNE)).toEqual({ month: '6', year: '2026', redirect: true })
  })

  it('keeps a past or current period', () => {
    expect(sitesPeriod({ month: '3', year: '2025' }, JUNE)).toEqual({
      month: '3',
      year: '2025',
      redirect: false,
    })
    expect(sitesPeriod({ month: '6', year: '2026' }, JUNE).redirect).toBe(false)
  })

  it('redirects a future year or a future month of this year', () => {
    expect(sitesPeriod({ month: '1', year: '2027' }, JUNE)).toEqual({
      month: '6',
      year: '2026',
      redirect: true,
    })
    expect(sitesPeriod({ month: '7', year: '2026' }, JUNE).redirect).toBe(true)
  })

  it('redirects a month outside 1 to 12 or a year that is not a number', () => {
    expect(sitesPeriod({ month: '13', year: '2025' }, JUNE).redirect).toBe(true)
    expect(sitesPeriod({ month: '0', year: '2025' }, JUNE).redirect).toBe(true)
    expect(sitesPeriod({ month: '3', year: 'last' }, JUNE).redirect).toBe(true)
  })

  it('fills the current month when only a year is given, without redirecting', () => {
    expect(sitesPeriod({ year: '2024' }, JUNE)).toEqual({
      month: '6',
      year: '2024',
      redirect: false,
    })
  })

  it('checks a month given alone against this month', () => {
    expect(sitesPeriod({ month: '5' }, JUNE)).toEqual({ month: '5', year: '2026', redirect: false })
    expect(sitesPeriod({ month: '8' }, JUNE).redirect).toBe(true)
  })

  it('shows today for an empty period without redirecting', () => {
    expect(sitesPeriod({ month: '', year: '' }, JUNE)).toEqual({
      month: '6',
      year: '2026',
      redirect: false,
    })
  })

  describe('financial years', () => {
    it('allows the current financial year up to this month', () => {
      expect(sitesPeriod({ month: '5', year: '2026-27' }, JUNE).redirect).toBe(false)
    })

    it('refuses a later month of the current financial year, including January to March', () => {
      expect(sitesPeriod({ month: '9', year: '2026-27' }, JUNE).redirect).toBe(true)
      expect(sitesPeriod({ month: '2', year: '2026-27' }, JUNE)).toEqual({
        month: '6',
        year: '2026-27',
        redirect: true,
      })
    })

    it('refuses a future financial year and allows any month of a past one', () => {
      expect(sitesPeriod({ month: '5', year: '2027-28' }, JUNE).redirect).toBe(true)
      expect(sitesPeriod({ month: '2', year: '2025-26' }, JUNE).redirect).toBe(false)
    })
  })
})

describe('parsePeriodSearch', () => {
  it('reads numbers the router parsed back as strings', () => {
    expect(parsePeriodSearch({ month: 3, year: 2025 })).toEqual({ month: '3', year: '2025' })
    expect(parsePeriodSearch({ month: { x: 1 } })).toEqual({ month: undefined, year: undefined })
  })
})

describe('entryPeriod', () => {
  // 15 Dec 2026, 10:00 in Kolkata.
  const now = new Date('2026-12-15T04:30:00Z')

  it('keeps a past or current month', () => {
    expect(entryPeriod({ month: '3', year: '2025' }, now)).toEqual({
      month: 3,
      year: 2025,
      redirect: false,
    })
    expect(entryPeriod({ month: '12', year: '2026' }, now)).toEqual({
      month: 12,
      year: 2026,
      redirect: false,
    })
  })

  it('sends a missing, bad or future period to the current month', () => {
    const current = { month: 12, year: 2026, redirect: true }
    expect(entryPeriod({}, now)).toEqual(current)
    expect(entryPeriod({ month: '13', year: '2025' }, now)).toEqual(current)
    expect(entryPeriod({ month: '1', year: '2027' }, now)).toEqual(current)
  })

  it('rewrites a loose period to its canonical form', () => {
    expect(entryPeriod({ month: '03', year: '2025' }, now)).toEqual({
      month: 3,
      year: 2025,
      redirect: true,
    })
  })
})

describe('nextMonth', () => {
  const now = new Date('2026-06-15T04:30:00Z')

  it('wraps December into January and flags the future', () => {
    expect(nextMonth(12, 2025, now)).toEqual({ month: 1, year: 2026, future: false })
    expect(nextMonth(5, 2026, now)).toEqual({ month: 6, year: 2026, future: false })
    expect(nextMonth(6, 2026, now)).toEqual({ month: 7, year: 2026, future: true })
  })
})
