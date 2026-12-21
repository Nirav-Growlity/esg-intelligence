import { useMemo } from 'react'
import { useFormatter, useTranslations } from 'use-intl'

import type { DashboardPeriod } from '@/api/generated/model'
import { EChart } from '@/components/charts/echart'
import { scopeTheme, useChartTheme } from '@/components/charts/theme'
import { ChartCard } from '@/components/dashboard/chart-card'
import { KpiCards } from '@/components/dashboard/kpi-cards'
import { PageHeader } from '@/components/page-header'
import { SimpleSelect } from '@/components/simple-select'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import {
  type Category,
  type DonutRow,
  donutData,
  donutOption,
  monthIndexes,
  type ChartSeries,
  donutColors,
  isEmpty,
  monthlyOption,
  rankedColors,
  scopeSeries,
  sharedMax,
  slotYear,
} from '@/lib/dashboard/charts'
import {
  effectiveEmissionType,
  type EmissionType,
  type Filters,
  fyLabel,
  SCOPE1_MODES,
  SCOPE2_MODES,
  windowYears,
} from '@/lib/dashboard/filters'
import { useDashboardFormat } from '@/lib/dashboard/format'
import { cn } from '@/lib/utils'

import type { ReportData } from './data'

const noop = () => undefined

/** The dashboard as today's print mode shows it (Dashboard.tsx:1046-1460): no filter row, a
 * period summary instead, and every calendar year of the window that has data drawn, one chart
 * per year, beside the baseline. */
export function PrintDashboard({ data }: { data: ReportData }) {
  const t = useTranslations('dashboard')
  const { dashboard, filters } = data
  const emissionType = effectiveEmissionType(filters, dashboard.scope3Selection)
  const baseline = filters.yearType === 'TIMEFRAME' ? null : dashboard.baseline
  const baselineTitle =
    filters.baselineYear === null
      ? ''
      : t('periods.baseline', {
          year:
            filters.yearType === 'FY'
              ? fyLabel(filters.baselineYear)
              : String(filters.baselineYear),
        })
  const years = windowYears(filters)
  const shared = { current: dashboard.current, baseline, baselineTitle, filters, years }

  return (
    <main className="print-container py-6">
      <PageHeader title={t('title')} />
      <PeriodSummary data={data} />
      <div className="grid min-w-0 gap-6">
        <section className="grid gap-3">
          {baseline && <PeriodHeading>{t('periods.current')}</PeriodHeading>}
          <KpiCards
            period={dashboard.current}
            baseline={baseline}
            baselineTitle={baselineTitle}
            emissionType={emissionType}
            selection={dashboard.scope3Selection}
          />
        </section>
        {baseline && (
          <section className="grid gap-3">
            <PeriodHeading>{baselineTitle}</PeriodHeading>
            <KpiCards
              period={baseline}
              emissionType={emissionType}
              selection={dashboard.scope3Selection}
            />
          </section>
        )}
        <div className={cn('grid gap-4', !baseline && 'xl:grid-cols-2')}>
          <MonthlyPrint scope={1} {...shared} />
          <MonthlyPrint scope={2} {...shared} />
        </div>
        <Scope3Print
          {...shared}
          emissionType={emissionType}
          selection={dashboard.scope3Selection}
        />
      </div>
    </main>
  )
}

function PeriodSummary({ data }: { data: ReportData }) {
  const t = useTranslations('reports.dashboardPdf')
  const intl = useFormatter()
  const f = data.filters
  const month = (m: number) =>
    intl.dateTime(new Date(Date.UTC(2000, m - 1, 15)), { month: 'short', timeZone: 'UTC' })
  const period =
    f.yearType === 'TIMEFRAME'
      ? `${month(f.fromMonth)} ${f.fromYear} → ${month(f.toMonth)} ${f.toYear}`
      : f.yearType === 'FY'
        ? t('fy', { year: fyLabel(f.fromYear) })
        : t('cy', { year: String(f.fromYear) })
  const kind =
    f.yearType === 'TIMEFRAME'
      ? t('timeframe')
      : f.yearType === 'FY'
        ? t('financialYear')
        : t('calendarYear')
  const items: [string, string][] = [
    [t('reportingPeriod'), period],
    [t('type'), kind],
    [t('site'), data.siteName ?? t('allSites')],
  ]
  if (f.yearType !== 'TIMEFRAME' && f.baselineYear !== null) {
    const year = f.yearType === 'FY' ? fyLabel(f.baselineYear) : String(f.baselineYear)
    items.push([t('baseline'), year])
  }
  return (
    <dl className="mb-6 flex flex-wrap items-center gap-x-4 gap-y-2 border-b pb-3 text-sm">
      {items.map(([label, value], index) => (
        <div key={label} className="flex items-center gap-4">
          {index > 0 && <span aria-hidden className="h-4 w-px bg-border" />}
          <div className="flex items-baseline gap-1.5">
            <dt className="text-xs font-medium text-muted-foreground">{label}</dt>
            <dd className="font-medium">{value}</dd>
          </div>
        </div>
      ))}
    </dl>
  )
}

interface Shared {
  current: DashboardPeriod
  baseline: DashboardPeriod | null
  baselineTitle: string
  filters: Filters
  years: number[]
}

function MonthlyPrint({
  scope,
  current,
  baseline,
  baselineTitle,
  filters,
  years,
}: Shared & { scope: 1 | 2 }) {
  const t = useTranslations('dashboard.charts')
  const r = useTranslations('reports.dashboardPdf')
  const format = useDashboardFormat()
  const intl = useFormatter()
  const base = useChartTheme()
  // The largest series leads in the scope's own hue, as on the screen (ADR 0031).
  const theme = useMemo(() => scopeTheme(base, scope === 1 ? 'scope1' : 'scope2'), [base, scope])
  const mode = scope === 1 ? filters.scope1 : filters.scope2
  const modes: readonly string[] = scope === 1 ? SCOPE1_MODES : SCOPE2_MODES
  const title = scope === 1 ? t('scope1') : t('scope2')

  const charts = useMemo(() => {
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
    const kind = scope === 1 ? 'bar' : 'area'
    const baselineSeries = baseline
      ? scopeSeries(scope, baseline.monthly, mode, filters.yearType)
      : null
    const drawn = years.flatMap((year) => {
      const cells = current.years.find((y) => y.year === year)?.monthly ?? current.monthly
      // Today's print test: any month with any of the scope's questions above 0 (:1134-1142).
      const any = [
        ...scopeSeries(scope, cells, 'total', filters.yearType),
        ...scopeSeries(scope, cells, 'breakdown', filters.yearType),
      ].some((s) => s.values.some((v) => v > 0))
      return any ? [{ year, series: scopeSeries(scope, cells, mode, filters.yearType) }] : []
    })
    // One ranking over the whole window, so a series keeps its colour on every chart (ADR 0028).
    const summed = new Map<string, ChartSeries>()
    for (const { series } of drawn)
      for (const s of series) {
        const total = s.values.reduce((sum, v) => sum + v, 0)
        const seen = summed.get(s.key)
        summed.set(s.key, { ...s, values: [(seen?.values[0] ?? 0) + total] })
      }
    const windowSeries = [...summed.values()]
    const colors = rankedColors(
      isEmpty(windowSeries) && baselineSeries ? baselineSeries : windowSeries,
      theme,
    )
    const build = (series: ReturnType<typeof scopeSeries>, list: string[], yMax?: number) =>
      monthlyOption({ kind, series, names, months, titles: list, theme, format, yMax, colors })
    // The current charts and the baseline share one scale, as on the screen.
    const yMax = baselineSeries
      ? sharedMax(baselineSeries, ...drawn.map((d) => d.series))
      : undefined
    const perYear = drawn.map(({ year, series }) => ({
      year,
      option: build(series, titles(current.window, year), yMax),
    }))
    const baselineOption = baselineSeries
      ? build(baselineSeries, titles(baseline?.window ?? current.window, null), yMax)
      : null
    return { perYear, baseline: baselineOption }
  }, [scope, current, baseline, filters.yearType, mode, years, theme, format, intl, t])

  const label = t('monthly', { title })
  return (
    <ChartCard
      title={title}
      baselineTitle={baselineTitle}
      actions={
        <SimpleSelect
          aria-label={t('view')}
          className="w-56"
          value={mode}
          options={modes.map((m) => ({
            value: m,
            label: m === 'total' ? t('total') : m === 'breakdown' ? t('breakdown') : t(m),
          }))}
          onChange={noop}
        />
      }
      current={
        charts.perYear.length === 0 ? (
          <NoData>{scope === 1 ? r('noScope1Data') : r('noScope2Data')}</NoData>
        ) : (
          <div className="grid min-w-0 gap-6">
            {charts.perYear.map(({ year, option }) => (
              <section key={year} className="grid min-w-0 gap-2">
                {years.length > 1 && (
                  <YearHeading>{r('yearChart', { title, year: String(year) })}</YearHeading>
                )}
                <EChart option={option} label={`${label}, ${year}`} className="h-72" />
              </section>
            ))}
          </div>
        )
      }
      baseline={
        charts.baseline ? (
          <EChart option={charts.baseline} label={`${label}, ${baselineTitle}`} className="h-72" />
        ) : undefined
      }
    />
  )
}

function Scope3Print({
  current,
  baseline,
  baselineTitle,
  years,
  emissionType,
  selection,
}: Shared & { emissionType: EmissionType; selection: string }) {
  const t = useTranslations('dashboard')
  const r = useTranslations('reports.dashboardPdf')
  const protocol = emissionType === 'ghg_protocol'
  const title =
    selection === 'both'
      ? `${t('kpis.scope3')} (${protocol ? t('kpis.ghgProtocol') : t('kpis.defra')})`
      : t('kpis.scope3')
  const pick = (period: { defraCategories: Category[]; protocolCategories: Category[] }) =>
    protocol ? period.protocolCategories : period.defraCategories
  const label = t('charts.share', { title })
  const perYear = years.flatMap((year) => {
    const categories = pick(current.years.find((y) => y.year === year) ?? current)
    return categories.some((c) => Number(c.emission) > 0) ? [{ year, categories }] : []
  })
  const base = useChartTheme()
  const theme = useMemo(() => scopeTheme(base, 'scope3'), [base])
  // Every donut of the card colours a category alike (ADR 0028).
  const colors = donutColors(
    perYear.map((p) => p.categories),
    baseline ? pick(baseline) : null,
    theme,
  )

  return (
    <ChartCard
      title={title}
      baselineTitle={baselineTitle}
      current={
        perYear.length === 0 ? (
          <NoData>{r('noScope3Data')}</NoData>
        ) : (
          <div className="grid min-w-0 gap-6">
            {perYear.map(({ year, categories }) => (
              <section key={year} className="grid min-w-0 gap-2">
                {years.length > 1 && (
                  <YearHeading>{r('yearChart', { title, year: String(year) })}</YearHeading>
                )}
                <Donut
                  categories={categories}
                  colors={colors}
                  label={`${label}, ${year}`}
                  wide={!baseline}
                />
              </section>
            ))}
          </div>
        )
      }
      baseline={
        baseline ? (
          <Donut categories={pick(baseline)} colors={colors} label={`${label}, ${baselineTitle}`} />
        ) : undefined
      }
    />
  )
}

/** The Scope 3 card's donut and category list (scope3-card.tsx), drawn once per year. */
function Donut({
  categories,
  colors,
  label,
  wide,
}: {
  categories: Category[]
  colors: Record<string, string>
  label: string
  wide?: boolean
}) {
  const t = useTranslations('dashboard')
  const questions = useTranslations('ghg.questions')
  const base = useChartTheme()
  const theme = useMemo(() => scopeTheme(base, 'scope3'), [base])
  const format = useDashboardFormat()
  const data = useMemo(() => {
    const name = (code: string) =>
      questions.has(`${code}.name`) ? questions(`${code}.name`) : code
    return donutData(categories, name, t('charts.other'), theme, colors)
  }, [categories, theme, t, questions, colors])
  const option = useMemo(
    () =>
      donutOption({
        slices: data.slices,
        total: data.total,
        unit: t('kpis.unit'),
        noData: t('charts.noData'),
        theme,
        format,
      }),
    [data, theme, format, t],
  )
  const chart = <EChart option={option} label={label} className="mx-auto h-64 max-w-72" />
  if (data.rows.length === 0) return chart
  return wide ? (
    <div className="grid grid-cols-[minmax(0,18rem)_minmax(0,40rem)] items-center gap-6">
      {chart}
      <CategoryTable rows={data.rows} total={data.total} />
    </div>
  ) : (
    <div className="grid gap-4">
      {chart}
      <CategoryTable rows={data.rows} total={data.total} />
    </div>
  )
}

function CategoryTable({ rows, total }: { rows: DonutRow[]; total: number }) {
  const t = useTranslations('dashboard.charts')
  const format = useDashboardFormat()
  return (
    <Table className="text-xs">
      <TableHeader>
        <TableRow className="hover:bg-transparent">
          <TableHead>{t('category')}</TableHead>
          <TableHead className="text-right">{t('emissions')}</TableHead>
          <TableHead className="w-20 text-right">{t('percent')}</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map((row) => (
          <TableRow key={row.code ?? ''}>
            <TableCell className="max-w-0 min-w-40 whitespace-normal">
              <span className="flex items-center gap-2">
                <span
                  aria-hidden
                  className="size-2.5 shrink-0 rounded-[3px]"
                  style={{ backgroundColor: row.color }}
                />
                <span className="min-w-0">{row.name}</span>
              </span>
            </TableCell>
            <TableCell className="text-right tabular-nums">{format.pie(row.value)}</TableCell>
            <TableCell className="text-right text-muted-foreground tabular-nums">
              {format.pieShare(row.value, total)}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}

function PeriodHeading({ children }: { children: string }) {
  return <h2 className="text-sm font-medium text-muted-foreground">{children}</h2>
}

function YearHeading({ children }: { children: string }) {
  return <h4 className="text-center text-xs font-medium text-muted-foreground">{children}</h4>
}

function NoData({ children }: { children: string }) {
  return <p className="py-6 text-center text-sm text-muted-foreground">{children}</p>
}
