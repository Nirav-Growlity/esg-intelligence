import { useMemo } from 'react'
import { useFormatter, useTranslations } from 'use-intl'

import type { DashboardPeriod } from '@/api/generated/model'
import { EChart } from '@/components/charts/echart'
import { scopeTheme, useChartTheme } from '@/components/charts/theme'
import { SimpleSelect } from '@/components/simple-select'
import {
  monthIndexes,
  isEmpty,
  monthlyOption,
  rankedColors,
  scopeSeries,
  sharedMax,
  slotYear,
} from '@/lib/dashboard/charts'
import {
  type Filters,
  SCOPE1_MODES,
  SCOPE2_MODES,
  type Scope1Mode,
  type Scope2Mode,
} from '@/lib/dashboard/filters'
import { useDashboardFormat } from '@/lib/dashboard/format'

import { ChartCard, ChartYear } from './chart-card'

type Mode = Scope1Mode | Scope2Mode

/** Scope 1 (bars) or Scope 2 (areas) by month, with the view and year pickers (S1 items 2-3). */
export function MonthlyCard({
  scope,
  current,
  baseline,
  baselineTitle,
  filters,
  years,
  year,
  onYear,
  onMode,
  folded,
}: {
  scope: 1 | 2
  current: DashboardPeriod
  baseline: DashboardPeriod | null
  baselineTitle: string
  filters: Filters
  years: number[]
  year: number
  onYear: (year: number) => void
  onMode: (mode: Mode) => void
  /** Nothing to draw in the current or the baseline chart (ADR 0028). */
  folded?: boolean
}) {
  const t = useTranslations('dashboard.charts')
  const format = useDashboardFormat()
  const intl = useFormatter()
  const base = useChartTheme()
  // The largest series leads in the scope's own hue (ADR 0031).
  const theme = useMemo(() => scopeTheme(base, scope === 1 ? 'scope1' : 'scope2'), [base, scope])
  const mode = scope === 1 ? filters.scope1 : filters.scope2
  const modes: readonly Mode[] = scope === 1 ? SCOPE1_MODES : SCOPE2_MODES
  const title = scope === 1 ? t('scope1') : t('scope2')

  const options = useMemo(() => {
    const names: Record<string, string> = {
      total: scope === 1 ? t('totalScope1') : t('totalScope2'),
      Q1: t('Q1'),
      Q2: t('Q2'),
      Q3: t('Q3'),
      Q4: t('Q4'),
      Q5: t('Q5'),
      Q19: t('Q19'),
    }
    const indexes = monthIndexes(filters.yearType)
    const month = (index: number, style: 'short' | 'long') =>
      intl.dateTime(new Date(Date.UTC(2000, index, 15)), { month: style, timeZone: 'UTC' })
    const months = indexes.map((i) => month(i, 'short'))
    const titles = (window: DashboardPeriod['window'], picked: number | null) =>
      indexes.map(
        (index, slot) =>
          `${month(index, 'long')} (${slotYear(slot, filters.yearType, window, picked)})`,
      )
    const cells = current.years.find((y) => y.year === year)?.monthly ?? current.monthly
    const currentSeries = scopeSeries(scope, cells, mode, filters.yearType)
    const baselineSeries = baseline
      ? scopeSeries(scope, baseline.monthly, mode, filters.yearType)
      : null
    const yMax = baselineSeries ? sharedMax(currentSeries, baselineSeries) : undefined
    const kind = scope === 1 ? 'bar' : 'area'
    // The baseline takes the current chart's colours, so a series keeps one colour (ADR 0028).
    const colors = rankedColors(
      isEmpty(currentSeries) && baselineSeries ? baselineSeries : currentSeries,
      theme,
    )
    const build = (series: typeof currentSeries, titleList: string[]) =>
      monthlyOption({ kind, series, names, months, titles: titleList, theme, format, yMax, colors })
    return {
      current: build(currentSeries, titles(current.window, year)),
      baseline:
        baseline && baselineSeries ? build(baselineSeries, titles(baseline.window, null)) : null,
    }
  }, [scope, current, baseline, filters.yearType, mode, year, theme, format, intl, t])

  const label = t('monthly', { title })
  return (
    <ChartCard
      title={title}
      baselineTitle={baselineTitle}
      folded={folded}
      actions={
        <>
          <SimpleSelect
            aria-label={t('view')}
            className="w-56"
            value={mode}
            options={modes.map((m) => ({
              value: m,
              label: m === 'total' ? t('total') : m === 'breakdown' ? t('breakdown') : t(m),
            }))}
            onChange={(next) => {
              const picked = modes.find((m) => m === next)
              if (picked) onMode(picked)
            }}
          />
          <ChartYear years={years} value={year} onChange={onYear} />
        </>
      }
      current={<EChart option={options.current} label={label} className="h-72" />}
      baseline={
        options.baseline ? (
          <EChart option={options.baseline} label={`${label}, ${baselineTitle}`} className="h-72" />
        ) : undefined
      }
    />
  )
}
