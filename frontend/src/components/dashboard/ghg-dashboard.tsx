import { useState } from 'react'
import { useTranslations } from 'use-intl'

import type { GhgDashboard as Data } from '@/api/generated/model'
import {
  effectiveEmissionType,
  type Filters,
  fyLabel,
  windowYears,
  withEmissionType,
} from '@/lib/dashboard/filters'
import { isEmpty, scopeSeries } from '@/lib/dashboard/charts'
import { ALL_SITES } from '@/lib/dashboard/sites'
import { cn } from '@/lib/utils'
import { SiteIntensityPanel } from '@/components/intensity'

import { KpiCards } from './kpi-cards'
import { MonthlyCard } from './monthly-chart'
import { BreakdownCard, TotalCard } from './overview-cards'
import { Scope3Card } from './scope3-card'

/** Everything under the filter row (S1 "Content"): KPI cards for the period and the baseline,
 * the site slot, then the Scope 1, 2 and 3 cards. */
export function DashboardContent({
  data,
  filters,
  site,
  stale,
  onFilters,
}: {
  data: Data
  filters: Filters
  site: string
  /** A newer request is on its way; the figures shown are the previous filters'. */
  stale: boolean
  onFilters: (next: Filters) => void
}) {
  const t = useTranslations('dashboard.periods')
  const emissionType = effectiveEmissionType(filters, data.scope3Selection)
  const baseline = filters.yearType === 'TIMEFRAME' ? null : data.baseline
  const baselineTitle =
    filters.baselineYear === null
      ? ''
      : t('baseline', {
          year: filters.yearType === 'FY' ? fyLabel(filters.baselineYear) : filters.baselineYear,
        })

  return (
    <div
      aria-busy={stale}
      className={cn('grid gap-6 transition-opacity duration-200', stale && 'opacity-60')}
    >
      <section className="grid gap-3">
        {baseline && <PeriodHeading>{t('current')}</PeriodHeading>}
        <KpiCards
          period={data.current}
          baseline={baseline}
          baselineTitle={baselineTitle}
          emissionType={emissionType}
          selection={data.scope3Selection}
          onEmissionType={(type) =>
            onFilters(withEmissionType(filters, type, data.scope3Selection))
          }
        />
      </section>
      {baseline && (
        <section className="grid gap-3">
          <PeriodHeading>{baselineTitle}</PeriodHeading>
          <KpiCards
            period={baseline}
            emissionType={emissionType}
            selection={data.scope3Selection}
          />
        </section>
      )}
      {site !== ALL_SITES && <SiteIntensityPanel siteId={site} filters={filters} />}
      {/* The chart year pickers start on the from-year again whenever the window moves (C6). */}
      <Charts
        key={`${filters.fromYear}-${filters.toYear}`}
        data={data}
        baseline={baseline}
        baselineTitle={baselineTitle}
        filters={filters}
        emissionType={emissionType}
        onFilters={onFilters}
      />
    </div>
  )
}

function Charts({
  data,
  baseline,
  baselineTitle,
  filters,
  emissionType,
  onFilters,
}: {
  data: Data
  baseline: Data['baseline']
  baselineTitle: string
  filters: Filters
  emissionType: ReturnType<typeof effectiveEmissionType>
  onFilters: (next: Filters) => void
}) {
  const t = useTranslations('dashboard.kpis')
  const years = windowYears(filters)
  const [scope1Year, setScope1Year] = useState(filters.fromYear)
  const [scope2Year, setScope2Year] = useState(filters.fromYear)
  const [scope3Year, setScope3Year] = useState(filters.fromYear)
  const shared = { current: data.current, baseline, baselineTitle, filters, years }
  // ADR 0028: a chart with nothing to draw folds to a line, and the other takes the width.
  const empty = (scope: 1 | 2, year: number) => {
    const mode = scope === 1 ? filters.scope1 : filters.scope2
    const cells = data.current.years.find((y) => y.year === year)?.monthly ?? data.current.monthly
    return (
      isEmpty(scopeSeries(scope, cells, mode, filters.yearType)) &&
      (!baseline || isEmpty(scopeSeries(scope, baseline.monthly, mode, filters.yearType)))
    )
  }
  const folded1 = empty(1, scope1Year)
  const folded2 = empty(2, scope2Year)
  const protocol = emissionType === 'ghg_protocol'
  // The KPI card's own keys, so the new charts name Scope 3 as its card does in every locale.
  const scope3Title =
    data.scope3Selection === 'both'
      ? protocol
        ? t('scope3GhgProtocol')
        : t('scope3Defra')
      : t('scope3')
  const overview = { current: data.current, baseline, baselineTitle, emissionType, scope3Title }
  return (
    <>
      <div className={cn('grid gap-4', !baseline && 'xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]')}>
        <TotalCard {...overview} />
        <BreakdownCard {...overview} />
      </div>
      <div className={cn('grid gap-4', !baseline && !folded1 && !folded2 && 'xl:grid-cols-2')}>
        <MonthlyCard
          scope={1}
          {...shared}
          folded={folded1}
          year={scope1Year}
          onYear={setScope1Year}
          onMode={(mode) => onFilters({ ...filters, scope1: mode as Filters['scope1'] })}
        />
        <MonthlyCard
          scope={2}
          {...shared}
          folded={folded2}
          year={scope2Year}
          onYear={setScope2Year}
          onMode={(mode) => onFilters({ ...filters, scope2: mode as Filters['scope2'] })}
        />
      </div>
      <Scope3Card
        current={data.current}
        baseline={baseline}
        baselineTitle={baselineTitle}
        emissionType={emissionType}
        selection={data.scope3Selection}
        yearType={filters.yearType}
        years={years}
        year={scope3Year}
        onYear={setScope3Year}
      />
    </>
  )
}

function PeriodHeading({ children }: { children: string }) {
  return <h2 className="text-sm font-medium text-muted-foreground">{children}</h2>
}
