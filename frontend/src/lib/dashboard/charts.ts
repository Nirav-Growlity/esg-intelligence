/** The dashboard's chart data and ECharts options (dashboard.md C5, C6, C9). Pure, so they are
 * tested without a canvas; `components/charts/echart.tsx` draws them. */
import type { EChartsCoreOption } from 'echarts/core'

import type { ChartTheme } from '@/components/charts/theme'

import type { DashboardFormat } from './format'
import { toNumber } from './format'
import type { Scope1Mode, Scope2Mode, YearType } from './filters'

type Cells = Record<string, string[] | undefined>

// Chart cells exist for these codes only (C5). Q19 is drawn in the Scope 2 breakdown but is not
// part of its total (Dashboard.tsx:566).
const SCOPES = {
  1: { codes: ['Q1', 'Q2', 'Q3'], total: ['Q1', 'Q2', 'Q3'] },
  2: { codes: ['Q4', 'Q5', 'Q19'], total: ['Q4', 'Q5'] },
} as const

/** Calendar month indexes in display order: April to March for a financial year (:528). */
export function monthIndexes(yearType: YearType): number[] {
  const start = yearType === 'FY' ? 3 : 0
  return Array.from({ length: 12 }, (_, i) => (i + start) % 12)
}

export interface ChartSeries {
  /** `total` or a question code. */
  key: string
  /** The categorical slot: each code keeps its own whatever else is shown. */
  slot: number
  values: number[]
}

export function scopeSeries(
  scope: 1 | 2,
  cells: Cells,
  mode: Scope1Mode | Scope2Mode,
  yearType: YearType,
): ChartSeries[] {
  const { codes, total } = SCOPES[scope]
  const months = monthIndexes(yearType)
  const cell = (code: string, month: number) => toNumber(cells[code]?.[month])
  const series = (code: string): ChartSeries => ({
    key: code,
    slot: (codes as readonly string[]).indexOf(code),
    values: months.map((m) => cell(code, m)),
  })
  if (mode === 'total') {
    return [
      {
        key: 'total',
        slot: 0,
        values: months.map((m) => total.reduce((sum, code) => sum + cell(code, m), 0)),
      },
    ]
  }
  if (mode === 'breakdown') return codes.map(series)
  return (codes as readonly string[]).includes(mode) ? [series(mode)] : []
}

/** The year a month slot is labelled with in the tooltip (:537-549): the picked calendar year;
 * on an all-years chart (baseline) the FY's second year from January, or the Timeframe's span. */
export function slotYear(
  slot: number,
  yearType: YearType,
  window: { fromYear: number; toYear: number },
  picked: number | null,
): string {
  if (picked !== null) return String(picked)
  if (yearType === 'FY') return String(slot >= 9 ? window.fromYear + 1 : window.fromYear)
  if (yearType === 'TIMEFRAME' && window.fromYear !== window.toYear) {
    return `${window.fromYear} - ${window.toYear}`
  }
  return String(window.fromYear)
}

/** Nothing to draw: every value of every series is 0. A negative value is data (A9). */
export function isEmpty(series: ChartSeries[]): boolean {
  return series.every((s) => s.values.every((v) => v === 0))
}

/** ADR 0028: the series with the largest total leads in the accent, the rest take the theme's
 * steps by size; equal totals keep their order. Nothing above 0 never leads. */
export function rankedColors(series: ChartSeries[], theme: ChartTheme): Record<string, string> {
  const total = (s: ChartSeries) => s.values.reduce((sum, v) => sum + v, 0)
  const ranked = series
    .map((s, index) => ({ key: s.key, total: total(s), index }))
    .sort((a, b) => b.total - a.total || a.index - b.index)
  const lead = ranked[0]?.total > 0
  return Object.fromEntries(
    ranked.map((s, rank) => {
      const step = lead ? rank - 1 : rank
      return [s.key, step < 0 ? theme.lead : (theme.steps[step] ?? theme.other)]
    }),
  )
}

/** One colour per question of a scope for every chart on the page and in the PDF, ranked over the
 * whole period, or over the baseline when the period is empty (ADR 0031). */
export function questionColors(
  scope: 1 | 2,
  current: Cells,
  baseline: Cells | null,
  theme: ChartTheme,
): Record<string, string> {
  const series = (cells: Cells) => scopeSeries(scope, cells, 'breakdown', 'CY')
  const now = series(current)
  const ranked = rankedColors(isEmpty(now) && baseline ? series(baseline) : now, theme)
  return { ...ranked, total: theme.lead }
}

/** A clean upper bound, so a current chart and its baseline share one scale. */
export function niceCeil(value: number): number | undefined {
  if (!(value > 0)) return undefined
  const magnitude = 10 ** Math.floor(Math.log10(value))
  const step = [1, 2, 2.5, 5, 10].find((s) => s * magnitude >= value) ?? 10
  return step * magnitude
}

export function sharedMax(...groups: ChartSeries[][]): number | undefined {
  let max = 0
  for (const group of groups)
    for (const s of group) for (const v of s.values) max = Math.max(max, v)
  return niceCeil(max)
}

const escape = (value: string) =>
  value.replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c] ?? c,
  )

/** `#rrggbb` with an alpha. */
export function withAlpha(hex: string, alpha: number): string {
  const n = Number.parseInt(hex.slice(1, 7), 16)
  return `rgba(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}, ${alpha})`
}

/** A top-to-bottom fill: the hue at `top` opacity fading to `bottom`. */
function fade(color: string, top: number, bottom: number) {
  return {
    type: 'linear',
    x: 0,
    y: 0,
    x2: 0,
    y2: 1,
    colorStops: [
      { offset: 0, color: withAlpha(color, top) },
      { offset: 1, color: withAlpha(color, bottom) },
    ],
  }
}

const swatch = (color: string) =>
  `<span style="display:inline-block;width:8px;height:8px;border-radius:2px;margin-right:6px;background:${color}"></span>`

function tooltipBase(theme: ChartTheme) {
  return {
    backgroundColor: theme.tooltip.background,
    borderColor: theme.tooltip.border,
    borderWidth: 1,
    padding: [8, 10],
    textStyle: { color: theme.tooltip.ink, fontFamily: theme.font, fontSize: 12 },
    extraCssText: 'border-radius:10px;box-shadow:0 6px 16px rgb(0 0 0 / 0.08);',
  }
}

interface AxisParam {
  dataIndex: number
  seriesId?: string
  seriesName: string
  value: number
  color: string | { colorStops?: { color: string }[] }
}

/** A gradient fill's first stop, for the tooltip swatch. */
const solid = (color: AxisParam['color']) =>
  typeof color === 'string' ? color : (color.colorStops?.[0]?.color ?? '')

export interface MonthlyChartInput {
  kind: 'bar' | 'area'
  series: ChartSeries[]
  /** Series names by key. */
  names: Record<string, string>
  /** Axis labels (short month names) and tooltip titles ("April (2025)"), one per slot. */
  months: string[]
  titles: string[]
  theme: ChartTheme
  format: DashboardFormat
  yMax?: number
  /** Colours by series key; ranked from these series when not given. A baseline chart takes its
   * current chart's colours, so one series keeps one colour across both. */
  colors?: Record<string, string>
  /** Off for a card that names the series itself; on for two series or more when not given. */
  legend?: boolean
  /** Stacks the series, so their top edge is the total, which the tooltip names. The keys in
   * `apart` stand from zero on their own and are not in it. */
  stack?: { total: string; apart: readonly string[] }
}

/** Room for the axis names inside these margins. Without the mode the chart fits them to its
 * own edge, by a height that leaves out the tails of "May" and "Sep". */
const plotRoom = (top: number, right = 8) => ({
  outerBoundsMode: 'same',
  left: 4,
  right,
  top,
  bottom: 4,
})

const legendRow = (theme: ChartTheme) => ({
  show: true,
  top: 0,
  left: 0,
  icon: 'roundRect',
  itemWidth: 10,
  itemHeight: 10,
  itemGap: 16,
  textStyle: { color: theme.mutedInk, fontSize: 12 },
})

/** A month's series with their amounts, then their total under a line, then what is in no total. */
function monthTooltip(
  params: AxisParam[],
  titles: string[],
  theme: ChartTheme,
  format: DashboardFormat,
  total?: { name: string; value: number },
  apart: AxisParam[] = [],
): string {
  const row = (color: string, name: string, value: number) =>
    `<div style="display:flex;align-items:center;gap:12px;justify-content:space-between">` +
    `<span>${color ? swatch(color) : ''}${escape(name)}</span>` +
    `<span style="white-space:nowrap;font-variant-numeric:tabular-nums;font-weight:500">${escape(format.chart(value))}</span></div>`
  const rows = (list: AxisParam[]) =>
    list.map((p) => row(solid(p.color), p.seriesName, p.value)).join('')
  const divider = `<div style="margin:4px 0;border-top:1px solid ${theme.tooltip.border}"></div>`
  return (
    // A phone's width less the page's and the card's edges: a longer name takes a second line.
    `<div style="max-width:calc(100vw - 88px);white-space:normal">` +
    `<div style="margin-bottom:4px;color:${theme.mutedInk}">${escape(titles[[...params, ...apart][0]?.dataIndex ?? 0] ?? '')}</div>` +
    rows(params) +
    (total && params.length > 0 ? divider + row('', total.name, total.value) : '') +
    rows(apart) +
    `</div>`
  )
}

/** Scope 1 (bars), Scope 2 (areas) and Scope 3 (bars) by month. */
export function monthlyOption(input: MonthlyChartInput): EChartsCoreOption {
  const { kind, series, names, months, titles, theme, format, yMax } = input
  const colors = input.colors ?? rankedColors(series, theme)
  const legend = input.legend ?? series.length > 1
  const { stack } = input
  const stacked = (key: string | undefined) => !!stack && !stack.apart.includes(key ?? '')
  const top = series.filter((s) => stacked(s.key)).at(-1)?.key
  return {
    textStyle: { fontFamily: theme.font, color: theme.mutedInk },
    // An area's last month stands on the edge, so half of its name needs the room.
    grid: plotRoom(legend ? 32 : 12, kind === 'area' ? 16 : 8),
    legend: legend ? legendRow(theme) : { show: false },
    tooltip: {
      ...tooltipBase(theme),
      trigger: 'axis',
      // Inside the chart, or a phone's screen cuts it off.
      confine: true,
      axisPointer:
        kind === 'bar'
          ? { type: 'shadow', shadowStyle: { color: theme.grid, opacity: 0.5 } }
          : { type: 'line', lineStyle: { color: theme.axis, width: 1 } },
      formatter: (params: AxisParam[]) => {
        if (!stack) return monthTooltip(params, titles, theme, format)
        const parts = params.filter((p) => stacked(p.seriesId))
        const value = parts.reduce((sum, p) => sum + p.value, 0)
        const apart = params.filter((p) => !stacked(p.seriesId))
        return monthTooltip(parts, titles, theme, format, { name: stack.total, value }, apart)
      },
    },
    xAxis: {
      type: 'category',
      data: months,
      boundaryGap: kind === 'bar',
      axisTick: { show: false },
      axisLine: { lineStyle: { color: theme.axis } },
      axisLabel: { color: theme.mutedInk, fontSize: 11, interval: 0, hideOverlap: true },
    },
    yAxis: {
      type: 'value',
      // null, not undefined: the chart merges updates, and only null clears a previous bound.
      max: yMax ?? null,
      splitNumber: 4,
      splitLine: { lineStyle: { color: theme.grid } },
      axisLabel: {
        color: theme.mutedInk,
        fontSize: 11,
        formatter: (v: number) => format.axis(v),
      },
    },
    series: series.map((s) => {
      const color = colors[s.key] ?? theme.other
      const inStack = stacked(s.key)
      // The id lets ECharts morph a series in place when the filters change (ADR 0028).
      return kind === 'bar'
        ? {
            id: s.key,
            type: 'bar',
            name: names[s.key] ?? s.key,
            stack: inStack ? 'scope' : undefined,
            data: s.values,
            barMaxWidth: 24,
            barGap: '12%',
            itemStyle: inStack
              ? {
                  color: fade(color, 1, 0.75),
                  // A surface hairline between segments keeps them apart.
                  borderColor: theme.surface,
                  borderWidth: 1,
                  borderRadius: s.key === top ? [4, 4, 0, 0] : 0,
                }
              : { color: fade(color, 1, 0.6), borderRadius: [4, 4, 0, 0] },
            emphasis: { disabled: true },
          }
        : {
            id: s.key,
            type: 'line',
            name: names[s.key] ?? s.key,
            stack: inStack ? 'scope' : undefined,
            data: s.values,
            smooth: true,
            smoothMonotone: 'x',
            // One month alone has no line to draw, only its point.
            showSymbol: s.values.length === 1,
            symbol: 'circle',
            symbolSize: 8,
            itemStyle: { color, borderColor: theme.surface, borderWidth: 2 },
            lineStyle: { color, width: 2, cap: 'round', join: 'round' },
            areaStyle: { color: fade(color, 0.22, 0) },
            emphasis: { disabled: true },
          }
    }),
  }
}

export interface Category {
  code: string
  emission: string
}

export interface DonutRow {
  code: string
  name: string
  value: number
  color: string
}

/** C9: categories with a value above 0, largest first, each with a colour of its own. */
export function donutData(
  categories: Category[],
  name: (code: string) => string,
  theme: ChartTheme,
  /** Colours by code from the current period, so a baseline donut matches it (ADR 0028). */
  given: Partial<Record<string, string>> = {},
): { rows: DonutRow[]; total: number } {
  // A category the current period lacks takes the next colour nobody uses.
  const spare = [theme.lead, ...theme.steps].filter((c) => !Object.values(given).includes(c))
  const rows: DonutRow[] = categories
    .map((c) => ({ code: c.code, value: toNumber(c.emission) }))
    .filter((c) => c.value > 0)
    .sort((a, b) => b.value - a.value)
    .map((c) => ({
      ...c,
      name: name(c.code),
      color: given[c.code] ?? spare.shift() ?? theme.other,
    }))
  return { rows, total: rows.reduce((sum, r) => sum + r.value, 0) }
}

/** One colour per category for every donut of a card (ADR 0028), ranked over the current
 * period's lists summed, or over the baseline when the current period has nothing above 0. */
export function donutColors(
  current: Category[][],
  baseline: Category[] | null,
  theme: ChartTheme,
): Record<string, string> {
  const summed = new Map<string, number>()
  for (const list of current)
    for (const c of list) summed.set(c.code, (summed.get(c.code) ?? 0) + toNumber(c.emission))
  const merged = [...summed].map(([code, value]) => ({ code, emission: String(value) }))
  const source = merged.some((c) => toNumber(c.emission) > 0) ? merged : (baseline ?? [])
  const colors = (list: Category[], given?: Record<string, string>) =>
    Object.fromEntries(
      donutData(list, (code) => code, theme, given).rows.map((r) => [r.code, r.color]),
    )
  const ranked = colors(source)
  // A category only the baseline has gets its own colour too.
  return { ...colors(baseline ?? [], ranked), ...ranked }
}

interface ItemParam {
  name: string
  value: number
  color: string
}

/** The Scope 3 donut: total in the centre, name, value and share on hover; a grey ring with
 * "No Data" and no tooltip when nothing is above 0 (PieChartWithLabels.tsx:99). */
export function donutOption(input: {
  slices: DonutRow[]
  total: number
  unit: string
  noData: string
  theme: ChartTheme
  format: DashboardFormat
  /** What the centre says instead of the total. */
  centre?: string
}): EChartsCoreOption {
  const { slices, total, unit, noData, theme, format, centre } = input
  const empty = slices.length === 0
  return {
    textStyle: { fontFamily: theme.font },
    title: {
      text: empty ? noData : (centre ?? format.pie(total)),
      subtext: empty ? '' : unit,
      left: 'center',
      top: 'middle',
      itemGap: 2,
      textStyle: { color: theme.ink, fontSize: empty ? 13 : 20, fontWeight: 500 },
      subtextStyle: { color: theme.mutedInk, fontSize: 12 },
    },
    tooltip: empty
      ? { show: false }
      : {
          ...tooltipBase(theme),
          show: true,
          trigger: 'item',
          formatter: (p: ItemParam) =>
            `<div style="margin-bottom:4px">${swatch(p.color)}${escape(p.name)}</div>` +
            `<div style="display:flex;gap:12px;justify-content:space-between;font-variant-numeric:tabular-nums">` +
            `<span style="font-weight:500">${escape(format.pie(p.value))}</span>` +
            `<span style="color:${theme.mutedInk}">${escape(format.pieShare(p.value, total))}</span></div>`,
        },
    series: [
      {
        id: 'share',
        type: 'pie',
        radius: ['70%', '88%'],
        center: ['50%', '50%'],
        silent: empty,
        avoidLabelOverlap: false,
        label: { show: false },
        labelLine: { show: false },
        padAngle: empty ? 0 : 1.5,
        // Small categories stay visible beside a dominant one; the list has the exact shares.
        minAngle: empty ? 0 : 4,
        itemStyle: { borderWidth: 0, borderRadius: 6 },
        emphasis: { scale: true, scaleSize: 4 },
        data: empty
          ? [{ name: noData, value: 1, itemStyle: { color: theme.empty } }]
          : slices.map((s) => ({ name: s.name, value: s.value, itemStyle: { color: s.color } })),
      },
    ],
  }
}

// ADR 0031: per-scope cells, the window's months in order, the stacked total, sparklines and the
// breakdown Sankey. These add charts only; every figure comes from the same totals. The chart
// merges updates (ADR 0028), so each builder sets every key it uses.

export type ScopeKey = 'scope1' | 'scope2' | 'scope3Defra' | 'scope3Protocol'

export interface WindowMonth {
  year: number
  /** 1 to 12. */
  month: number
}

/** Every month of the window, oldest first. */
export function windowMonths(window: {
  fromYear: number
  fromMonth: number
  toYear: number
  toMonth: number
}): WindowMonth[] {
  const months: WindowMonth[] = []
  let year = window.fromYear
  let month = window.fromMonth
  while (year < window.toYear || (year === window.toYear && month <= window.toMonth)) {
    months.push({ year, month })
    month += 1
    if (month > 12) {
      month = 1
      year += 1
    }
  }
  return months
}

interface ScopePeriod {
  window: { fromYear: number; fromMonth: number; toYear: number; toMonth: number }
  years: { year: number; scopeMonthly: Record<string, string[] | undefined> }[]
}

/** One scope's value for each month of the window, oldest first. */
export function scopeTrend(period: ScopePeriod, key: ScopeKey): number[] {
  return windowMonths(period.window).map(({ year, month }) =>
    toNumber(period.years.find((y) => y.year === year)?.scopeMonthly[key]?.[month - 1]),
  )
}

export interface ScopeTrends {
  scope1: number[]
  scope2: number[]
  scope3: number[]
  total: number[]
}

/** Scope 1, 2 and the shown Scope 3 method, month by month; their sum is the shown total. */
export function scopeTrends(period: ScopePeriod, protocol: boolean): ScopeTrends {
  const scope1 = scopeTrend(period, 'scope1')
  const scope2 = scopeTrend(period, 'scope2')
  const scope3 = scopeTrend(period, protocol ? 'scope3Protocol' : 'scope3Defra')
  return { scope1, scope2, scope3, total: scope1.map((v, i) => v + scope2[i] + scope3[i]) }
}

/** A KPI card's line: no axes, no tooltip; the card states the figure. */
export function sparklineOption(values: number[], color: string): EChartsCoreOption {
  return {
    grid: { left: 0, right: 0, top: 4, bottom: 2 },
    xAxis: { type: 'category', show: false, boundaryGap: false },
    yAxis: { type: 'value', show: false, scale: false },
    tooltip: { show: false },
    legend: { show: false },
    series: [
      {
        id: 'trend',
        type: 'line',
        data: values,
        smooth: true,
        smoothMonotone: 'x',
        silent: true,
        showSymbol: values.length === 1,
        symbolSize: 6,
        lineStyle: { color, width: 2, cap: 'round', join: 'round' },
        itemStyle: { color },
        areaStyle: { color: fade(color, 0.24, 0) },
      },
    ],
  }
}

export interface StackedInput {
  trends: Omit<ScopeTrends, 'total'>
  names: { scope1: string; scope2: string; scope3: string; total: string }
  /** Axis labels and tooltip titles, one per month of the window. */
  months: string[]
  titles: string[]
  theme: ChartTheme
  format: DashboardFormat
  yMax?: number
}

const STACK = ['scope1', 'scope2', 'scope3'] as const

/** All scopes by month, stacked in scope order, with the month's total in the tooltip. */
export function stackedOption(input: StackedInput): EChartsCoreOption {
  const { trends, names, months, titles, theme, format, yMax } = input
  return {
    textStyle: { fontFamily: theme.font, color: theme.mutedInk },
    grid: plotRoom(32),
    legend: legendRow(theme),
    tooltip: {
      ...tooltipBase(theme),
      trigger: 'axis',
      confine: true,
      axisPointer: { type: 'shadow', shadowStyle: { color: theme.grid, opacity: 0.5 } },
      formatter: (params: AxisParam[]) => {
        const index = params[0]?.dataIndex ?? 0
        const value = STACK.reduce((sum, k) => sum + (trends[k][index] ?? 0), 0)
        return monthTooltip(params, titles, theme, format, { name: names.total, value })
      },
    },
    xAxis: {
      type: 'category',
      data: months,
      axisTick: { show: false },
      axisLine: { lineStyle: { color: theme.axis } },
      axisLabel: { color: theme.mutedInk, fontSize: 11, hideOverlap: true },
    },
    yAxis: {
      type: 'value',
      max: yMax ?? null,
      splitNumber: 4,
      splitLine: { lineStyle: { color: theme.grid } },
      axisLabel: { color: theme.mutedInk, fontSize: 11, formatter: (v: number) => format.axis(v) },
    },
    series: STACK.map((key) => ({
      id: key,
      type: 'bar',
      name: names[key],
      stack: 'scopes',
      data: trends[key],
      barMaxWidth: 28,
      // A surface hairline between segments keeps them apart.
      itemStyle: {
        color: fade(theme.scopes[key], 1, 0.75),
        borderColor: theme.surface,
        borderWidth: 1,
        borderRadius: key === 'scope3' ? [4, 4, 0, 0] : 0,
      },
      emphasis: { focus: 'series' },
    })),
  }
}

/** The tallest stacked month, for a shared scale. */
export function stackedMax(...groups: StackedInput['trends'][]): number | undefined {
  let max = 0
  for (const t of groups)
    t.scope1.forEach((v, i) => {
      max = Math.max(max, v + (t.scope2[i] ?? 0) + (t.scope3[i] ?? 0))
    })
  return niceCeil(max)
}

export interface FlowScope {
  key: 'scope1' | 'scope2' | 'scope3'
  name: string
  /** The scope's own total, as the KPI card shows it. */
  total: number
  /** Questions or categories by code; only those above 0 are drawn. */
  parts: { code: string; name: string; value: number; color?: string }[]
  /** Names what the parts leave out of the total, if anything above 0. */
  otherName: string
}

/** What a flow chart draws. A node with a total is named beside its bar, with the total. */
export interface FlowData {
  nodes: { id: string; name: string; color?: string; total?: number; scope?: FlowScope['key'] }[]
  links: { source: string; target: string; value: number; sourceName: string; targetName: string }[]
}

/** Scopes above 0 flowing into their questions or categories. A scope's parts that fall short of
 * its total (C5 cells skip other codes) flow into its own "Other". Node ids are scope and code, so
 * names that repeat never merge two nodes. */
export function sankeyData(scopes: FlowScope[]): FlowData {
  const nodes: FlowData['nodes'] = []
  const links: FlowData['links'] = []
  for (const scope of scopes) {
    if (!(scope.total > 0)) continue
    const source = scope.key
    nodes.push({ id: source, name: scope.name, scope: scope.key, total: scope.total })
    const parts = scope.parts.filter((p) => p.value > 0)
    const rest = scope.total - parts.reduce((sum, p) => sum + p.value, 0)
    // Below half a display unit the remainder is float noise and would show as 0.00.
    if (rest >= 0.005) parts.push({ code: 'other', name: scope.otherName, value: rest })
    for (const part of parts) {
      const target = `${scope.key}:${part.code}`
      nodes.push({ id: target, name: part.name, scope: scope.key, color: part.color })
      links.push({
        source,
        target,
        value: part.value,
        sourceName: scope.name,
        targetName: part.name,
      })
    }
  }
  return { nodes, links }
}

interface SankeyParam {
  dataType: 'node' | 'edge'
  name: string
  value: number
  data: { name?: string; sourceName?: string; targetName?: string; total?: number }
}

export function sankeyOption(input: {
  data: FlowData
  noData: string
  theme: ChartTheme
  format: DashboardFormat
}): EChartsCoreOption {
  const { data, noData, theme, format } = input
  const empty = data.links.length === 0
  return {
    textStyle: { fontFamily: theme.font },
    title: {
      show: empty,
      text: noData,
      left: 'center',
      top: 'middle',
      textStyle: { color: theme.mutedInk, fontSize: 13, fontWeight: 500 },
    },
    tooltip: {
      ...tooltipBase(theme),
      show: !empty,
      trigger: 'item',
      formatter: (p: SankeyParam) => {
        const title =
          p.dataType === 'edge' ? `${p.data.sourceName ?? ''} → ${p.data.targetName ?? ''}` : p.name
        const value = p.dataType === 'node' && p.data.total !== undefined ? p.data.total : p.value
        return (
          `<div style="margin-bottom:4px">${escape(title)}</div>` +
          `<div style="font-variant-numeric:tabular-nums;font-weight:500">${escape(format.chart(value))}</div>`
        )
      },
    },
    series: empty
      ? []
      : [
          {
            id: 'flow',
            type: 'sankey',
            left: 4,
            right: 180,
            top: 8,
            bottom: 8,
            nodeWidth: 10,
            // Near-zero nodes are spaced by the gap alone, so it must fit a label.
            nodeGap: 12,
            nodeAlign: 'left',
            layoutIterations: 0,
            draggable: false,
            emphasis: { focus: 'adjacency' },
            // Long category names end in an ellipsis inside the reserved right margin.
            label: {
              color: theme.ink,
              fontSize: 11,
              fontFamily: theme.font,
              width: 168,
              overflow: 'truncate',
              // ECharts labels a node with its id when it has one.
              formatter: (p: SankeyParam) => p.data.name ?? p.name,
            },
            lineStyle: { color: 'gradient', opacity: 0.35, curveness: 0.5 },
            data: data.nodes.map((n) => ({
              id: n.id,
              name: n.name,
              total: n.total,
              itemStyle: {
                color: n.color ?? (n.scope ? theme.scopes[n.scope] : theme.other),
                borderWidth: 0,
                borderRadius: 3,
              },
              label:
                n.total === undefined
                  ? undefined
                  : {
                      position: 'insideLeft',
                      offset: [14, 0],
                      formatter: () => `{name|${n.name}}  {value|${format.chart(n.total ?? 0)}}`,
                      rich: {
                        name: { color: theme.ink, fontWeight: 500, fontSize: 12 },
                        value: { color: theme.mutedInk, fontSize: 11 },
                      },
                    },
            })),
            links: data.links,
          },
        ],
  }
}
