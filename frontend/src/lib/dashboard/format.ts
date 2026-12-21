/** The dashboard's display rounding (dashboard.md C8). Amounts arrive as exact decimal strings;
 * rounding happens here only, per the reader's locale. */
import { useMemo } from 'react'
import { useLocale } from 'use-intl'

const formatters = new Map<string, Intl.NumberFormat>()

function nf(locale: string, options: Intl.NumberFormatOptions) {
  const key = `${locale}|${JSON.stringify(options)}`
  let formatter = formatters.get(key)
  if (!formatter) {
    formatter = new Intl.NumberFormat(locale, options)
    formatters.set(key, formatter)
  }
  return formatter
}

const FIXED_2 = { minimumFractionDigits: 2, maximumFractionDigits: 2 }

export const toNumber = (value: string | number | null | undefined) => {
  const n = typeof value === 'number' ? value : Number(value ?? 0)
  return Number.isFinite(n) ? n : 0
}

/** KPI figure: two decimals; zero or below shows `0` (Dashboard.tsx:739). */
export function kpiAmount(value: number, locale: string): string {
  return value > 0 ? nf(locale, FIXED_2).format(Number(value.toFixed(2))) : '0'
}

/** Share of the displayed total, two decimals; `0.00%` when the total is zero or below (:714). */
export function kpiShare(value: number, total: number, locale: string): string {
  const ratio = total > 0 ? Number(((value / total) * 100).toFixed(2)) / 100 : 0
  return nf(locale, { style: 'percent', ...FIXED_2 }).format(ratio)
}

/** Donut and its list: at most two decimals; under 0.01 four (PieChartWithLabels.tsx:35). */
export function pieAmount(value: number, locale: string): string {
  if (value > 0 && value < 0.01) {
    return nf(locale, { minimumFractionDigits: 4, maximumFractionDigits: 4 }).format(value)
  }
  return nf(locale, { maximumFractionDigits: 2 }).format(value)
}

/** Donut share: one decimal; below 0.01 % shows `<0.01%` (:112). */
export function pieShare(value: number, total: number, locale: string): string {
  const percent = (options: Intl.NumberFormatOptions, ratio: number) =>
    nf(locale, { style: 'percent', ...options }).format(ratio)
  if (total <= 0) return percent({ maximumFractionDigits: 0 }, 0)
  const ratio = value / total
  if (ratio * 100 < 0.01 && value > 0) return `<${percent(FIXED_2, 0.0001)}`
  return percent({ minimumFractionDigits: 1, maximumFractionDigits: 1 }, ratio)
}

/** Bar and area tooltips: two decimals, sign kept (negative rows are summed, A9). */
export function chartAmount(value: number, locale: string): string {
  return nf(locale, FIXED_2).format(value)
}

/** Value-axis ticks: whole under 10,000, compact from there (0 / 10K / 20K). */
export function axisAmount(value: number, locale: string): string {
  return Math.abs(value) >= 10_000
    ? nf(locale, { notation: 'compact', maximumFractionDigits: 1 }).format(value)
    : nf(locale, { maximumFractionDigits: 2 }).format(value)
}

/** Change of a KPI against the baseline (ADR 0028), as a ratio. Compared as the cards show the
 * figures, where zero or below reads 0; none when the baseline shows 0. */
export function changeRatio(current: number, baseline: number): number | null {
  // The figures as the cards show them (two decimals, 0 or below as 0), and the ratio as shown
  // (0.1 %), so a change that reads 0.0 % is no change, not a rise or a fall.
  const shown = (value: number) => Math.max(Number(value.toFixed(2)), 0)
  if (!(shown(baseline) > 0)) return null
  const ratio = Math.round((shown(current) / shown(baseline) - 1) * 1000) / 1000
  return ratio === 0 ? 0 : ratio
}

export function changeAmount(ratio: number, locale: string): string {
  return nf(locale, {
    style: 'percent',
    signDisplay: 'exceptZero',
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  }).format(ratio)
}

export interface DashboardFormat {
  locale: string
  kpi: (value: number) => string
  share: (value: number, total: number) => string
  pie: (value: number) => string
  pieShare: (value: number, total: number) => string
  chart: (value: number) => string
  axis: (value: number) => string
  change: (ratio: number) => string
}

export function dashboardFormat(locale: string): DashboardFormat {
  return {
    locale,
    kpi: (v) => kpiAmount(v, locale),
    share: (v, t) => kpiShare(v, t, locale),
    pie: (v) => pieAmount(v, locale),
    pieShare: (v, t) => pieShare(v, t, locale),
    chart: (v) => chartAmount(v, locale),
    axis: (v) => axisAmount(v, locale),
    change: (r) => changeAmount(r, locale),
  }
}

export function useDashboardFormat(): DashboardFormat {
  const locale = useLocale()
  return useMemo(() => dashboardFormat(locale), [locale])
}
