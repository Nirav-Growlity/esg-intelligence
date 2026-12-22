import { createFileRoute, Link, Navigate, redirect, useNavigate } from '@tanstack/react-router'
import { Calculator, CircleCheck, ClipboardCheck } from 'lucide-react'
import { useTranslations } from 'use-intl'

import { useApprovalsGhgPendingReview } from '@/api/generated/approvals/approvals'
import type { SiteListRow } from '@/api/generated/model'
import { useSitesList } from '@/api/generated/sites/sites'
import { type ScopeColors, useChartTheme } from '@/components/charts/theme'
import { PageHeader } from '@/components/page-header'
import { PeriodPicker } from '@/components/period-picker'
import { ScopeTowers } from '@/components/sites/scope-towers'
import { SiteSearch, SiteTable } from '@/components/sites/site-table'
import { buttonVariants } from '@/components/ui/button'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { useFormatDate } from '@/lib/format'
import { useAmount } from '@/lib/ghg/api'
import { entryTarget, METHODOLOGY_ROUTE, QUESTION_ROUTE, siteEntry } from '@/lib/ghg/questions'
import { calendarNow, parsePeriodSearch, sitesPeriod } from '@/lib/period'
import { useFeatures, useSession } from '@/lib/session'
import { useSiteSearch } from '@/lib/sites'

// The year picker offers this year and the ten before it.
const YEARS_BACK = 10

/** The sites the user reaches, for the chosen month (sites.md, `/sites`): completion and
 * approved emission per scope, the totals, and the way into each site's entries. */
export const Route = createFileRoute('/_org/sites')({
  validateSearch: parsePeriodSearch,
  beforeLoad: ({ search }) => {
    const period = sitesPeriod(search)
    if (period.redirect) {
      throw redirect({ to: '/sites', search: { month: period.month, year: period.year } })
    }
  },
  component: SitesPage,
})

type ScopeKey = '1' | '2' | '3' | '3-ghg'

/** The scope columns by the org's Scope 3 choice (empty means both). */
function scopeKeys(selection: string): ScopeKey[] {
  if (selection === 'defra') return ['1', '2', '3']
  if (selection === 'ghg_protocol') return ['1', '2', '3-ghg']
  return ['1', '2', '3', '3-ghg']
}

function SitesPage() {
  const t = useTranslations('sites')
  const session = useSession()
  const scopes = useChartTheme().scopes
  const features = useFeatures()
  const formatDate = useFormatDate()
  const navigate = useNavigate({ from: Route.fullPath })
  const period = sitesPeriod(Route.useSearch())
  // A financial-year link has no single calendar month for the scope figures.
  const calendar = /^\d+$/.test(period.year)
  const list = useSitesList(
    calendar ? { month: Number(period.month), year: Number(period.year) } : undefined,
  )
  const search = useSiteSearch(list.data?.items)
  const entryMonth = calendar ? period.month : String(calendarNow().month)
  const entryYear = calendar ? period.year : String(calendarNow().year)
  // The org admin checks entries while maker-checker is on (sites.md, `/sites`).
  const checker = session.user.role === 'org_admin' && (session.org?.makerCheckerEnabled ?? false)
  const pending = useApprovalsGhgPendingReview({ query: { enabled: checker } }).data

  const only = list.data?.entryPage
  if (only) {
    if (!only.questionCode) return <Navigate to="/feature-unavailable" replace />
    const target = entryTarget(only.siteId, {
      code: only.questionCode,
      methodology: only.methodology ?? undefined,
    })
    const search = { month: entryMonth, year: entryYear }
    return target.to === METHODOLOGY_ROUTE ? (
      <Navigate to={METHODOLOGY_ROUTE} params={target.params} search={search} replace />
    ) : (
      <Navigate to={QUESTION_ROUTE} params={target.params} search={search} replace />
    )
  }

  return (
    <>
      <PageHeader
        title={t('title')}
        actions={
          <>
            {checker && pending?.enabled && (
              <Link
                to="/approval/pending-review"
                search={{ tab: 'ghg' }}
                className={buttonVariants({
                  variant: 'outline',
                  className:
                    'border-warning/40 bg-warning/10 text-warning hover:bg-warning/15 hover:text-warning',
                })}
              >
                <ClipboardCheck data-icon="inline-start" />
                {t('pendingReview', { count: pending.total })}
              </Link>
            )}
            {search.searchable && <SiteSearch value={search.query} onChange={search.setQuery} />}
            <PeriodPicker
              month={period.month}
              year={period.year}
              firstYear={calendarNow().year - YEARS_BACK}
              onChange={(next) => void navigate({ search: next })}
            />
          </>
        }
      />
      <SiteTable
        cards
        rows={search.rows}
        loading={list.isPending}
        error={list.isError}
        emptyText={t('empty')}
        extraColumns={[
          {
            header: t('columns.completion'),
            cell: (site) => (
              <ScopeCells
                site={site}
                selection={session.org?.scope3Selection ?? ''}
                scopes={scopes}
              />
            ),
          },
          {
            header: t('columns.total'),
            cell: (site) => (
              <Totals
                site={site}
                selection={session.org?.scope3Selection ?? ''}
                expiry={formatDate(session.org?.expiryDate)}
              />
            ),
          },
        ]}
        actions={(site) => {
          const target = siteEntry(features, site.id, entryMonth, entryYear)
          const verify = checker && (
            <Tooltip>
              <TooltipTrigger
                render={
                  <Link
                    to="/approval/ghg-emission/$siteId"
                    params={{ siteId: site.id }}
                    search={{ year: Number(entryYear), month: Number(entryMonth) }}
                    aria-label={`${t('verify')} ${site.name}`}
                    className={buttonVariants({ variant: 'ghost', size: 'icon-sm' })}
                  />
                }
              >
                <CircleCheck />
              </TooltipTrigger>
              <TooltipContent>{t('verify')}</TooltipContent>
            </Tooltip>
          )
          const calculate = target ? (
            <Link
              to="/ghg-emission/$siteId/$scopeSlug/$categorySlug"
              {...target}
              className={buttonVariants({ variant: 'outline', size: 'sm' })}
            >
              <Calculator data-icon="inline-start" />
              {t('scopeColumns.calculate')}
            </Link>
          ) : (
            <Link
              to="/feature-unavailable"
              className={buttonVariants({ variant: 'outline', size: 'sm' })}
            >
              <Calculator data-icon="inline-start" />
              {t('scopeColumns.calculate')}
            </Link>
          )
          return (
            <div className="flex items-center justify-end gap-1">
              {calculate}
              {verify}
            </div>
          )
        }}
      />
    </>
  )
}

/** Answered over total questions as a percentage with two decimals (GetSites.tsx:80). */
const percent = (progress: { answered: number; total: number } | undefined) =>
  progress && progress.total ? ((progress.answered / progress.total) * 100).toFixed(2) : '0.00'

// Each scope's tower in its dashboard hue (ADR 0031); both Scope 3 methods are Scope 3.
const SCOPE_HUE = { '1': 'scope1', '2': 'scope2', '3': 'scope3', '3-ghg': 'scope3' } as const

function ScopeCells({
  site,
  selection,
  scopes,
}: {
  site: SiteListRow
  selection: string
  scopes: ScopeColors
}) {
  const t = useTranslations('sites.scopeColumns')
  const amount = useAmount()
  const keys = scopeKeys(selection)
  const label = (key: ScopeKey) =>
    key === '1' || key === '2'
      ? t(key)
      : keys.length === 4
        ? t(key === '3' ? '3-defra' : '3-ghg')
        : t('3')
  return (
    <div className="flex items-center gap-5">
      <ScopeTowers
        towers={keys.map((key) => ({
          key,
          label: label(key),
          color: scopes[SCOPE_HUE[key]],
          ...site.completion[key],
        }))}
      />
      <ul className="grid flex-1 grid-cols-[1fr_auto_auto] gap-x-3 gap-y-2 text-xs whitespace-nowrap">
        {keys.map((key) => (
          <li key={key} className="col-span-3 grid grid-cols-subgrid items-center">
            <span className="flex items-center gap-2 text-muted-foreground">
              <span
                aria-hidden
                className="size-2 rounded-xs"
                style={{ backgroundColor: scopes[SCOPE_HUE[key]] }}
              />
              {label(key)}
            </span>
            <span className="text-right tabular-nums">
              {amount(Number(site.emission[key] ?? 0))}{' '}
              <span className="text-muted-foreground">{t('unit')}</span>
            </span>
            <span className="text-right font-medium tabular-nums">
              {percent(site.completion[key])}%
            </span>
          </li>
        ))}
      </ul>
    </div>
  )
}

function Totals({
  site,
  selection,
  expiry,
}: {
  site: SiteListRow
  selection: string
  expiry: string
}) {
  const t = useTranslations('sites.scopeColumns')
  const tc = useTranslations('sites.columns')
  const amount = useAmount()
  const value = (key: ScopeKey) => Number(site.emission[key] ?? 0)
  const base = value('1') + value('2')
  const figure = (amountValue: number, label?: string) => (
    <span className="grid gap-0.5">
      {label && <span className="text-xs text-muted-foreground">{label}</span>}
      <span className="text-base leading-tight font-medium tabular-nums">
        {amount(amountValue)}
      </span>
    </span>
  )
  return (
    <div className="grid min-w-48 gap-2.5 whitespace-nowrap">
      {selection === 'defra' || selection === 'ghg_protocol' ? (
        figure(base + value(selection === 'defra' ? '3' : '3-ghg'))
      ) : (
        <>
          {figure(base + value('3'), t('totalDefra'))}
          {figure(base + value('3-ghg'), t('totalGhgProtocol'))}
        </>
      )}
      <span className="text-xs text-muted-foreground">
        {tc('expiryDate')}: <span className="text-foreground tabular-nums">{expiry}</span>
      </span>
    </div>
  )
}
