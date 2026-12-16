import { createFileRoute, redirect } from '@tanstack/react-router'

import { EntryPage } from '@/components/ghg/entry-page'
import { effectiveState } from '@/lib/access'
import { formMethodologies } from '@/lib/ghg/api'
import { pageMethodology } from '@/lib/ghg/protocol'
import {
  categoryFromSlug,
  featureFor,
  methodologyFromSlug,
  methodologySlug,
} from '@/lib/ghg/questions'
import { entryPeriod, parsePeriodSearch, type PeriodSearch } from '@/lib/period'
import { featuresQuery } from '@/lib/session'

/** A site's entries for one GHG Protocol category, methodology and month (entries.md E1): an
 * unknown category opens C1, an unknown methodology the form's first. */
export const Route = createFileRoute(
  '/_org/ghg-emission/$siteId/scope-3/$categorySlug/$methodologySlug',
)({
  validateSearch: (search: Record<string, unknown>): PeriodSearch & { methodology?: string } => ({
    ...parsePeriodSearch(search),
    // Today a `methodology` in the query wins over the path (AssessmentFormDetailV2.tsx:134-136).
    ...(typeof search.methodology === 'string' ? { methodology: search.methodology } : {}),
  }),
  beforeLoad: async ({ context, params, search }) => {
    const found = categoryFromSlug(params.categorySlug)
    // Today this page skips the feature check the question page makes (entries.md quirk 16).
    const features = await context.queryClient.query(featuresQuery)
    if (effectiveState(features, featureFor(found.code)) !== 'enabled') {
      throw redirect({ to: '/feature-unavailable' })
    }
    const period = entryPeriod(search)
    const options = await formMethodologies(context.queryClient, found.code, period.year)
    const methodology = pageMethodology(
      found.code,
      search.methodology ?? methodologyFromSlug(params.methodologySlug),
      options,
    )
    const canonical = { categorySlug: found.slug, methodologySlug: methodologySlug(methodology) }
    if (
      period.redirect ||
      search.methodology !== undefined ||
      canonical.categorySlug !== params.categorySlug ||
      canonical.methodologySlug !== params.methodologySlug
    ) {
      throw redirect({
        to: '/ghg-emission/$siteId/scope-3/$categorySlug/$methodologySlug',
        params: { siteId: params.siteId, ...canonical },
        search: { month: String(period.month), year: String(period.year) },
        replace: true,
      })
    }
    return { code: found.code, methodology }
  },
  component: MethodologyPage,
})

function MethodologyPage() {
  const { siteId } = Route.useParams()
  const { code, methodology } = Route.useRouteContext()
  const { month, year } = entryPeriod(Route.useSearch())
  // A new category, methodology or month starts clean: no row in edit, no drawer open.
  return (
    <EntryPage
      key={`${code}-${methodology}-${year}-${month}`}
      siteId={siteId}
      step={{ code, methodology }}
      month={month}
      year={year}
    />
  )
}
