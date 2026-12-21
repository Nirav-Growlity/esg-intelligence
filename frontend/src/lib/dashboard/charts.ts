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

/** ADR 0028: the series with the largest total leads in the accent, the rest take the neutral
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
  seriesName: string
  value: number
  color: string
}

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
}

/** Scope 1 (bars) and Scope 2 (areas) by month. */
export function monthlyOption(input: MonthlyChartInput): EChartsCoreOption {
  const { kind, series, names, months, titles, theme, format, yMax } = input
  const colors = input.colors ?? rankedColors(series, theme)
  const legend = series.length > 1
  return {
    textStyle: { fontFamily: theme.font, color: theme.mutedInk },
    grid: { left: 4, right: 8, top: legend ? 32 : 12, bottom: 4 },
    legend: legend
      ? {
          show: true,
          top: 0,
          left: 0,
          icon: 'roundRect',
          itemWidth: 10,
          itemHeight: 10,
          itemGap: 16,
          textStyle: { color: theme.mutedInk, fontSize: 12 },
        }
      : { show: false },
    tooltip: {
      ...tooltipBase(theme),
      trigger: 'axis',
      axisPointer:
        kind === 'bar'
          ? { type: 'shadow', shadowStyle: { color: theme.grid, opacity: 0.5 } }
          : { type: 'line', lineStyle: { color: theme.axis, width: 1 } },
      formatter: (params: AxisParam[]) => {
        const rows = params
          .map(
            (p) =>
              `<div style="display:flex;align-items:center;gap:12px;justify-content:space-between">` +
              `<span>${swatch(p.color)}${escape(p.seriesName)}</span>` +
              `<span style="font-variant-numeric:tabular-nums;font-weight:500">${escape(format.chart(p.value))}</span></div>`,
          )
          .join('')
        const title = titles[params[0]?.dataIndex ?? 0] ?? ''
        return `<div style="margin-bottom:4px;color:${theme.mutedInk}">${escape(title)}</div>${rows}`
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
      // The id lets ECharts morph a series in place when the filters change (ADR 0028).
      return kind === 'bar'
        ? {
            id: s.key,
            type: 'bar',
            name: names[s.key] ?? s.key,
            data: s.values,
            barMaxWidth: 24,
            barGap: '12%',
            itemStyle: { color, borderRadius: [4, 4, 0, 0] },
            emphasis: { disabled: true },
          }
        : {
            id: s.key,
            type: 'line',
            name: names[s.key] ?? s.key,
            data: s.values,
            smooth: true,
            smoothMonotone: 'x',
            showSymbol: false,
            symbol: 'circle',
            symbolSize: 8,
            itemStyle: { color, borderColor: theme.surface, borderWidth: 2 },
            lineStyle: { color, width: 2, cap: 'round', join: 'round' },
            areaStyle: { color, opacity: 0.1 },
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
  /** Null for the folded "Other" slice. */
  code: string | null
  name: string
  value: number
  color: string
}

// Eight hues at most (dataviz): past eight categories the smallest fold into "Other".
const MAX_SLICES = 8

/** C9: categories with a value above 0, largest first, each with its colour; the slices fold the
 * tail into "Other" when there are more than eight. */
export function donutData(
  categories: Category[],
  name: (code: string) => string,
  otherName: string,
  theme: ChartTheme,
  /** Colours by code from the current period, so a baseline donut matches it (ADR 0028). */
  given?: Record<string, string>,
): { rows: DonutRow[]; slices: DonutRow[]; total: number } {
  const positive = categories
    .map((c) => ({ code: c.code, value: toNumber(c.emission) }))
    .filter((c) => c.value > 0)
    .sort((a, b) => b.value - a.value)
  const kept = positive.length > MAX_SLICES ? MAX_SLICES - 1 : positive.length
  const own = (i: number) =>
    i === 0 ? theme.lead : i < kept ? (theme.steps[i - 1] ?? theme.other) : theme.other
  // A category the current period lacks, or folded into "Other", takes the next step nobody uses.
  const spare = theme.steps.filter((c) => !Object.values(given ?? {}).includes(c))
  const rows: DonutRow[] = positive.map((c, i) => ({
    code: c.code,
    name: name(c.code),
    value: c.value,
    color: !given
      ? own(i)
      : i >= kept
        ? theme.other
        : c.code in given && given[c.code] !== theme.other
          ? given[c.code]
          : (spare.shift() ?? theme.other),
  }))
  const slices = rows.slice(0, kept)
  if (rows.length > kept) {
    slices.push({
      code: null,
      name: otherName,
      value: rows.slice(kept).reduce((sum, r) => sum + r.value, 0),
      color: theme.other,
    })
  }
  return { rows, slices, total: rows.reduce((sum, r) => sum + r.value, 0) }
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
  const { rows } = donutData(source, (code) => code, '', theme)
  return Object.fromEntries(rows.map((r) => [r.code ?? '', r.color]))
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
}): EChartsCoreOption {
  const { slices, total, unit, noData, theme, format } = input
  const empty = slices.length === 0
  return {
    textStyle: { fontFamily: theme.font },
    title: {
      text: empty ? noData : format.pie(total),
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
        radius: ['66%', '88%'],
        center: ['50%', '50%'],
        silent: empty,
        avoidLabelOverlap: false,
        label: { show: false },
        labelLine: { show: false },
        itemStyle: { borderColor: theme.surface, borderWidth: 2, borderRadius: 3 },
        emphasis: { scale: true, scaleSize: 4 },
        data: empty
          ? [{ name: noData, value: 1, itemStyle: { color: theme.empty } }]
          : slices.map((s) => ({ name: s.name, value: s.value, itemStyle: { color: s.color } })),
      },
    ],
  }
}
