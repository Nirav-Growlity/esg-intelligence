import { createFileRoute, redirect, useNavigate } from '@tanstack/react-router'

import { FactorsOverview } from '@/components/factors/overview'
import { parseFactorSearch } from '@/lib/factors'
import { requireGrant } from '@/lib/session'

export const Route = createFileRoute('/admin/emission-factors/')({
  validateSearch: parseFactorSearch,
  beforeLoad: async ({ context, search }) => {
    await requireGrant(context.queryClient, 'emission_factors.view')
    // Links from before each question had a page of its own.
    if (search.question) {
      throw redirect({
        to: '/admin/emission-factors/$question',
        params: { question: search.question },
        search: { method: search.method, year: search.year },
        replace: true,
      })
    }
  },
  component: EmissionFactorsPage,
})

function EmissionFactorsPage() {
  const navigate = useNavigate({ from: Route.fullPath })
  return (
    <FactorsOverview
      search={Route.useSearch()}
      onSearch={(search) => void navigate({ search, replace: true, resetScroll: false })}
    />
  )
}
