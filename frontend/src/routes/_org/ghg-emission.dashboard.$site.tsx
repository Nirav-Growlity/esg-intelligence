import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { createFileRoute, Navigate, redirect, useNavigate } from '@tanstack/react-router'
import { useTranslations } from 'use-intl'

import { ApiError } from '@/api/fetcher'
import { getDashboardGhgQueryOptions } from '@/api/generated/dashboard/dashboard'
import { DashboardContent } from '@/components/dashboard/ghg-dashboard'
import { FiltersBar } from '@/components/dashboard/filters-bar'
import {
  DashboardError,
  DashboardSkeleton,
  EmptyDashboard,
  ForbiddenSite,
} from '@/components/dashboard/states'
import { PageHeader } from '@/components/page-header'
import { Skeleton } from '@/components/ui/skeleton'
import { showsGhgDashboard } from '@/lib/access'
import {
  apiParams,
  type Filters,
  needsRedirect,
  parseDashboardSearch,
  resolveFilters,
  toSearch,
} from '@/lib/dashboard/filters'
import { ALL_SITES, offersAllSites, siteRedirect } from '@/lib/dashboard/sites'
import { loadFeatures, useSession } from '@/lib/session'

/** The GHG dashboard (dashboard.md S1): one org's totals for a period and site, every filter in
 * the URL. `site` is `allsites` or a site id. */
export const Route = createFileRoute('/_org/ghg-emission/dashboard/$site')({
  validateSearch: parseDashboardSearch,
  beforeLoad: async ({ context, params, search }) => {
    const features = await loadFeatures(context.queryClient)
    if (!showsGhgDashboard(features)) throw redirect({ to: '/feature-unavailable' })
    const filters = resolveFilters(search)
    if (needsRedirect(search, filters)) {
      throw redirect({
        to: '/ghg-emission/dashboard/$site',
        params,
        search: toSearch(filters),
        replace: true,
      })
    }
  },
  component: DashboardPage,
})

function DashboardPage() {
  const t = useTranslations('dashboard')
  const { site } = Route.useParams()
  const search = Route.useSearch()
  const filters = resolveFilters(search)
  const session = useSession()
  const navigate = useNavigate({ from: Route.fullPath })
  const query = useQuery({
    ...getDashboardGhgQueryOptions(apiParams(filters, site)),
    placeholderData: keepPreviousData,
  })

  // The filters sit beside their charts, so choosing one leaves the page where it is.
  const setFilters = (next: Filters) =>
    void navigate({ search: toSearch(next), resetScroll: false })
  const setSite = (next: string) =>
    void navigate({
      to: '/ghg-emission/dashboard/$site',
      params: { site: next },
      search: toSearch(filters),
    })

  if (query.error instanceof ApiError && query.error.status === 404) {
    // A stale or malformed site link falls back to all sites, query kept (page.tsx:47).
    return (
      <Navigate
        to="/ghg-emission/dashboard/$site"
        params={{ site: ALL_SITES }}
        search={search}
        replace
      />
    )
  }
  if (query.error instanceof ApiError && query.error.status === 403) return <ForbiddenSite />

  const data = query.data
  if (data && !data.orgHasSites) return <EmptyDashboard />
  const moveTo = data ? siteRedirect(site, data, session.user.role) : null
  if (moveTo) {
    return (
      <Navigate
        to="/ghg-emission/dashboard/$site"
        params={{ site: moveTo }}
        search={search}
        replace
      />
    )
  }

  return (
    <>
      <PageHeader
        title={t('title')}
        actions={
          data ? (
            <FiltersBar
              filters={filters}
              site={site}
              sites={data.sites}
              allSites={offersAllSites(data, session.user.role)}
              onFilters={setFilters}
              onSite={setSite}
            />
          ) : (
            !query.isError && <Skeleton aria-hidden className="h-8 w-72" />
          )
        }
      />
      {query.isError && !data ? (
        <DashboardError onRetry={() => void query.refetch()} />
      ) : !data ? (
        <DashboardSkeleton />
      ) : (
        <div className="grid animate-reveal gap-6">
          {query.isError ? (
            <DashboardError onRetry={() => void query.refetch()} />
          ) : (
            <DashboardContent
              data={data}
              filters={filters}
              site={site}
              stale={query.isPlaceholderData}
              onFilters={setFilters}
            />
          )}
        </div>
      )}
    </>
  )
}
