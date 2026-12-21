import { createFileRoute, redirect } from '@tanstack/react-router'

import { GhgReportPage } from '@/components/reports/ghg-report-page'
import { effectiveState } from '@/lib/access'
import { parseReportSearch, siteTarget, splitSites, withoutSites } from '@/lib/reports/ghg'
import { featuresQuery } from '@/lib/session'

/** `/ghg-emission/report`: several sites in `?sites=a,b`; none or one goes to its own path. */
export const Route = createFileRoute('/_org/ghg-emission/report/')({
  validateSearch: parseReportSearch,
  beforeLoad: async ({ context, search }) => {
    const features = await context.queryClient.query(featuresQuery)
    if (effectiveState(features, 'reports.ghg.preview') !== 'enabled') {
      throw redirect({ to: '/feature-unavailable' })
    }
    const target = siteTarget(splitSites(search.sites))
    if (!('sites' in target)) {
      throw redirect({
        to: '/ghg-emission/report/$site',
        params: { site: target.site },
        search: withoutSites(search),
        replace: true,
      })
    }
  },
  component: GhgReportSitesPage,
})

function GhgReportSitesPage() {
  const search = Route.useSearch()
  return <GhgReportPage siteIds={splitSites(search.sites)} search={search} />
}
