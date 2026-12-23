import { createFileRoute, redirect } from '@tanstack/react-router'

import { ScopeSummaryPage } from '@/components/ghg/summary/scope-summary'
import { effectiveState } from '@/lib/access'
import { SCOPE_TABS } from '@/lib/ghg/questions'
import {
  parseSummarySearch,
  SCOPE_SUMMARY_ROUTE,
  scopeFromSlug,
  SITE_SUMMARY_ROUTE,
  summaryScopeSlug,
  summarySearch,
  summaryView,
} from '@/lib/ghg/summary'
import { loadFeatures } from '@/lib/session'

/** One scope of a site over a period (ADR 0036). The slug is `scope-1`, `scope-2`, `scope-3`
 * (DEFRA) or `scope-3-ghg`, as today; any other opens the site summary. */
export const Route = createFileRoute('/_org/ghg-emission/$siteId/$scopeSlug/summary')({
  validateSearch: parseSummarySearch,
  beforeLoad: async ({ context, params, search }) => {
    const { filters, entry, redirect: moved } = summaryView(search)
    const canonical = summarySearch(filters, entry)
    const scope = scopeFromSlug(params.scopeSlug)
    if (!scope) {
      throw redirect({
        to: SITE_SUMMARY_ROUTE,
        params: { siteId: params.siteId },
        search: canonical,
        replace: true,
      })
    }
    const features = await loadFeatures(context.queryClient)
    const feature = SCOPE_TABS.find((tab) => tab.scope === scope)?.feature ?? 'ghg'
    if (
      effectiveState(features, 'ghg') !== 'enabled' ||
      effectiveState(features, feature) !== 'enabled'
    ) {
      throw redirect({ to: '/feature-unavailable' })
    }
    const scopeSlug = summaryScopeSlug(scope)
    if (moved || scopeSlug !== params.scopeSlug) {
      throw redirect({
        to: SCOPE_SUMMARY_ROUTE,
        params: { siteId: params.siteId, scopeSlug },
        search: canonical,
        replace: true,
      })
    }
    return { scope }
  },
  component: ScopeSummaryRoute,
})

function ScopeSummaryRoute() {
  const { siteId } = Route.useParams()
  const { scope } = Route.useRouteContext()
  const { filters, entry } = summaryView(Route.useSearch())
  // A new scope starts clean: no filter text, the largest source first.
  return (
    <ScopeSummaryPage key={scope} siteId={siteId} scope={scope} filters={filters} entry={entry} />
  )
}
