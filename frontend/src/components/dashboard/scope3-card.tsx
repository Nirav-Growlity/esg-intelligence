import { useMemo } from 'react'
import { useTranslations } from 'use-intl'

import type { DashboardPeriod } from '@/api/generated/model'
import { EChart } from '@/components/charts/echart'
import { useChartTheme } from '@/components/charts/theme'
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
} from '@/lib/dashboard/charts'
import type { EmissionType } from '@/lib/dashboard/filters'
import { toNumber, useDashboardFormat } from '@/lib/dashboard/format'

import { ChartCard, ChartYear } from './chart-card'

/** Scope 3 by DEFRA question or GHG Protocol category (S1 item 4, C9): a donut and, beside it,
 * every category with its value and share. */
export function Scope3Card({
  current,
  baseline,
  baselineTitle,
  emissionType,
  selection,
  years,
  year,
  onYear,
}: {
  current: DashboardPeriod
  baseline: DashboardPeriod | null
  baselineTitle: string
  emissionType: EmissionType
  selection: string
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
  const theme = useChartTheme()
  // Both donuts colour a category alike, ranked on the current period (ADR 0028).
  const currentCategories = pick(currentYear)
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
        <Donut
          categories={pick(currentYear)}
          colors={colors}
          label={t('charts.share', { title })}
          wide={!baseline}
        />
      }
      baseline={
        baseline ? (
          <Donut
            categories={pick(baseline)}
            colors={colors}
            label={`${t('charts.share', { title })}, ${baselineTitle}`}
          />
        ) : undefined
      }
    />
  )
}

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
  // Questions and categories are named from the entry screens' messages (C9).
  const questions = useTranslations('ghg.questions')
  const theme = useChartTheme()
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
