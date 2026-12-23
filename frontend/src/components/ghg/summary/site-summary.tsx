import { keepPreviousData } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'
import { useMemo } from 'react'
import { useLocale, useTranslations } from 'use-intl'

import { useDashboardSiteSummary } from '@/api/generated/dashboard/dashboard'
import type { SiteSummary, SummaryCategory } from '@/api/generated/model'
import { useChartTheme } from '@/components/charts/theme'
import { PeriodFilter } from '@/components/dashboard/filters-bar'
import { KpiCards } from '@/components/dashboard/kpi-cards'
import { KpiSkeleton } from '@/components/dashboard/states'
import { SiteShell } from '@/components/ghg/site-shell'
import { PageHeader } from '@/components/page-header'
import { Badge } from '@/components/ui/badge'
import { Card, CardAction, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Table,
  TableBody,
  TableCell,
  TableFooter,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { effectiveEmissionType, type Filters, withEmissionType } from '@/lib/dashboard/filters'
import { toNumber } from '@/lib/dashboard/format'
import { byScope, CATEGORIES } from '@/lib/ghg/questions'
import {
  AVOIDED,
  barWidth,
  type EntryMonth,
  SITE_SUMMARY_ROUTE,
  summaryAmount,
  summarySearch,
  tableShare,
} from '@/lib/ghg/summary'
import { useStepNames } from '@/lib/ghg/use-step-names'
import { cn } from '@/lib/utils'

import { Scope3Breakdown, type Scope3Category } from './scope3-breakdown'
import { BlockSkeleton, SummaryError } from './states'

/** Every scope of one site over a period (ADR 0036): today's Site Emission Summary. */
export function SiteSummaryPage({
  siteId,
  filters,
  entry,
}: {
  siteId: string
  filters: Filters
  entry: EntryMonth
}) {
  const t = useTranslations('summary')
  const navigate = useNavigate()
  const { fromYear, fromMonth, toYear, toMonth } = filters
  const query = useDashboardSiteSummary(
    { siteId, fromYear, fromMonth, toYear, toMonth },
    { query: { placeholderData: keepPreviousData } },
  )
  const setFilters = (next: Filters) =>
    void navigate({
      to: SITE_SUMMARY_ROUTE,
      params: { siteId },
      search: summarySearch(next, entry),
      resetScroll: false,
    })
  const data = query.data

  return (
    <SiteShell place={{ siteId, page: { kind: 'site' }, ...entry, filters }} name={t('nav.site')}>
      <div>
        <PageHeader
          title={t('site.title')}
          actions={<PeriodFilter filters={filters} onFilters={setFilters} />}
        />
        {query.isError ? (
          <SummaryError error={query.error} onRetry={() => void query.refetch()} />
        ) : !data ? (
          <div className="grid gap-6">
            <KpiSkeleton />
            <BlockSkeleton />
          </div>
        ) : (
          <div
            aria-busy={query.isPlaceholderData}
            className={cn(
              'grid animate-reveal gap-6 transition-opacity duration-200',
              query.isPlaceholderData && 'opacity-60',
            )}
          >
            <Scopes data={data} filters={filters} onFilters={setFilters} />
          </div>
        )}
      </div>
    </SiteShell>
  )
}

function Scopes({
  data,
  filters,
  onFilters,
}: {
  data: SiteSummary
  filters: Filters
  onFilters: (next: Filters) => void
}) {
  const tk = useTranslations('dashboard.kpis')
  const theme = useChartTheme()
  const { period, scope3Selection } = data
  const emissionType = effectiveEmissionType(filters, scope3Selection)
  const protocol = emissionType === 'ghg_protocol'
  // Every category is listed, as today, also one with nothing entered.
  const categories = useMemo(() => {
    const codes = protocol ? CATEGORIES.map((c) => c.code) : byScope('3').map((q) => q.code)
    const given: Scope3Category[] = protocol ? period.protocolCategories : period.defraCategories
    return codes.map((code) => given.find((c) => c.code === code) ?? { code, emission: '0' })
  }, [period, protocol])
  return (
    <>
      <KpiCards
        period={period}
        emissionType={emissionType}
        selection={scope3Selection}
        onEmissionType={(type) => onFilters(withEmissionType(filters, type, scope3Selection))}
      />
      <div className="@container">
        <div className="grid items-start gap-4 @3xl:grid-cols-2">
          <ScopeTable
            title={tk('scope1')}
            categories={data.scope1}
            total={toNumber(period.scope1)}
            color={theme.scopes.scope1}
          />
          <ScopeTable
            title={tk('scope2')}
            categories={data.scope2}
            total={toNumber(period.scope2)}
            color={theme.scopes.scope2}
          />
        </div>
      </div>
      <Scope3Breakdown
        title={protocol ? tk('scope3GhgProtocol') : tk('scope3Defra')}
        categories={categories}
        total={toNumber(protocol ? period.scope3Protocol : period.scope3Defra)}
        year={filters.fromYear}
        protocol={protocol}
      />
    </>
  )
}

/** A scope's questions by size with their share of it; Scope 2's avoided emission stands last,
 * outside the total (ScopeBreakdownTable.tsx). */
function ScopeTable({
  title,
  categories,
  total,
  color,
}: {
  title: string
  categories: SummaryCategory[]
  total: number
  color: string
}) {
  const t = useTranslations('summary.site')
  const charts = useTranslations('dashboard.charts')
  const unit = useTranslations('dashboard.kpis')('unit')
  const locale = useLocale()
  const { listName } = useStepNames(0, false)
  const rows = categories
    .map((c) => ({ code: c.code, name: listName(c.code), value: toNumber(c.emission) }))
    .toSorted((a, b) => b.value - a.value)
  const counted = rows.filter((row) => row.code !== AVOIDED)
  const avoided = rows.filter((row) => row.code === AVOIDED)
  return (
    <Card className="gap-0 pb-0">
      <CardHeader className="border-b">
        <CardTitle className="flex items-center gap-2">
          <span
            aria-hidden
            className="size-2 shrink-0 rounded-full"
            style={{ backgroundColor: color }}
          />
          <h2>{title}</h2>
        </CardTitle>
        <CardAction className="flex items-baseline gap-1.5 tabular-nums">
          <span className="font-medium">{summaryAmount(total, locale)}</span>
          <span className="text-xs text-muted-foreground">{unit}</span>
        </CardAction>
      </CardHeader>
      <Table>
        <TableHeader>
          <TableRow className="hover:bg-transparent">
            <TableHead className="pl-4">{charts('category')}</TableHead>
            <TableHead className="text-right">{charts('emissions')}</TableHead>
            <TableHead className="pr-4 text-right">{t('percentOfScope')}</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {counted.map((row) => (
            <TableRow key={row.code}>
              <TableCell className="pl-4 whitespace-normal">
                <span className="grid gap-1.5 py-0.5">
                  <span className="font-medium">{row.name}</span>
                  <span
                    aria-hidden
                    className="block h-1.5 w-full max-w-40 overflow-hidden rounded-full bg-muted"
                  >
                    <span
                      className="block h-full rounded-full transition-[width] duration-500 ease-out"
                      style={{
                        width: `${barWidth(row.value, total, 5)}%`,
                        backgroundColor: color,
                      }}
                    />
                  </span>
                </span>
              </TableCell>
              <TableCell className="text-right tabular-nums">
                {summaryAmount(row.value, locale)}
              </TableCell>
              <TableCell className="pr-4 text-right text-muted-foreground tabular-nums">
                {tableShare(row.value, total, locale)}
              </TableCell>
            </TableRow>
          ))}
          {avoided.map((row) => (
            <TableRow key={row.code} className="bg-success/5 hover:bg-success/10">
              <TableCell className="pl-4 whitespace-normal">
                <span className="flex flex-wrap items-center gap-x-2 gap-y-1">
                  <span className="font-medium">{row.name}</span>
                  <Badge variant="outline" className="border-success/40 text-success">
                    {t('avoided')}
                  </Badge>
                </span>
              </TableCell>
              <TableCell className="text-right text-success tabular-nums">
                {summaryAmount(row.value, locale)}
              </TableCell>
              <TableCell className="pr-4 text-right text-muted-foreground">—</TableCell>
            </TableRow>
          ))}
        </TableBody>
        <TableFooter>
          <TableRow className="hover:bg-transparent">
            <TableCell className="pl-4">{t('totalGross')}</TableCell>
            <TableCell className="text-right tabular-nums">
              {summaryAmount(total, locale)}
            </TableCell>
            <TableCell className="pr-4 text-right tabular-nums">
              {tableShare(total, total, locale)}
            </TableCell>
          </TableRow>
        </TableFooter>
      </Table>
    </Card>
  )
}
