import type { ChartTheme } from '@/components/charts/theme'

import {
  donutColors,
  donutData,
  donutOption,
  monthIndexes,
  isEmpty,
  monthlyOption,
  niceCeil,
  rankedColors,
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
  lead: 'blue',
  steps: ['n1', 'n2', 'n3', 'n4', 'n5', 'n6', 'n7'],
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
    series: {
      id: string
      type: string
      name: string
      itemStyle: { color: string }
      barMaxWidth: number
    }[]
    tooltip: { formatter: (p: unknown[]) => string }
  }

  // Q3 has the largest total (4), then Q1 (3.5), then Q2 (0.5).
  it('leads with the largest series and steps the rest down by size', () => {
    expect(option.series.map((s) => [s.type, s.name, s.itemStyle.color])).toEqual([
      ['bar', 'Stationary', 'n1'],
      ['bar', 'Mobile', 'n2'],
      ['bar', 'Fugitive', 'blue'],
    ])
    expect(option.series[0].barMaxWidth).toBe(24)
    // Explicit, since the chart merges updates and a hidden legend would stay hidden.
    expect(option.legend.show).toBe(true)
    expect(option.yAxis.max).toBe(10)
  })

  it('names each series by its key, so a filter change morphs the bars in place', () => {
    expect(option.series.map((s) => s.id)).toEqual(['Q1', 'Q2', 'Q3'])
  })

  it('keeps the colours it is given, so a baseline matches its current chart', () => {
    const baseline = monthlyOption({
      kind: 'bar',
      series,
      names: {},
      months: [],
      titles: [],
      theme: THEME,
      format: FORMAT,
      colors: { Q1: 'blue', Q2: 'n2', Q3: 'n1' },
    }) as { series: { itemStyle: { color: string } }[] }
    expect(baseline.series.map((s) => s.itemStyle.color)).toEqual(['blue', 'n2', 'n1'])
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

describe('rankedColors', () => {
  it('gives the largest total the lead and the rest neutral steps, ties in order', () => {
    const colors = rankedColors(
      [
        { key: 'a', slot: 0, values: [1, 1] },
        { key: 'b', slot: 1, values: [5] },
        { key: 'c', slot: 2, values: [2] },
        { key: 'd', slot: 3, values: [1, 1] },
      ],
      THEME,
    )
    expect(colors).toEqual({ b: 'blue', a: 'n1', c: 'n2', d: 'n3' })
  })

  it('never gives the accent to a series with nothing above 0', () => {
    const colors = rankedColors(
      [
        { key: 'a', slot: 0, values: [0] },
        { key: 'b', slot: 1, values: [0] },
      ],
      THEME,
    )
    expect(colors).toEqual({ a: 'n1', b: 'n2' })
  })

  it('leads with the one series when it is alone', () => {
    expect(rankedColors([{ key: 'total', slot: 0, values: [3] }], THEME)).toEqual({
      total: 'blue',
    })
  })
})

describe('isEmpty', () => {
  it('is empty when no series has a value', () => {
    expect(isEmpty([])).toBe(true)
    expect(isEmpty([{ key: 'total', slot: 0, values: [0, 0] }])).toBe(true)
  })

  it('counts negative rows as data, since they are summed (A9)', () => {
    expect(isEmpty([{ key: 'total', slot: 0, values: [0, -1] }])).toBe(false)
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
      ['Q9', 5, 'blue'],
      ['Q6', 2, 'n1'],
    ])
    expect(data.total).toBe(7)
  })

  it('keeps the colours it is given, so a baseline donut matches its current one', () => {
    const data = donutData(
      [
        { code: 'Q9', emission: '5' },
        { code: 'Q6', emission: '2' },
        { code: 'Q7', emission: '1' },
      ],
      name,
      'Other',
      THEME,
      { Q6: 'blue', Q9: 'n1' },
    )
    // Q7 was not in the current period: it takes the next step nobody uses.
    expect(data.rows.map((r) => [r.code, r.color])).toEqual([
      ['Q9', 'n1'],
      ['Q6', 'blue'],
      ['Q7', 'n2'],
    ])
  })

  it('ranks donut colours over the current period, or the baseline when it is empty', () => {
    const current = [[{ code: 'Q6', emission: '1' }], [{ code: 'Q9', emission: '3' }]]
    expect(donutColors(current, [{ code: 'Q6', emission: '9' }], THEME)).toEqual({
      Q9: 'blue',
      Q6: 'n1',
    })
    expect(
      donutColors([[{ code: 'Q6', emission: '0' }]], [{ code: 'Q7', emission: '2' }], THEME),
    ).toEqual({
      Q7: 'blue',
    })
  })

  it('never draws a slice in the "Other" grey because it was folded in the current period', () => {
    const data = donutData([{ code: 'Q7', emission: '1' }], name, 'Other', THEME, { Q7: 'grey' })
    expect(data.rows[0].color).toBe('n1')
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
      slices: [{ code: 'Q6', name: 'Water', value: 1234.567, color: 'blue' }],
      total: 1234.567,
      unit: 'TCO2Eq',
      noData: 'No Data',
      theme: THEME,
      format: FORMAT,
    }) as { title: { text: string; subtext: string }; tooltip: { show?: boolean } }
    expect(option.title).toMatchObject({ text: '1,234.57', subtext: 'TCO2Eq' })
    // Explicit: an empty donut hid its tooltip, and the chart merges updates.
    expect(option.tooltip.show).toBe(true)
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
