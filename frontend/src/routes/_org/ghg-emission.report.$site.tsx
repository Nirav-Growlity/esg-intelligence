import { createFileRoute, redirect } from '@tanstack/react-router'

import { GhgReportPage } from '@/components/reports/ghg-report-page'
import { effectiveState } from '@/lib/access'
import { parseReportSearch, siteIdsFor, withoutSites } from '@/lib/reports/ghg'
import { featuresQuery } from '@/lib/session'

/** `/ghg-emission/report/$site`: `allsites` or one site id (reports.md "Screens"). */
export const Route = createFileRoute('/_org/ghg-emission/report/$site')({
  validateSearch: parseReportSearch,
  beforeLoad: async ({ context }) => {
    const features = await context.queryClient.query(featuresQuery)
    if (effectiveState(features, 'reports.ghg.preview') !== 'enabled') {
      throw redirect({ to: '/feature-unavailable' })
    }
  },
  component: GhgReportSitePage,
})

function GhgReportSitePage() {
  const { site } = Route.useParams()
  const search = withoutSites(Route.useSearch())
  return <GhgReportPage siteIds={siteIdsFor(site)} search={search} />
}
