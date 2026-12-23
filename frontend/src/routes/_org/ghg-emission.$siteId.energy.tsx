import { createFileRoute, redirect } from '@tanstack/react-router'

import { EnergyAnalyticsPage } from '@/components/ghg/summary/energy-analytics'
import { effectiveState } from '@/lib/access'
import { ENERGY_ROUTE } from '@/lib/ghg/summary'
import { entryPeriod, parsePeriodSearch } from '@/lib/period'
import { loadFeatures } from '@/lib/session'

/** A site's energy for one month (ADR 0036): GHG and the energy dashboard must be on, as today. */
export const Route = createFileRoute('/_org/ghg-emission/$siteId/energy')({
  validateSearch: parsePeriodSearch,
  beforeLoad: async ({ context, params, search }) => {
    const features = await loadFeatures(context.queryClient)
    const on = (key: string) => effectiveState(features, key) === 'enabled'
    if (!on('ghg') || !on('dashboards.environment.energy')) {
      throw redirect({ to: '/feature-unavailable' })
    }
    const { month, year, redirect: moved } = entryPeriod(search)
    if (moved) {
      throw redirect({
        to: ENERGY_ROUTE,
        params,
        search: { month: String(month), year: String(year) },
        replace: true,
      })
    }
  },
  component: EnergyRoute,
})

function EnergyRoute() {
  const { siteId } = Route.useParams()
  const { month, year } = entryPeriod(Route.useSearch())
  return <EnergyAnalyticsPage siteId={siteId} month={month} year={year} />
}
