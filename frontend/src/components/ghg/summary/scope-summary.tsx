import { keepPreviousData } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'
import { ArrowDownNarrowWide, ArrowDownWideNarrow } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useTranslations } from 'use-intl'

import { useDashboardScopeSummary } from '@/api/generated/dashboard/dashboard'
import type { ScopeSummary } from '@/api/generated/model'
import { scopeTheme, useChartTheme } from '@/components/charts/theme'
import { PeriodFilter } from '@/components/dashboard/filters-bar'
import { SiteShell } from '@/components/ghg/site-shell'
import { PageHeader } from '@/components/page-header'
import { Button } from '@/components/ui/button'
import { Card, CardAction, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { effectiveState } from '@/lib/access'
import { rankedColors } from '@/lib/dashboard/charts'
import type { Filters } from '@/lib/dashboard/filters'
import { toNumber } from '@/lib/dashboard/format'
import type { ScopeKey } from '@/lib/ghg/questions'
import {
  AVOIDED,
  type EntryMonth,
  SCOPE_SUMMARY_ROUTE,
  summaryScopeSlug,
  summarySearch,
} from '@/lib/ghg/summary'
import { useStepNames } from '@/lib/ghg/use-step-names'
import { useFeatures } from '@/lib/session'
import { cn } from '@/lib/utils'

import { Inventory, type InventoryRow } from './inventory'
import {
  ActiveCard,
  CardGrid,
  CompletionCard,
  FigureCard,
  HighestCard,
  TotalCard,
} from './scope-cards'
import { Scope3Breakdown } from './scope3-breakdown'
import { SourceList } from './source-list'
import { BlockSkeleton, CardsSkeleton, SummaryError } from './states'
import { TrendCard } from './trend-card'

interface PageProps {
  siteId: string
  scope: ScopeKey
  filters: Filters
  entry: EntryMonth
}

/** One scope of one site over a period (ADR 0036): today's Scope 1, 2 and 3 summaries. */
export function ScopeSummaryPage({ siteId, scope, filters, entry }: PageProps) {
  const t = useTranslations('summary')
  const navigate = useNavigate()
  const name = useScopeName(scope)
  const { fromYear, fromMonth, toYear, toMonth, yearType } = filters
  const query = useDashboardScopeSummary(
    { siteId, scope, fromYear, fromMonth, toYear, toMonth, timeframe: yearType === 'TIMEFRAME' },
    { query: { placeholderData: keepPreviousData } },
  )
  const setFilters = (next: Filters) =>
    void navigate({
      to: SCOPE_SUMMARY_ROUTE,
      params: { siteId, scopeSlug: summaryScopeSlug(scope) },
      search: summarySearch(next, entry),
      resetScroll: false,
    })
  const data = query.data

  return (
    <SiteShell
      place={{ siteId, page: { kind: 'scope', scope }, ...entry, filters }}
      name={t('nav.summary')}
    >
      <div>
        <PageHeader
          title={t('scope.emissions', { scope: name })}
          actions={<PeriodFilter filters={filters} onFilters={setFilters} />}
        />
        {query.isError ? (
          <SummaryError error={query.error} onRetry={() => void query.refetch()} />
        ) : !data ? (
          <div className="grid gap-6">
            <CardsSkeleton />
            <BlockSkeleton className="h-80" />
          </div>
        ) : (
          <div
            aria-busy={query.isPlaceholderData}
            className={cn(
              'grid animate-reveal gap-6 transition-opacity duration-200',
              query.isPlaceholderData && 'opacity-60',
            )}
          >
            {scope === '1' || scope === '2' ? (
              <OwnScope scope={scope} name={name} summary={data} filters={filters} />
            ) : (
              <Scope3
                siteId={siteId}
                scope={scope}
                summary={data}
                filters={filters}
                entry={entry}
              />
            )}
          </div>
        )}
      </div>
    </SiteShell>
  )
}

/** "Scope 1", and Scope 3 with its method. */
function useScopeName(scope: ScopeKey) {
  const t = useTranslations('dashboard.kpis')
  if (scope === '3') return t('scope3Defra')
  if (scope === '3-ghg') return t('scope3GhgProtocol')
  return scope === '1' ? t('scope1') : t('scope2')
}

/** Scope 1 or 2: the cards, the sources beside the trend, and the inventory. */
function OwnScope({
  scope,
  name,
  summary,
  filters,
}: {
  scope: '1' | '2'
  name: string
  summary: ScopeSummary
  filters: Filters
}) {
  const t = useTranslations('summary.scope')
  const { listName } = useStepNames(filters.fromYear, false)
  const base = useChartTheme()
  // The largest question leads in the scope's own hue, as on the dashboard (ADR 0031).
  const theme = useMemo(() => scopeTheme(base, scope === '1' ? 'scope1' : 'scope2'), [base, scope])
  const [largestFirst, setLargestFirst] = useState(true)
  const colors = useMemo(
    () =>
      rankedColors(
        summary.categories.map((category, slot) => ({
          key: category.code,
          slot,
          values: [toNumber(category.emission)],
        })),
        theme,
      ),
    [summary, theme],
  )
  const total = toNumber(summary.total)
  const rows: InventoryRow[] = summary.categories
    .map((category) => ({
      ...category,
      name: listName(category.code),
      color: colors[category.code],
      avoided: category.code === AVOIDED,
    }))
    .toSorted((a, b) => toNumber(b.emission) - toNumber(a.emission))
  const sources = rows.map((row) => ({
    code: row.code,
    name: row.name,
    value: toNumber(row.emission),
    color: row.color,
    avoided: row.avoided,
    parts: row.sources.map((source) => ({
      key: source.name,
      name: source.name,
      value: toNumber(source.emission),
    })),
  }))
  const active = sources.filter((row) => row.value > 0)
  const SortIcon = largestFirst ? ArrowDownWideNarrow : ArrowDownNarrowWide

  return (
    <>
      <CardGrid>
        <TotalCard
          title={t('total', { scope: name })}
          summary={summary}
          yearType={filters.yearType}
          color={theme.lead}
        />
        <HighestCard title={t('highestSource')} scopeName={name} top={active.at(0)} total={total} />
        <ActiveCard active={active.length} all={rows.length} />
        <CompletionCard progress={summary.progress} />
      </CardGrid>
      <div className="@container">
        <div className="grid items-start gap-4 @4xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
          <Card>
            <CardHeader className="items-center">
              <CardTitle>
                <h2>{t('bySource')}</h2>
              </CardTitle>
              <CardAction>
                <Button
                  variant="outline"
                  size="sm"
                  aria-label={`${t('sort')}: ${largestFirst ? t('highest') : t('lowest')}`}
                  onClick={() => setLargestFirst(!largestFirst)}
                >
                  <SortIcon />
                  {largestFirst ? t('highest') : t('lowest')}
                </Button>
              </CardAction>
            </CardHeader>
            <CardContent>
              <SourceList rows={largestFirst ? sources : sources.toReversed()} total={total} />
            </CardContent>
          </Card>
          <TrendCard
            title={t('trend', { scope: name })}
            summary={summary}
            names={Object.fromEntries(rows.map((row) => [row.code, row.name]))}
            colors={colors}
            theme={theme}
          />
        </div>
      </div>
      <Inventory
        title={t('inventory', { scope: name })}
        fileName={`Scope${scope}_Emissions_Detail.csv`}
        rows={rows}
        total={total}
      />
    </>
  )
}

/** Scope 3 by one method, with the way to the other for an org on both. */
function Scope3({
  siteId,
  scope,
  summary,
  filters,
  entry,
}: Omit<PageProps, 'scope'> & { scope: '3' | '3-ghg'; summary: ScopeSummary }) {
  const t = useTranslations('summary.scope')
  const tk = useTranslations('dashboard.kpis')
  const navigate = useNavigate()
  const features = useFeatures()
  const theme = useChartTheme()
  const protocol = scope === '3-ghg'
  const { listName } = useStepNames(filters.fromYear, protocol)
  const both =
    effectiveState(features, 'ghg.scope3.defra') === 'enabled' &&
    effectiveState(features, 'ghg.scope3.protocol') === 'enabled'
  const total = toNumber(summary.total)
  const ranked = summary.categories
    .map((category) => ({ name: listName(category.code), value: toNumber(category.emission) }))
    .toSorted((a, b) => b.value - a.value)
  const active = ranked.filter((category) => category.value > 0)

  return (
    <>
      <CardGrid>
        <TotalCard
          title={t('total', { scope: tk('scope3') })}
          summary={summary}
          yearType={filters.yearType}
          color={theme.scopes.scope3}
        />
        <HighestCard
          title={t('highestContributor')}
          scopeName={tk('scope3')}
          top={active.at(0)}
          total={total}
        />
        <ActiveCard active={active.length} all={ranked.length} />
        <FigureCard title={tk('method')}>
          {both ? (
            <ToggleGroup
              aria-label={tk('method')}
              variant="outline"
              size="sm"
              spacing={0}
              value={[scope]}
              onValueChange={(next) => {
                const picked = next[0]
                if (picked !== '3' && picked !== '3-ghg') return
                void navigate({
                  to: SCOPE_SUMMARY_ROUTE,
                  params: { siteId, scopeSlug: summaryScopeSlug(picked) },
                  search: summarySearch(filters, entry),
                  resetScroll: false,
                })
              }}
            >
              <ToggleGroupItem value="3" className="px-3">
                {tk('defra')}
              </ToggleGroupItem>
              <ToggleGroupItem value="3-ghg" className="px-3">
                {tk('ghgProtocol')}
              </ToggleGroupItem>
            </ToggleGroup>
          ) : (
            <p className="text-2xl leading-tight font-medium tracking-[-0.01em]">
              {protocol ? tk('ghgProtocol') : tk('defra')}
            </p>
          )}
        </FigureCard>
      </CardGrid>
      <Scope3Breakdown
        title={t('byCategory')}
        categories={summary.categories}
        total={total}
        year={filters.fromYear}
        protocol={protocol}
      />
    </>
  )
}
