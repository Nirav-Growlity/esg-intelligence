import { keepPreviousData } from '@tanstack/react-query'
import { Link, Navigate, useNavigate } from '@tanstack/react-router'
import { ArrowLeft, ShieldX, TriangleAlert } from 'lucide-react'
import { useLocale, useTranslations } from 'use-intl'

import { ApiError } from '@/api/fetcher'
import { useReportsGhgPreview } from '@/api/generated/reports/reports'
import { useSitesList } from '@/api/generated/sites/sites'
import { DeadEnd } from '@/components/dead-end'
import { Button, buttonVariants } from '@/components/ui/button'
import {
  type MeasurementYear,
  offersAllSites,
  reportBody,
  type ReportSearch,
  siteName,
  siteTarget,
  withoutSites,
} from '@/lib/reports/ghg'
import { useFeatures, useSession } from '@/lib/session'

import { GhgReportFilters } from './ghg-report-filters'
import { GhgReportSkeleton, GhgReportView } from './ghg-report-view'
import { ReportActions } from './report-actions'

/** The GHG report page (reports.md "Screens"): the report for the chosen sites and period, with
 * its PDF, Excel and summary report actions. */
export function GhgReportPage({ siteIds, search }: { siteIds: string[]; search: ReportSearch }) {
  const t = useTranslations('reports.ghg')
  const locale = useLocale()
  const session = useSession()
  const features = useFeatures()
  const navigate = useNavigate()
  const sites = useSitesList()
  const items = sites.data?.items ?? []
  const name = siteName(siteIds, items, t('allSites'))
  const query = useReportsGhgPreview(
    {
      siteId: siteIds.join(',') || undefined,
      myear: search.myear,
      start: search.start,
      end: search.end,
      locale,
      siteName: name,
    },
    { query: { enabled: sites.isSuccess, placeholderData: keepPreviousData } },
  )

  const go = (ids: string[], next: ReportSearch) => {
    const rest = withoutSites(next)
    const target = siteTarget(ids)
    if ('sites' in target) {
      void navigate({ to: '/ghg-emission/report', search: { ...rest, sites: target.sites } })
    } else {
      void navigate({
        to: '/ghg-emission/report/$site',
        params: { site: target.site },
        search: rest,
      })
    }
  }

  if (sites.isSuccess) {
    // A stale or foreign site falls back to the sites still reachable (or all sites), and a
    // restricted user with one site goes to it (report/page.tsx:63, [site_token]/page.tsx:33).
    const known = siteIds.filter((id) => items.some((site) => site.id === id))
    const fallback =
      known.length === 0 && !offersAllSites(session.user.role, items) && items.length === 1
        ? [items[0].id]
        : known
    if (fallback.length !== siteIds.length || fallback.some((id, i) => id !== siteIds[i])) {
      const target = siteTarget(fallback)
      const rest = withoutSites(search)
      return 'sites' in target ? (
        <Navigate to="/ghg-emission/report" search={{ ...rest, sites: target.sites }} replace />
      ) : (
        <Navigate
          to="/ghg-emission/report/$site"
          params={{ site: target.site }}
          search={rest}
          replace
        />
      )
    }
  }

  const data = query.data
  const forbidden = query.error instanceof ApiError && query.error.status === 403

  return (
    <>
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex min-w-0 items-center gap-3">
          <Link
            to="/reports"
            aria-label={t('back')}
            title={t('back')}
            className={buttonVariants({ variant: 'outline', size: 'icon' })}
          >
            <ArrowLeft />
          </Link>
          <h1 className="min-w-0 text-xl font-semibold tracking-[-0.015em] text-balance">
            {data?.title ?? t('title')}
          </h1>
        </div>
        {data && (
          <div className="flex flex-wrap items-center gap-2">
            <ReportActions
              features={features}
              sites={items}
              siteIds={siteIds}
              request={() =>
                reportBody({ ids: siteIds, search, start: data.start, end: data.end, locale, name })
              }
            />
          </div>
        )}
      </div>

      {forbidden ? (
        <DeadEnd icon={ShieldX} label="403" title={t('forbidden')} />
      ) : query.isError && !data ? (
        <DeadEnd
          icon={TriangleAlert}
          title={t('loadFailed')}
          action={
            <Button variant="outline" onClick={() => void query.refetch()}>
              {t('retry')}
            </Button>
          }
        />
      ) : !data ? (
        <GhgReportSkeleton />
      ) : (
        <div className="grid gap-6">
          <GhgReportFilters
            sites={items}
            siteIds={siteIds}
            measurementYear={(search.myear ?? data.measurementYear) as MeasurementYear}
            start={data.start}
            end={data.end}
            onSites={(ids) => go(ids, search)}
            onMeasurementYear={(myear) => go(siteIds, { myear })}
            onPeriod={(period) => go(siteIds, { ...search, ...period })}
          />
          <GhgReportView report={data} stale={query.isPlaceholderData} />
        </div>
      )}
    </>
  )
}
