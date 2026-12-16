import { createFileRoute, redirect } from '@tanstack/react-router'

import { parseDashboardSearch } from '@/lib/dashboard/filters'
import { ALL_SITES } from '@/lib/dashboard/sites'

/** `/ghg-emission/dashboard` without a site is the all-sites view, as today's optional slug. */
export const Route = createFileRoute('/_org/ghg-emission/dashboard/')({
  validateSearch: parseDashboardSearch,
  beforeLoad: ({ search }) => {
    throw redirect({ to: '/ghg-emission/dashboard/$site', params: { site: ALL_SITES }, search })
  },
})
