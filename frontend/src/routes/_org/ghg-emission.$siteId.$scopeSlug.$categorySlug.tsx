import { createFileRoute, redirect } from '@tanstack/react-router'

import { EntryPage } from '@/components/ghg/entry-page'
import { effectiveState } from '@/lib/access'
import { formMethodologies } from '@/lib/ghg/api'
import { pageMethodology } from '@/lib/ghg/protocol'
import {
  category,
  entryTarget,
  featureFor,
  fromSlugs,
  isProtocol,
  METHODOLOGY_ROUTE,
  QUESTION_ROUTE,
} from '@/lib/ghg/questions'
import { entryPeriod, parsePeriodSearch, type PeriodSearch } from '@/lib/period'
import { featuresQuery } from '@/lib/session'

/** A site's entries for one question and month (entries.md E1-E11): the form, the month's
 * rows, their history, bulk import, and the way through the scope's questions. A GHG Protocol
 * slug opens that category's methodology page. */
export const Route = createFileRoute('/_org/ghg-emission/$siteId/$scopeSlug/$categorySlug')({
  validateSearch: (search: Record<string, unknown>): PeriodSearch & { methodology?: string } => ({
    ...parsePeriodSearch(search),
    // Today's category form puts its methodology in the query (formClient.tsx:98-110).
    ...(typeof search.methodology === 'string' ? { methodology: search.methodology } : {}),
  }),
  beforeLoad: async ({ context, params, search }) => {
    const found = fromSlugs(params.scopeSlug, params.categorySlug)
    const features = await context.queryClient.query(featuresQuery)
    if (effectiveState(features, featureFor(found.code)) !== 'enabled') {
      throw redirect({ to: '/feature-unavailable' })
    }
    const period = entryPeriod(search)
    const periodSearch = { month: String(period.month), year: String(period.year) }
    if (isProtocol(found.code)) {
      // The category's form opens on the methodology asked for, else its first option.
      const options = await formMethodologies(context.queryClient, found.code, period.year)
      const wanted =
        search.methodology ?? options?.at(0)?.value ?? category(found.code).methodologies[0]
      const target = entryTarget(params.siteId, {
        code: found.code,
        methodology: pageMethodology(found.code, wanted, options),
      })
      if (target.to === METHODOLOGY_ROUTE) {
        throw redirect({
          to: target.to,
          params: target.params,
          search: periodSearch,
          replace: true,
        })
      }
    }
    const canonical = entryTarget(params.siteId, { code: found.code })
    if (
      canonical.to === QUESTION_ROUTE &&
      (period.redirect ||
        search.methodology !== undefined ||
        canonical.params.scopeSlug !== params.scopeSlug ||
        canonical.params.categorySlug !== params.categorySlug)
    ) {
      throw redirect({
        to: canonical.to,
        params: canonical.params,
        search: periodSearch,
        replace: true,
      })
    }
    return { code: found.code }
  },
  component: QuestionPage,
})

function QuestionPage() {
  const { siteId } = Route.useParams()
  const { code } = Route.useRouteContext()
  const { month, year } = entryPeriod(Route.useSearch())
  // A new question or month starts clean: no row in edit, no drawer open.
  return (
    <EntryPage
      key={`${code}-${year}-${month}`}
      siteId={siteId}
      step={{ code }}
      month={month}
      year={year}
    />
  )
}
