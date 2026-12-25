// @vitest-environment jsdom
import { type ChartTheme, readChartTheme, scopeTheme } from '@/components/charts/theme'

import {
  donutColors,
  questionColors,
  donutData,
  donutOption,
  monthIndexes,
  isEmpty,
  monthlyOption,
  niceCeil,
  rankedColors,
  scopeSeries,
  sankeyData,
  sankeyOption,
  scopeTrends,
  sharedMax,
  slotYear,
  sparklineOption,
  stackedMax,
  stackedOption,
  windowMonths,
  withAlpha,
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
  lead: '#0000ff',
  steps: ['#000001', '#000002', '#000003', '#000004', '#000005', '#000006', '#000007'],
  other: '#808080',
  empty: '#d3d3d3',
  scopes: { scope1: '#aa0000', scope2: '#00aa00', scope3: '#0000aa' },
}
const FORMAT = dashboardFormat('en')

type Fill = { colorStops: { color: string }[] }
/** A gradient fill's hue at the top, as `withAlpha` writes it. */
const top = (fill: Fill) => fill.colorStops[0].color
const opaque = (hex: string) => withAlpha(hex, 1)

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
      itemStyle: { color: Fill }
      barMaxWidth: number
    }[]
    tooltip: { formatter: (p: unknown[]) => string }
  }

  // Q3 has the largest total (4), then Q1 (3.5), then Q2 (0.5).
  it('leads with the largest series and steps the rest down by size', () => {
    expect(option.series.map((s) => [s.type, s.name, top(s.itemStyle.color)])).toEqual([
      ['bar', 'Stationary', opaque('#000001')],
      ['bar', 'Mobile', opaque('#000002')],
      ['bar', 'Fugitive', opaque('#0000ff')],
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
      colors: { Q1: '#0000ff', Q2: '#000002', Q3: '#000001' },
    }) as { series: { itemStyle: { color: Fill } }[] }
    expect(baseline.series.map((s) => top(s.itemStyle.color))).toEqual(
      ['#0000ff', '#000002', '#000001'].map(opaque),
    )
  })

  it('escapes names in the tooltip and formats the value', () => {
    const html = option.tooltip.formatter([
      {
        dataIndex: 0,
        seriesName: '<b>x</b>',
        value: 1234.5,
        color: { colorStops: [{ color: 'red' }] },
      },
    ])
    expect(html).toContain('&lt;b&gt;x&lt;/b&gt;')
    // The swatch takes a gradient's top colour.
    expect(html).toContain('background:red')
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
    }) as {
      legend: { show: boolean }
      series: { type: string; lineStyle: { color: string }; areaStyle: { color: Fill } }[]
    }
    expect(area.legend.show).toBe(false)
    expect(area.series[0].type).toBe('line')
    // The fill fades from the line's hue to nothing at the axis.
    expect(area.series[0].lineStyle.color).toBe('#0000ff')
    expect(area.series[0].areaStyle.color.colorStops.map((c) => c.color)).toEqual([
      withAlpha('#0000ff', 0.22),
      withAlpha('#0000ff', 0),
    ])
  })

  it('stacks a scope into its total, with the avoided emission beside it and under the total', () => {
    const draw = (kind: 'area' | 'bar') =>
      monthlyOption({
        kind,
        series: [
          { key: 'Q4', slot: 0, values: [3, 4] },
          { key: 'Q5', slot: 1, values: [1, 2] },
          { key: 'Q19', slot: 2, values: [9, 9] },
        ],
        names: { Q4: 'Electricity', Q5: 'Steam', Q19: 'Avoided' },
        months: ['Jan', 'Feb'],
        titles: ['January (2026)', 'February (2026)'],
        theme: THEME,
        format: FORMAT,
        stack: { total: 'Total Scope 2', apart: ['Q19'] },
      }) as {
        series: { id: string; stack?: string }[]
        tooltip: { confine: boolean; formatter: (p: unknown[]) => string }
      }
    for (const kind of ['area', 'bar'] as const) {
      expect(draw(kind).series.map((s) => s.stack)).toEqual(['scope', 'scope', undefined])
    }
    const html = draw('area').tooltip.formatter([
      { seriesId: 'Q4', seriesName: 'Electricity', value: 4, dataIndex: 1, color: '#000' },
      { seriesId: 'Q5', seriesName: 'Steam', value: 2, dataIndex: 1, color: '#000' },
      { seriesId: 'Q19', seriesName: 'Avoided', value: 9, dataIndex: 1, color: '#000' },
    ])
    expect(html).toContain('February (2026)')
    // A long name takes a second line on a phone, where the tooltip would leave the screen.
    expect(draw('area').tooltip.confine).toBe(true)
    expect(html).toMatch(/^<div style="max-width:calc\(100vw - \d+px\);white-space:normal">/)
    expect(html).toMatch(/Steam.*2\.00.*Total Scope 2<\/span>.*6\.00.*Avoided.*9\.00/)
  })

  it('marks the point when a period has one month, which has no line to draw', () => {
    const area = (values: number[]) =>
      monthlyOption({
        kind: 'area',
        series: [{ key: 'Q1', slot: 0, values }],
        names: { Q1: 'Stationary' },
        months: values.map(() => 'm'),
        titles: values.map(() => 't'),
        theme: THEME,
        format: FORMAT,
      }) as { series: { showSymbol: boolean }[] }
    expect(area([4]).series[0].showSymbol).toBe(true)
    expect(area([4, 5]).series[0].showSymbol).toBe(false)
  })
})

describe('rankedColors', () => {
  it('gives the largest total the lead and the rest the steps, ties in order', () => {
    const colors = rankedColors(
      [
        { key: 'a', slot: 0, values: [1, 1] },
        { key: 'b', slot: 1, values: [5] },
        { key: 'c', slot: 2, values: [2] },
        { key: 'd', slot: 3, values: [1, 1] },
      ],
      THEME,
    )
    expect(colors).toEqual({ b: '#0000ff', a: '#000001', c: '#000002', d: '#000003' })
  })

  it('never gives the accent to a series with nothing above 0', () => {
    const colors = rankedColors(
      [
        { key: 'a', slot: 0, values: [0] },
        { key: 'b', slot: 1, values: [0] },
      ],
      THEME,
    )
    expect(colors).toEqual({ a: '#000001', b: '#000002' })
  })

  it('leads with the one series when it is alone', () => {
    expect(rankedColors([{ key: 'total', slot: 0, values: [3] }], THEME)).toEqual({
      total: '#0000ff',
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
      THEME,
    )
    expect(data.rows.map((r) => [r.code, r.value, r.color])).toEqual([
      ['Q9', 5, '#0000ff'],
      ['Q6', 2, '#000001'],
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
      THEME,
      { Q6: '#0000ff', Q9: '#000001' },
    )
    // Q7 was not in the current period: it takes the next step nobody uses.
    expect(data.rows.map((r) => [r.code, r.color])).toEqual([
      ['Q9', '#000001'],
      ['Q6', '#0000ff'],
      ['Q7', '#000002'],
    ])
  })

  it('ranks donut colours over the current period, or the baseline when it is empty', () => {
    const current = [[{ code: 'Q6', emission: '1' }], [{ code: 'Q9', emission: '3' }]]
    expect(donutColors(current, [{ code: 'Q6', emission: '9' }], THEME)).toEqual({
      Q9: '#0000ff',
      Q6: '#000001',
    })
    expect(
      donutColors([[{ code: 'Q6', emission: '0' }]], [{ code: 'Q7', emission: '2' }], THEME),
    ).toEqual({
      Q7: '#0000ff',
    })
  })

  it('gives a category only the baseline has the colour its donut shows', () => {
    const baseline = [
      { code: 'Q6', emission: '1' },
      { code: 'Q7', emission: '9' },
    ]
    const colors = donutColors([[{ code: 'Q6', emission: '1' }]], baseline, THEME)
    expect(colors).toEqual({ Q6: '#0000ff', Q7: '#000001' })
    expect(donutData(baseline, (code) => code, THEME, colors).rows.map((r) => r.color)).toEqual([
      '#000001',
      '#0000ff',
    ])
  })
})

describe('donutOption', () => {
  it('puts the total in the centre', () => {
    const option = donutOption({
      slices: [{ code: 'Q6', name: 'Water', value: 1234.567, color: '#0000ff' }],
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
    expect(option.series[0].data[0].itemStyle.color).toBe('#d3d3d3')
  })
})

describe('windowMonths and scopeTrends (ADR 0031)', () => {
  const fy = { fromYear: 2025, fromMonth: 4, toYear: 2026, toMonth: 3 }

  it('lists the window month by month across the year end', () => {
    const list = windowMonths(fy)
    expect(list).toHaveLength(12)
    expect(list[0]).toEqual({ year: 2025, month: 4 })
    expect(list[8]).toEqual({ year: 2025, month: 12 })
    expect(list[9]).toEqual({ year: 2026, month: 1 })
    expect(windowMonths({ fromYear: 2025, fromMonth: 5, toYear: 2025, toMonth: 5 })).toEqual([
      { year: 2025, month: 5 },
    ])
  })

  it('reads each month from its own year and stacks the shown Scope 3 method', () => {
    const cells = (pairs: Record<number, string>) => ({
      scope1: months(pairs),
      scope2: months({}),
      scope3Defra: months({ 3: '10' }),
      scope3Protocol: months({ 3: '20' }),
    })
    const period = {
      window: fy,
      years: [
        { year: 2025, scopeMonthly: cells({ 2: '99', 3: '1' }) },
        { year: 2026, scopeMonthly: cells({ 2: '4' }) },
      ],
    }
    const defra = scopeTrends(period, false)
    // March 2025 is outside the window; April 2025 opens it and March 2026 closes it.
    expect(defra.scope1[0]).toBe(1)
    expect(defra.scope1[11]).toBe(4)
    expect(defra.scope1.reduce((a, b) => a + b, 0)).toBe(5)
    expect(defra.total[0]).toBe(11)
    expect(scopeTrends(period, true).total[0]).toBe(21)
  })
})

describe('stackedOption (ADR 0031)', () => {
  const trends = { scope1: [1, 2], scope2: [3, 0], scope3: [5, -1] }
  const option = stackedOption({
    trends,
    names: { scope1: 'Scope 1', scope2: 'Scope 2', scope3: 'Scope 3', total: 'Total' },
    months: ['Jan', 'Feb'],
    titles: ['January 2025', 'February 2025'],
    theme: THEME,
    format: FORMAT,
  }) as {
    series: { stack: string; name: string; itemStyle: { borderRadius: unknown } }[]
    tooltip: { formatter: (p: unknown[]) => string }
  }

  it('stacks the three scopes in scope order, rounding only the top', () => {
    expect(option.series.map((s) => [s.name, s.stack])).toEqual([
      ['Scope 1', 'scopes'],
      ['Scope 2', 'scopes'],
      ['Scope 3', 'scopes'],
    ])
    expect(option.series[2].itemStyle.borderRadius).toEqual([4, 4, 0, 0])
  })

  it("adds the month's total to the tooltip", () => {
    const html = option.tooltip.formatter([
      { dataIndex: 0, seriesName: 'Scope 1', value: 1, color: '#aa0000' },
    ])
    expect(html).toContain('January 2025')
    expect(html).toContain('Total')
    expect(html).toContain('9.00')
  })

  it('sets every key it uses and ids each scope, since the chart merges updates', () => {
    const merged = option as unknown as {
      legend: { show: boolean }
      yAxis: { max: number | null }
      series: { id: string; itemStyle: { color: Fill } }[]
    }
    expect(merged.legend.show).toBe(true)
    expect(merged.yAxis.max).toBeNull()
    expect(merged.series.map((s) => [s.id, top(s.itemStyle.color)])).toEqual([
      ['scope1', opaque('#aa0000')],
      ['scope2', opaque('#00aa00')],
      ['scope3', opaque('#0000aa')],
    ])
  })

  it('scales to the tallest month', () => {
    expect(stackedMax(trends)).toBe(10)
  })
})

describe('sankeyData (ADR 0031)', () => {
  it('flows each scope above 0 into its parts, and any shortfall into its own Other', () => {
    const data = sankeyData([
      {
        key: 'scope1',
        name: 'Scope 1',
        total: 10,
        parts: [
          { code: 'Q1', name: 'Stationary', value: 6 },
          { code: 'Q2', name: 'Mobile', value: 0 },
        ],
        otherName: 'Scope 1, other',
      },
      { key: 'scope2', name: 'Scope 2', total: 0, parts: [], otherName: 'x' },
      {
        key: 'scope3',
        name: 'Scope 3',
        total: 4,
        parts: [
          { code: 'Q9', name: 'Waste', value: 5 },
          { code: 'Q10', name: 'Water', value: -1 },
        ],
        otherName: 'Scope 3, other',
      },
    ])
    expect(data.links.map((l) => [l.source, l.target, l.value])).toEqual([
      ['scope1', 'scope1:Q1', 6],
      ['scope1', 'scope1:other', 4],
      ['scope3', 'scope3:Q9', 5],
    ])
    expect(data.links[0]).toMatchObject({ sourceName: 'Scope 1', targetName: 'Stationary' })
    expect(data.nodes.filter((n) => n.total !== undefined)).toEqual([
      { id: 'scope1', name: 'Scope 1', scope: 'scope1', total: 10 },
      { id: 'scope3', name: 'Scope 3', scope: 'scope3', total: 4 },
    ])
  })

  it('keeps a code shown under two scopes as two nodes', () => {
    const part = [{ code: 'Q1', name: 'Same', value: 1 }]
    const data = sankeyData([
      { key: 'scope1', name: 'Scope 1', total: 1, parts: part, otherName: 'a' },
      { key: 'scope2', name: 'Scope 2', total: 1, parts: part, otherName: 'b' },
    ])
    const ids = data.nodes.map((n) => n.id)
    expect(new Set(ids).size).toBe(ids.length)
  })
})

describe('sankeyOption (ADR 0031)', () => {
  const empty = sankeyOption({
    data: { nodes: [], links: [] },
    noData: 'No Data',
    theme: THEME,
    format: FORMAT,
  }) as {
    title: { show: boolean; text: string }
    tooltip: { show: boolean }
    series: unknown[]
  }

  it('shows No Data and clears the flow, since the chart merges updates', () => {
    expect(empty.title).toMatchObject({ show: true, text: 'No Data' })
    expect(empty.tooltip.show).toBe(false)
    expect(empty.series).toEqual([])
  })

  it('hides the title again once there is a flow, and colours a part in its own hue', () => {
    const option = sankeyOption({
      data: sankeyData([
        {
          key: 'scope2',
          name: 'Scope 2',
          total: 3,
          parts: [{ code: 'Q4', name: 'Electricity', value: 3, color: '#123456' }],
          otherName: '',
        },
      ]),
      noData: 'No Data',
      theme: THEME,
      format: FORMAT,
    }) as {
      title: { show: boolean }
      series: { id: string; data: { itemStyle: { color: string } }[] }[]
    }
    expect(option.title.show).toBe(false)
    expect(option.series[0].id).toBe('flow')
    expect(option.series[0].data.map((n) => n.itemStyle.color)).toEqual(['#00aa00', '#123456'])
  })
})

describe('sparklineOption (ADR 0031)', () => {
  it('draws one quiet line in the given hue, fading to the axis', () => {
    const option = sparklineOption([1, 2], '#aa0000') as {
      tooltip: { show: boolean }
      series: {
        id: string
        silent: boolean
        lineStyle: { color: string }
        areaStyle: { color: Fill }
      }[]
    }
    expect(option.tooltip.show).toBe(false)
    expect(option.series[0]).toMatchObject({
      id: 'trend',
      silent: true,
      lineStyle: { color: '#aa0000' },
    })
    expect(top(option.series[0].areaStyle.color)).toBe(withAlpha('#aa0000', 0.24))
  })
})

describe('scopeTheme (ADR 0031)', () => {
  it("leads a scope's charts in its hue and keeps the steps", () => {
    const theme = scopeTheme(THEME, 'scope1')
    expect(theme.lead).toBe('#aa0000')
    expect(theme.steps).toBe(THEME.steps)
    const colors = rankedColors(scopeSeries(1, CELLS, 'breakdown', 'CY'), theme)
    expect(colors).toEqual({ Q3: '#aa0000', Q1: '#000001', Q2: '#000002' })
  })
})

describe('the chart palette (ADR 0031)', () => {
  it('gives each of the 15 GHG Protocol categories a colour of its own, in both modes', () => {
    const categories = Array.from({ length: 15 }, (_, i) => ({
      code: `C${i + 1}`,
      emission: String(15 - i),
    }))
    for (const dark of [false, true]) {
      const root = document.createElement('div')
      root.classList.toggle('dark', dark)
      const theme = scopeTheme(readChartTheme(root), 'scope3')
      const colors = donutColors([categories], null, theme)
      expect(colors.C1).toBe(theme.scopes.scope3)
      expect(new Set(Object.values(colors)).size).toBe(15)
      expect(Object.values(colors)).not.toContain(theme.other)
    }
  })
})

describe('questionColors', () => {
  const year = (value: string) => Array.from({ length: 12 }, () => value)

  it('ranks the whole period, so one year or one question keeps its colour', () => {
    const cells = { Q1: year('1'), Q2: year('3'), Q3: year('0') }
    expect(questionColors(1, cells, null, THEME)).toMatchObject({
      Q2: THEME.lead,
      Q1: THEME.steps[0],
      total: THEME.lead,
    })
  })

  it('ranks the baseline when the period is empty', () => {
    expect(questionColors(1, {}, { Q3: year('1') }, THEME)).toMatchObject({ Q3: THEME.lead })
  })
})
