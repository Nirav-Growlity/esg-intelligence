import { createFileRoute, redirect } from '@tanstack/react-router'

import { SiteSummaryPage } from '@/components/ghg/summary/site-summary'
import { effectiveState } from '@/lib/access'
import {
  parseSummarySearch,
  SITE_SUMMARY_ROUTE,
  summarySearch,
  summaryView,
} from '@/lib/ghg/summary'
import { loadFeatures } from '@/lib/session'

/** Every scope of a site over a period (ADR 0036). */
export const Route = createFileRoute('/_org/ghg-emission/$siteId/summary')({
  validateSearch: parseSummarySearch,
  beforeLoad: async ({ context, params, search }) => {
    const features = await loadFeatures(context.queryClient)
    if (effectiveState(features, 'ghg') !== 'enabled') {
      throw redirect({ to: '/feature-unavailable' })
    }
    const { filters, entry, redirect: moved } = summaryView(search)
    if (moved) {
      throw redirect({
        to: SITE_SUMMARY_ROUTE,
        params,
        search: summarySearch(filters, entry),
        replace: true,
      })
    }
  },
  component: SiteSummaryRoute,
})

function SiteSummaryRoute() {
  const { siteId } = Route.useParams()
  const { filters, entry } = summaryView(Route.useSearch())
  return <SiteSummaryPage siteId={siteId} filters={filters} entry={entry} />
}
