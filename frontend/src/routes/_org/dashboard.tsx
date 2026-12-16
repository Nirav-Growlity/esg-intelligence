import { createFileRoute, redirect } from '@tanstack/react-router'

import { parseDashboardSearch } from '@/lib/dashboard/filters'
import { ALL_SITES } from '@/lib/dashboard/sites'

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i

/** Today's `/dashboard` sends GHG views to the clean route (dashboard.md O2): `siteId` becomes
 * the path's site, `allsites` when absent or not a site id; the period parameters carry over.
 * The other dashboards it hosts are outside the first release. */
export const Route = createFileRoute('/_org/dashboard')({
  validateSearch: (search: Record<string, unknown>) => ({
    ...parseDashboardSearch(search),
    siteId: typeof search.siteId === 'string' ? search.siteId : undefined,
  }),
  beforeLoad: ({ search }) => {
    const { siteId, ...rest } = search
    throw redirect({
      to: '/ghg-emission/dashboard/$site',
      params: { site: siteId && UUID.test(siteId) ? siteId : ALL_SITES },
      search: rest,
    })
  },
})
