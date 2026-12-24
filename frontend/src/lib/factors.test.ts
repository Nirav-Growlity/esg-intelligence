import {
  sameDecimal,
  ceaDefaults,
  factorPageAt,
  filterFactorRows,
  formatPercent,
  formatValidity,
  isDecimalText,
  markContextStarts,
  openingStep,
  openingYear,
  pageOf,
  parseFactorSearch,
  parseMultiplier,
} from './factors'

const row = (contextKey: string, unitKey = 'kwh', context = [contextKey]) => ({
  contextKey,
  context,
  unitKey,
  unitLabel: unitKey.toUpperCase(),
})

describe('parseFactorSearch', () => {
  it('defaults to DEFRA with nothing chosen', () => {
    expect(parseFactorSearch({})).toEqual({ method: 'defra', question: undefined, year: undefined })
  })

  it('keeps a valid method, question and year', () => {
    expect(parseFactorSearch({ method: 'ghgp', question: 'c1', year: '2025' })).toEqual({
      method: 'ghgp',
      question: 'C1',
      year: 2025,
    })
  })

  it('drops malformed values', () => {
    expect(parseFactorSearch({ method: 'x', question: 'Q1;', year: '20.5' })).toEqual({
      method: 'defra',
      question: undefined,
      year: undefined,
    })
  })
})

describe('openingYear', () => {
  const today = new Date(2026, 6, 1)

  it('keeps the year the link asks for', () => {
    expect(openingYear([2024, 2025, 2026], 2024, today)).toBe(2024)
  })

  it('opens this year without one, or with one that has no factors', () => {
    expect(openingYear([2024, 2025, 2026], undefined, today)).toBe(2026)
    expect(openingYear([2024, 2025, 2026], 1999, today)).toBe(2026)
  })

  it('opens the latest year when this one has none', () => {
    expect(openingYear([2023, 2025, 2024], undefined, today)).toBe(2025)
    expect(openingYear([], undefined, today)).toBeUndefined()
  })
})

describe('openingStep', () => {
  it('takes each person to what they can do next', () => {
    expect(openingStep('draft', { manages: true })).toBe('edit')
    expect(openingStep('draft', { manages: false })).toBe('check')
    expect(openingStep('approved', { manages: true })).toBe('publish')
  })
})

describe('factorPageAt', () => {
  it('reads the question and the step from the address', () => {
    expect(factorPageAt('/admin/emission-factors')).toBeNull()
    expect(factorPageAt('/admin/emission-factors/Q4')).toEqual({ code: 'Q4', step: undefined })
    expect(factorPageAt('/admin/emission-factors/Q4/check')).toEqual({ code: 'Q4', step: 'check' })
  })
})

describe('markContextStarts', () => {
  it('marks the first row of each context only', () => {
    const marked = markContextStarts([row('a'), row('a', 'litres'), row('b'), row('a')])
    expect(marked.map((m) => m.first)).toEqual([true, false, true, true])
  })
})

describe('filterFactorRows', () => {
  const rows = [row('fuel.diesel', 'litres', ['Fuel', 'Diesel']), row('fuel.petrol', 'kwh')]

  it('returns every row for an empty query', () => {
    expect(filterFactorRows(rows, '  ')).toHaveLength(2)
  })

  it('matches labels, key and unit without case', () => {
    expect(filterFactorRows(rows, 'DIESEL')).toEqual([rows[0]])
    expect(filterFactorRows(rows, 'petrol')).toEqual([rows[1]])
    expect(filterFactorRows(rows, 'LITRES')).toEqual([rows[0]])
    expect(filterFactorRows(rows, 'fuel')).toHaveLength(2)
  })
})

describe('isDecimalText', () => {
  it.each(['1', '0.5', '.5', '12.', '-3.25', ' 4 '])('accepts %s', (text) => {
    expect(isDecimalText(text)).toBe(true)
  })

  it.each(['', 'abc', '1e5', '1,000', '1.2.3', '.'])('refuses %s', (text) => {
    expect(isDecimalText(text)).toBe(false)
  })
})

describe('parseMultiplier', () => {
  it('treats empty as 1 (null)', () => {
    expect(parseMultiplier(' ')).toEqual({ ok: true, value: null })
  })

  it('keeps the typed digits', () => {
    expect(parseMultiplier('1.025')).toEqual({ ok: true, value: '1.025' })
  })

  it('refuses text', () => {
    expect(parseMultiplier('x2')).toEqual({ ok: false })
  })
})

describe('formatPercent', () => {
  it('signs increases and keeps decreases', () => {
    expect(formatPercent('12.0')).toBe('+12.0%')
    expect(formatPercent('-5.3')).toBe('-5.3%')
    expect(formatPercent('0.0')).toBe('0.0%')
  })
})

describe('formatValidity', () => {
  const month = (m: number) => ['Jan', 'Feb', 'Mar', 'Apr'][m - 1] ?? String(m)

  it('prints both ends', () => {
    expect(
      formatValidity({ fromMonth: 4, fromYear: 2030, toMonth: 3, toYear: 2031 }, month, 'Ongoing'),
    ).toBe('Apr 2030 – Mar 2031')
  })

  it('prints an open end as ongoing', () => {
    expect(
      formatValidity(
        { fromMonth: 4, fromYear: 2030, toMonth: null, toYear: null },
        month,
        'Ongoing',
      ),
    ).toBe('Apr 2030 – Ongoing')
  })
})

describe('ceaDefaults', () => {
  it('runs April this year to March next year', () => {
    expect(ceaDefaults(new Date(2026, 11, 15))).toEqual({
      fromMonth: 4,
      fromYear: 2026,
      toMonth: 3,
      toYear: 2027,
    })
  })
})

describe('pageOf', () => {
  it('slices and clamps', () => {
    const items = Array.from({ length: 120 }, (_, i) => i)
    expect(pageOf(items, 2, 50)).toMatchObject({ page: 2, pages: 3 })
    expect(pageOf(items, 9, 50).items).toEqual(items.slice(100))
    expect(pageOf([], 1, 50)).toEqual({ items: [], page: 1, pages: 1 })
  })
})

describe('sameDecimal', () => {
  it('treats trailing and leading zeros as the same value', () => {
    expect(sameDecimal('0.52480', '0.5248')).toBe(true)
    expect(sameDecimal('010', '10.0')).toBe(true)
    expect(sameDecimal('-0.0', '0')).toBe(true)
  })
  it('tells different values apart', () => {
    expect(sameDecimal('0.5248', '0.5249')).toBe(false)
    expect(sameDecimal('-1', '1')).toBe(false)
    expect(sameDecimal('abc', 'abc')).toBe(false)
  })
})
