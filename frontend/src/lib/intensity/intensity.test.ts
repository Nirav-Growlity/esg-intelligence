import type { FuelCvSettingOut, IntensityMetricOut, IntensityOut } from '@/api/generated/model'
import type { Filters } from '@/lib/dashboard/filters'

import { change, changes, rowKey, shown, status } from './cv'
import {
  categoryGroups,
  formatValue,
  parseIntensitySearch,
  periodKind,
  periodStart,
  scope3For,
  storedField,
  wholePercent,
  yearOptions,
} from './metrics'
import { calendarYears, monthRows, siteIntensityParams } from './site'

const metric = (category: string, name: string): IntensityMetricOut => ({
  category,
  metricName: name,
  calculation: '',
  value: '1',
  unit: '',
  numerator: '1',
  denominator: '1',
  hasData: true,
})

const result = (grouped: Record<string, IntensityMetricOut[]>): IntensityOut => ({
  startDate: '2025-04-01',
  endDate: '2026-03-31',
  financialYear: true,
  scope3Methodology: 'GHG Protocol',
  wasteMethodology: 'waste_type_specific_method',
  metrics: Object.values(grouped).flat(),
  groupedMetrics: grouped,
  summary: { totalMetrics: 26, metricsWithData: 1, coveragePercentage: '3.84' },
})

describe('categoryGroups', () => {
  it('keeps today order and drops categories without data', () => {
    const groups = categoryGroups(
      result({ Water: [metric('Water', 'w')], GHG: [metric('GHG', 'g')] }),
      { keepWaste: false },
    )
    expect(groups.map((g) => g.category)).toEqual(['GHG', 'Water'])
  })

  it('keeps an empty Waste on the org page so its method can be switched back', () => {
    const groups = categoryGroups(result({}), { keepWaste: true })
    expect(groups).toEqual([{ category: 'Waste', metrics: [] }])
  })
})

describe('formatValue', () => {
  it('shows two decimals with separators, a dash for no value', () => {
    expect(formatValue('1234.5', 'en-US')).toBe('1,234.50')
    expect(formatValue('2.205', 'en-US')).toBe('2.21')
    expect(formatValue(null, 'en-US')).toBe('—')
  })

  it('rounds the coverage to a whole percent', () => {
    expect(wholePercent('80.76923076923076923076923077', 'en-US')).toBe('81%')
  })
})

describe('year options', () => {
  const now = new Date(2026, 5, 1)

  it('runs from this year down to 2015, calendar labels as the year', () => {
    const options = yearOptions(false, now)
    expect(options[0]).toEqual({ value: '2026', label: '2026' })
    expect(options.at(-1)).toEqual({ value: '2015', label: '2015' })
  })

  it('names a financial year by its end year and reaches one year further', () => {
    const options = yearOptions(true, now)
    expect(options[0]).toEqual({ value: '2027', label: '2026-27' })
    expect(options[1]).toEqual({ value: '2026', label: '2025-26' })
  })

  it('never starts before 2026', () => {
    expect(yearOptions(false, new Date(2025, 0, 1))[0].value).toBe('2026')
  })
})

describe('periods', () => {
  it('lets myear override the org setting', () => {
    expect(periodKind('cy', 'Financial Year')).toBe('cy')
    expect(periodKind(undefined, 'Financial Year')).toBe('fy')
    expect(periodKind(undefined, 'Calendar Year')).toBe('cy')
  })

  it('stores a financial year at its April start', () => {
    expect(periodStart(2026, 'fy')).toEqual({ reportingYear: 2025, reportingMonth: 4 })
    expect(periodStart(2026, 'cy')).toEqual({ reportingYear: 2026, reportingMonth: 1 })
  })

  it('forces the Scope 3 method unless the org uses both', () => {
    expect(scope3For('defra', 'GHG Protocol')).toBe('DEFRA')
    expect(scope3For('ghg_protocol', 'DEFRA')).toBe('GHG Protocol')
    expect(scope3For('both', 'DEFRA')).toBe('DEFRA')
    expect(scope3For('both', undefined)).toBe('GHG Protocol')
  })

  it('reads only the search params it understands', () => {
    expect(parseIntensitySearch({ year: '2025', myear: 'xx', wasteMethodology: 'a' })).toEqual({
      year: 2025,
      wasteMethodology: 'a',
    })
  })

  it('shows a stored zero as empty, as today', () => {
    expect(storedField('0.0000')).toBe('')
    expect(storedField('12.5000')).toBe('12.5000')
    expect(storedField(null)).toBe('')
  })
})

describe('site intensity on the dashboard', () => {
  const filters: Filters = {
    yearType: 'FY',
    fromYear: 2025,
    fromMonth: 4,
    toYear: 2026,
    toMonth: 3,
    baselineYear: null,
    emissionType: null,
    scope1: 'total',
    scope2: 'total',
  }

  it('asks for a year by its start year', () => {
    expect(siteIntensityParams('s', filters, 'w')).toEqual({
      siteId: 's',
      year: 2025,
      yearType: 'FY',
      wasteMethodology: 'w',
    })
  })

  it('passes a Timeframe as its months', () => {
    const timeframe = { ...filters, yearType: 'TIMEFRAME' as const, fromMonth: 2, toMonth: 7 }
    expect(siteIntensityParams('s', timeframe, 'w')).toMatchObject({
      fromYear: 2025,
      fromMonth: 2,
      toYear: 2026,
      toMonth: 7,
    })
  })

  it('lays out twelve months with their stored figures', () => {
    const stored = { reportingYear: 2025, reportingMonth: 3 } as Parameters<typeof monthRows>[1][0]
    const rows = monthRows(2025, [stored])
    expect(rows).toHaveLength(12)
    expect(rows[2].row).toBe(stored)
    expect(rows[3].row).toBeNull()
    expect(calendarYears(new Date(2026, 0, 1))[0]).toBe(2026)
  })
})

describe('calorific value edits', () => {
  const base: FuelCvSettingOut = {
    fuelTypeKey: 'gas',
    fuelName: 'Natural gas',
    unit: 'cubic_metres',
    unitLabel: 'GJ/m³',
    systemNetCv: '0.036682',
    systemGrossCv: '0.040644',
    customNetCv: null,
    customGrossCv: null,
    isCustom: false,
    entryCount: 3,
  }
  const custom: FuelCvSettingOut = {
    ...base,
    customNetCv: '0.04',
    customGrossCv: '0.045',
    isCustom: true,
  }

  it('shows the typed text, else the site value, else the table value', () => {
    expect(shown(base, undefined)).toEqual({ net: '0.036682', gross: '0.040644' })
    expect(shown(custom, undefined)).toEqual({ net: '0.04', gross: '0.045' })
    expect(shown(custom, { net: '1' }).net).toBe('1')
    expect(shown(custom, { reset: true })).toEqual({ net: '0.036682', gross: '0.040644' })
  })

  it('saves a net value with the site gross value, not the table one', () => {
    expect(change(base, { net: '0.05' })).toEqual({
      fuelTypeKey: 'gas',
      unit: 'cubic_metres',
      netCvValue: '0.05',
      grossCvValue: null,
      action: 'save',
    })
    expect(change(custom, { net: '0.05' })?.grossCvValue).toBe('0.045')
  })

  it('saves a gross value alone with the net value in force', () => {
    expect(change(base, { gross: '0.05' })).toMatchObject({ netCvValue: '0.036682' })
    expect(change(custom, { gross: '' })).toMatchObject({
      netCvValue: '0.04',
      grossCvValue: null,
    })
  })

  it('sends nothing for a cleared net value alone', () => {
    expect(change(custom, { net: '' })).toBeNull()
    expect(change(base, { net: '', gross: '0.05' })).toMatchObject({ netCvValue: '0.036682' })
  })

  it('deletes a site value on reset and ignores a reset of a default row', () => {
    expect(change(custom, { reset: true })).toEqual({
      fuelTypeKey: 'gas',
      unit: 'cubic_metres',
      action: 'delete',
    })
    expect(change(base, { reset: true })).toBeNull()
  })

  it('names each row state', () => {
    expect(status(base, undefined)).toBe('default')
    expect(status(base, { net: '1' })).toBe('custom')
    expect(status(custom, undefined)).toBe('custom')
    expect(status(custom, { reset: true })).toBe('resetting')
  })

  it('collects the changes of every edited row', () => {
    const rows = [base, { ...custom, fuelTypeKey: 'coal' }]
    const drafts = { [rowKey(base)]: { net: '0.05' }, 'coal:cubic_metres': { reset: true } }
    expect(changes(rows, drafts).map((c) => c.action)).toEqual(['save', 'delete'])
  })
})
