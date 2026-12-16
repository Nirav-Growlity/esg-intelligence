import type { ChartTheme } from '@/components/charts/theme'

import {
  donutData,
  donutOption,
  monthIndexes,
  monthlyOption,
  niceCeil,
  scopeSeries,
  sharedMax,
  slotYear,
} from './charts'
import { dashboardFormat } from './format'

const THEME: ChartTheme = {
  mode: 'light',
  font: 'Helvetica',
  surface: '#fff',
  ink: '#111',
  mutedInk: '#666',
  grid: '#eee',
  axis: '#ccc',
  tooltip: { background: '#fff', border: '#eee', ink: '#111' },
  series: ['s1', 's2', 's3', 's4', 's5', 's6', 's7', 's8'],
  other: 'grey',
  empty: 'light-grey',
}
const FORMAT = dashboardFormat('en')

const months = (pairs: Record<number, string>) =>
  Array.from({ length: 12 }, (_, i) => pairs[i] ?? '0')

// Q19 has January only; Q4 and Q5 January and April.
const CELLS = {
  Q1: months({ 0: '1.5', 3: '2' }),
  Q2: months({ 0: '0.5' }),
  Q3: months({ 11: '4' }),
  Q4: months({ 0: '4.5', 3: '1' }),
  Q5: months({ 0: '1' }),
  Q19: months({ 0: '2' }),
}

describe('monthIndexes', () => {
  it('runs January to December, or April to March for a financial year', () => {
    expect(monthIndexes('CY')).toEqual([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11])
    expect(monthIndexes('FY')).toEqual([3, 4, 5, 6, 7, 8, 9, 10, 11, 0, 1, 2])
  })
})

describe('scopeSeries (C5)', () => {
  it('totals Scope 1 as Q1 + Q2 + Q3', () => {
    const [total] = scopeSeries(1, CELLS, 'total', 'CY')
    expect(total.key).toBe('total')
    expect(total.values[0]).toBe(2)
    expect(total.values[11]).toBe(4)
  })

  it('leaves Q19 out of the Scope 2 total but draws it in the breakdown', () => {
    const [total] = scopeSeries(2, CELLS, 'total', 'CY')
    expect(total.values[0]).toBe(5.5)
    const breakdown = scopeSeries(2, CELLS, 'breakdown', 'CY')
    expect(breakdown.map((s) => s.key)).toEqual(['Q4', 'Q5', 'Q19'])
    expect(breakdown[2].values[0]).toBe(2)
  })

  it('keeps each code on its own colour slot when shown alone', () => {
    expect(scopeSeries(2, CELLS, 'Q19', 'CY')).toEqual([
      expect.objectContaining({ key: 'Q19', slot: 2 }),
    ])
  })

  it('orders the months April first for a financial year', () => {
    const [total] = scopeSeries(1, CELLS, 'total', 'FY')
    expect(total.values[0]).toBe(2) // April
    expect(total.values[9]).toBe(2) // January
    expect(total.values[8]).toBe(4) // December
  })

  it('reads a missing code as zeros', () => {
    expect(scopeSeries(1, {}, 'Q1', 'CY')[0].values).toEqual(Array(12).fill(0))
  })
})

describe('slotYear', () => {
  const window = { fromYear: 2025, toYear: 2026 }

  it('labels every slot with the picked calendar year', () => {
    expect(slotYear(10, 'FY', window, 2025)).toBe('2025')
  })

  it('labels an all-years financial year chart by the slot’s own year', () => {
    expect(slotYear(8, 'FY', window, null)).toBe('2025')
    expect(slotYear(9, 'FY', window, null)).toBe('2026')
  })

  it('labels a timeframe over two years by its span', () => {
    expect(slotYear(0, 'TIMEFRAME', window, null)).toBe('2025 - 2026')
    expect(slotYear(0, 'CY', { fromYear: 2025, toYear: 2025 }, null)).toBe('2025')
  })
})

describe('shared scale', () => {
  it('rounds up to a clean bound', () => {
    expect(niceCeil(7.3)).toBe(10)
    expect(niceCeil(180)).toBe(200)
    expect(niceCeil(2.1)).toBe(2.5)
    expect(niceCeil(0)).toBeUndefined()
  })

  it('takes the larger of current and baseline', () => {
    const a = [{ key: 'total', slot: 0, values: [1, 3] }]
    const b = [{ key: 'total', slot: 0, values: [42] }]
    expect(sharedMax(a, b)).toBe(50)
  })
})

describe('monthlyOption', () => {
  const series = scopeSeries(1, CELLS, 'breakdown', 'CY')
  const option = monthlyOption({
    kind: 'bar',
    series,
    names: { Q1: 'Stationary', Q2: 'Mobile', Q3: 'Fugitive' },
    months: Array.from({ length: 12 }, () => 'm'),
    titles: Array.from({ length: 12 }, () => 't'),
    theme: THEME,
    format: FORMAT,
    yMax: 10,
  }) as {
    legend: { show?: boolean }
    yAxis: { max: number }
    series: { type: string; name: string; itemStyle: { color: string }; barMaxWidth: number }[]
    tooltip: { formatter: (p: unknown[]) => string }
  }

  it('draws thin bars in slot colours with a legend for several series', () => {
    expect(option.series.map((s) => [s.type, s.name, s.itemStyle.color])).toEqual([
      ['bar', 'Stationary', 's1'],
      ['bar', 'Mobile', 's2'],
      ['bar', 'Fugitive', 's3'],
    ])
    expect(option.series[0].barMaxWidth).toBe(24)
    expect(option.legend.show).not.toBe(false)
    expect(option.yAxis.max).toBe(10)
  })

  it('escapes names in the tooltip and formats the value', () => {
    const html = option.tooltip.formatter([
      { dataIndex: 0, seriesName: '<b>x</b>', value: 1234.5, color: 's1' },
    ])
    expect(html).toContain('&lt;b&gt;x&lt;/b&gt;')
    expect(html).toContain('1,234.50')
  })

  it('draws one area series without a legend', () => {
    const area = monthlyOption({
      kind: 'area',
      series: scopeSeries(2, CELLS, 'total', 'CY'),
      names: { total: 'Total Scope 2' },
      months: [],
      titles: [],
      theme: THEME,
      format: FORMAT,
    }) as { legend: { show: boolean }; series: { type: string; areaStyle: { opacity: number } }[] }
    expect(area.legend.show).toBe(false)
    expect(area.series[0].type).toBe('line')
    expect(area.series[0].areaStyle.opacity).toBe(0.1)
  })
})

describe('donutData (C9)', () => {
  const name = (code: string) => `name ${code}`

  it('drops zero and negative categories and sorts the rest, largest first', () => {
    const data = donutData(
      [
        { code: 'Q6', emission: '2' },
        { code: 'Q7', emission: '0' },
        { code: 'Q8', emission: '-1' },
        { code: 'Q9', emission: '5' },
      ],
      name,
      'Other',
      THEME,
    )
    expect(data.rows.map((r) => [r.code, r.value, r.color])).toEqual([
      ['Q9', 5, 's1'],
      ['Q6', 2, 's2'],
    ])
    expect(data.total).toBe(7)
  })

  it('folds the smallest into "Other" past eight categories', () => {
    const categories = Array.from({ length: 10 }, (_, i) => ({
      code: `C${i + 1}`,
      emission: String(10 - i),
    }))
    const data = donutData(categories, name, 'Other', THEME)
    expect(data.rows).toHaveLength(10)
    expect(data.slices).toHaveLength(8)
    expect(data.slices[7]).toEqual({ code: null, name: 'Other', value: 6, color: 'grey' })
    expect(data.rows[9].color).toBe('grey')
  })
})

describe('donutOption', () => {
  it('puts the total in the centre', () => {
    const option = donutOption({
      slices: [{ code: 'Q6', name: 'Water', value: 1234.567, color: 's1' }],
      total: 1234.567,
      unit: 'TCO2Eq',
      noData: 'No Data',
      theme: THEME,
      format: FORMAT,
    }) as { title: { text: string; subtext: string }; tooltip: { show?: boolean } }
    expect(option.title).toMatchObject({ text: '1,234.57', subtext: 'TCO2Eq' })
    expect(option.tooltip.show).not.toBe(false)
  })

  it('draws a grey "No Data" ring without a tooltip when nothing is above 0', () => {
    const option = donutOption({
      slices: [],
      total: 0,
      unit: 'TCO2Eq',
      noData: 'No Data',
      theme: THEME,
      format: FORMAT,
    }) as {
      title: { text: string }
      tooltip: { show: boolean }
      series: { silent: boolean; data: { itemStyle: { color: string } }[] }[]
    }
    expect(option.title.text).toBe('No Data')
    expect(option.tooltip.show).toBe(false)
    expect(option.series[0].silent).toBe(true)
    expect(option.series[0].data[0].itemStyle.color).toBe('light-grey')
  })
})
