import { useMemo } from 'react'
import { useFormatter, useTranslations } from 'use-intl'

import type { DashboardPeriod } from '@/api/generated/model'
import { EChart } from '@/components/charts/echart'
import { type ChartTheme, scopeTheme, useChartTheme } from '@/components/charts/theme'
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
  donutColors,
  donutData,
  donutOption,
  monthIndexes,
  monthlyOption,
  sharedMax,
  slotYear,
  windowMonths,
} from '@/lib/dashboard/charts'
import type { EmissionType, YearType } from '@/lib/dashboard/filters'
import { toNumber, useDashboardFormat } from '@/lib/dashboard/format'

import { ChartCard, ChartYear } from './chart-card'

/** Scope 3 by DEFRA question or GHG Protocol category (S1 item 4, C9): its months as bars
 * (ADR 0031), then a donut and, beside it, every category with its value and share. */
export function Scope3Card({
  current,
  baseline,
  baselineTitle,
  emissionType,
  selection,
  yearType,
  years,
  year,
  onYear,
}: {
  current: DashboardPeriod
  baseline: DashboardPeriod | null
  baselineTitle: string
  emissionType: EmissionType
  selection: string
  yearType: YearType
  years: number[]
  year: number
  onYear: (year: number) => void
}) {
  const t = useTranslations('dashboard')
  const protocol = emissionType === 'ghg_protocol'
  const title =
    selection === 'both'
      ? `${t('kpis.scope3')} (${protocol ? t('kpis.ghgProtocol') : t('kpis.defra')})`
      : t('kpis.scope3')
  const pick = (period: { defraCategories: Category[]; protocolCategories: Category[] }) =>
    protocol ? period.protocolCategories : period.defraCategories
  const currentYear = current.years.find((y) => y.year === year) ?? current
  // ADR 0028: with no category above 0 in either period the card folds to one line.
  const positive = (categories: Category[]) => categories.some((c) => toNumber(c.emission) > 0)
  const folded = !positive(pick(currentYear)) && !(baseline && positive(pick(baseline)))
  const base = useChartTheme()
  // The largest category leads in Scope 3's own hue, the others take one each (ADR 0031).
  const theme = useMemo(() => scopeTheme(base, 'scope3'), [base])
  const months = useScope3Months({ current, baseline, protocol, title, yearType, year, theme })
  // Ranked on the whole current period (ADR 0028), so a category keeps its colour in both donuts,
  // in every year and in the breakdown chart.
  const currentCategories = pick(current)
  const baselineCategories = baseline ? pick(baseline) : null
  const colors = useMemo(
    () => donutColors([currentCategories], baselineCategories, theme),
    [currentCategories, baselineCategories, theme],
  )

  return (
    <ChartCard
      title={title}
      baselineTitle={baselineTitle}
      folded={folded}
      actions={<ChartYear years={years} value={year} onChange={onYear} />}
      current={
        <div className="grid gap-6">
          <EChart option={months.current} label={t('charts.monthly', { title })} className="h-64" />
          <Donut
            categories={pick(currentYear)}
            colors={colors}
            theme={theme}
            label={t('charts.share', { title })}
            wide={!baseline}
          />
        </div>
      }
      baseline={
        baseline && months.baseline ? (
          <div className="grid gap-6">
            <EChart
              option={months.baseline}
              label={`${t('charts.monthly', { title })}, ${baselineTitle}`}
              className="h-64"
            />
            <Donut
              categories={pick(baseline)}
              colors={colors}
              theme={theme}
              label={`${t('charts.share', { title })}, ${baselineTitle}`}
            />
          </div>
        ) : undefined
      }
    />
  )
}

/** The picked calendar year's months in the view's order, as the Scope 1 and 2 cards read them
 * (C6); the baseline's window month by month. */
function useScope3Months({
  current,
  baseline,
  protocol,
  title,
  yearType,
  year,
  theme,
}: {
  current: DashboardPeriod
  baseline: DashboardPeriod | null
  protocol: boolean
  title: string
  yearType: YearType
  year: number
  theme: ChartTheme
}) {
  const format = useDashboardFormat()
  const intl = useFormatter()
  return useMemo(() => {
    const key = protocol ? 'scope3Protocol' : 'scope3Defra'
    const indexes = monthIndexes(yearType)
    const month = (index: number, style: 'short' | 'long') =>
      intl.dateTime(new Date(Date.UTC(2000, index, 15)), { month: style, timeZone: 'UTC' })
    const picked = current.years.find((y) => y.year === year)?.scopeMonthly[key] ?? []
    const currentValues = indexes.map((i) => toNumber(picked[i]))
    // Each baseline month is matched to its calendar month, so its values sit under the labels
    // whatever month the baseline window starts on.
    const baselineValues = baseline
      ? (() => {
          const byMonth = new Map(
            windowMonths(baseline.window).map(({ year: y, month: m }) => [
              m,
              toNumber(baseline.years.find((by) => by.year === y)?.scopeMonthly[key]?.[m - 1]),
            ]),
          )
          return indexes.map((i) => byMonth.get(i + 1) ?? 0)
        })()
      : null
    const series = (values: number[]) => [{ key: 'total', slot: 0, values }]
    const yMax = baselineValues
      ? sharedMax(series(currentValues), series(baselineValues))
      : undefined
    // One colour for both charts, even when the current year has nothing (ADR 0028).
    const colors = { total: theme.lead }
    const build = (values: number[], titles: string[]) =>
      monthlyOption({
        kind: 'bar',
        series: series(values),
        names: { total: title },
        months: indexes.map((i) => month(i, 'short')),
        titles,
        theme,
        format,
        yMax,
        colors,
      })
    const titles = (span: DashboardPeriod['window'], pick: number | null) =>
      indexes.map(
        (index, slot) => `${month(index, 'long')} (${slotYear(slot, yearType, span, pick)})`,
      )
    return {
      current: build(currentValues, titles(current.window, year)),
      baseline:
        baseline && baselineValues ? build(baselineValues, titles(baseline.window, null)) : null,
    }
  }, [current, baseline, protocol, title, yearType, year, theme, format, intl])
}

function Donut({
  categories,
  colors,
  theme,
  label,
  wide,
}: {
  categories: Category[]
  colors: Record<string, string>
  theme: ChartTheme
  label: string
  wide?: boolean
}) {
  // Questions and categories are named from the entry screens' messages (C9).
  const questions = useTranslations('ghg.questions')
  const data = useMemo(() => {
    const name = (code: string) =>
      questions.has(`${code}.name`) ? questions(`${code}.name`) : code
    return donutData(categories, name, theme, colors)
  }, [categories, theme, questions, colors])
  const chart = <DonutChart data={data} theme={theme} label={label} />
  if (data.rows.length === 0) return chart
  return wide ? (
    <div className="grid items-center gap-6 md:grid-cols-[minmax(0,18rem)_minmax(0,40rem)]">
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

/** The ring alone, with its total in the centre. */
export function DonutChart({
  data,
  theme,
  label,
}: {
  data: { rows: DonutRow[]; total: number }
  theme: ChartTheme
  label: string
}) {
  const t = useTranslations('dashboard')
  const format = useDashboardFormat()
  const option = useMemo(
    () =>
      donutOption({
        slices: data.rows,
        total: data.total,
        unit: t('kpis.unit'),
        noData: t('charts.noData'),
        theme,
        format,
      }),
    [data, theme, format, t],
  )
  return <EChart option={option} label={label} className="mx-auto h-64 max-w-72" />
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
          <TableRow key={row.code}>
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
