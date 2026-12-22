import { useMemo } from 'react'
import { useFormatter, useTranslations } from 'use-intl'

import type { DashboardPeriod } from '@/api/generated/model'
import { EChart } from '@/components/charts/echart'
import { scopeTheme, useChartTheme } from '@/components/charts/theme'
import {
  donutColors,
  type FlowScope,
  questionColors,
  sankeyData,
  sankeyOption,
  scopeTrends,
  stackedMax,
  stackedOption,
  windowMonths,
} from '@/lib/dashboard/charts'
import type { EmissionType } from '@/lib/dashboard/filters'
import { toNumber, useDashboardFormat } from '@/lib/dashboard/format'

import { ChartCard } from './chart-card'

interface Props {
  current: DashboardPeriod
  baseline: DashboardPeriod | null
  baselineTitle: string
  emissionType: EmissionType
  scope3Title: string
}

/** All scopes month by month over the window, stacked (ADR 0031). */
export function TotalCard({ current, baseline, baselineTitle, emissionType, scope3Title }: Props) {
  const t = useTranslations('dashboard')
  const theme = useChartTheme()
  const format = useDashboardFormat()
  const intl = useFormatter()
  const protocol = emissionType === 'ghg_protocol'

  const options = useMemo(() => {
    const names = {
      scope1: t('kpis.scope1'),
      scope2: t('kpis.scope2'),
      scope3: scope3Title,
      total: t('kpis.total'),
    }
    const labels = (period: DashboardPeriod) => {
      const list = windowMonths(period.window)
      const date = ({ year, month }: { year: number; month: number }) =>
        new Date(Date.UTC(year, month - 1, 15))
      // Past twelve months a month name alone repeats, so the axis names the year too.
      const short =
        list.length > 12
          ? ({ month: 'short', year: '2-digit', timeZone: 'UTC' } as const)
          : ({ month: 'short', timeZone: 'UTC' } as const)
      return {
        months: list.map((m) => intl.dateTime(date(m), short)),
        titles: list.map((m) =>
          intl.dateTime(date(m), { month: 'long', year: 'numeric', timeZone: 'UTC' }),
        ),
      }
    }
    const currentTrends = scopeTrends(current, protocol)
    const baselineTrends = baseline ? scopeTrends(baseline, protocol) : null
    const yMax = baselineTrends ? stackedMax(currentTrends, baselineTrends) : undefined
    const build = (period: DashboardPeriod, trends: typeof currentTrends) =>
      stackedOption({ trends, names, ...labels(period), theme, format, yMax })
    return {
      current: build(current, currentTrends),
      baseline: baseline && baselineTrends ? build(baseline, baselineTrends) : null,
    }
  }, [current, baseline, protocol, scope3Title, theme, format, intl, t])

  const title = t('charts.totalGhg')
  const label = t('charts.monthly', { title })
  return (
    <ChartCard
      title={title}
      baselineTitle={baselineTitle}
      current={<EChart option={options.current} label={label} className="h-96" />}
      baseline={
        options.baseline ? (
          <EChart option={options.baseline} label={`${label}, ${baselineTitle}`} className="h-96" />
        ) : undefined
      }
    />
  )
}

const SCOPE1: readonly string[] = ['Q1', 'Q2', 'Q3']
const SCOPE2: readonly string[] = ['Q4', 'Q5']

/** Each scope flowing into its questions or categories, for the whole window (ADR 0031). */
export function BreakdownCard({
  current,
  baseline,
  baselineTitle,
  emissionType,
  scope3Title,
}: Props) {
  const t = useTranslations('dashboard')
  // Questions and categories are named from the entry screens' messages, as the donut does.
  const questions = useTranslations('ghg.questions')
  const theme = useChartTheme()
  const format = useDashboardFormat()
  const protocol = emissionType === 'ghg_protocol'

  const options = useMemo(() => {
    const sum = (period: DashboardPeriod, code: string) =>
      (period.monthly[code] ?? []).reduce((total, cell) => total + toNumber(cell), 0)
    const name = (code: string) =>
      questions.has(`${code}.name`) ? questions(`${code}.name`) : code
    const categories = (period: DashboardPeriod) =>
      protocol ? period.protocolCategories : period.defraCategories
    // The scope's own card takes its colours the same way, so a question or category has one
    // colour on the page.
    const questionsOf = (scope: 1 | 2) =>
      questionColors(
        scope,
        current.monthly,
        baseline?.monthly ?? null,
        scopeTheme(theme, `scope${scope}`),
      )
    const colors: Record<string, string> = {
      ...questionsOf(1),
      ...questionsOf(2),
      ...donutColors(
        [categories(current)],
        baseline ? categories(baseline) : null,
        scopeTheme(theme, 'scope3'),
      ),
    }
    const build = (period: DashboardPeriod) => {
      const scope = (
        key: FlowScope['key'],
        title: string,
        total: string,
        parts: FlowScope['parts'],
      ): FlowScope => ({
        key,
        name: title,
        total: toNumber(total),
        parts,
        otherName: t('charts.otherOf', { scope: title }),
      })
      const scopes = [
        scope(
          'scope1',
          t('kpis.scope1'),
          period.scope1,
          SCOPE1.map((code) => ({
            code,
            name: t(`charts.${code}`),
            value: sum(period, code),
            color: colors[code],
          })),
        ),
        scope(
          'scope2',
          t('kpis.scope2'),
          period.scope2,
          SCOPE2.map((code) => ({
            code,
            name: t(`charts.${code}`),
            value: sum(period, code),
            color: colors[code],
          })),
        ),
        scope(
          'scope3',
          scope3Title,
          protocol ? period.scope3Protocol : period.scope3Defra,
          categories(period).map((c) => ({
            code: c.code,
            name: name(c.code),
            value: toNumber(c.emission),
            color: colors[c.code],
          })),
        ),
      ]
      return sankeyOption({ data: sankeyData(scopes), noData: t('charts.noData'), theme, format })
    }
    return { current: build(current), baseline: baseline ? build(baseline) : null }
  }, [current, baseline, protocol, scope3Title, theme, format, t, questions])

  const title = t('charts.flow')
  const label = t('charts.flowLabel', { title })
  return (
    <ChartCard
      title={title}
      baselineTitle={baselineTitle}
      current={<EChart option={options.current} label={label} className="h-96" />}
      baseline={
        options.baseline ? (
          <EChart option={options.baseline} label={`${label}, ${baselineTitle}`} className="h-96" />
        ) : undefined
      }
    />
  )
}
