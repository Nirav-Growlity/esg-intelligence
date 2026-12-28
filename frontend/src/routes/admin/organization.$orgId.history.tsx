import { createFileRoute, useNavigate } from '@tanstack/react-router'

import { CustomerHistory, type HistorySearch } from '@/components/admin/customer-history'
import { requireSection } from '@/lib/admin/guard'
import { parseAuditSearch } from '@/lib/audit'

export const Route = createFileRoute('/admin/organization/$orgId/history')({
  validateSearch: (raw): HistorySearch => {
    const search: HistorySearch = parseAuditSearch(raw)
    // The page is about one organization already.
    delete search.orgId
    delete search.platformOnly
    if (raw.log === 'admin') search.log = 'admin'
    return search
  },
  beforeLoad: ({ context }) => requireSection(context.queryClient, 'history'),
  component: HistoryOfCustomer,
})

function HistoryOfCustomer() {
  const search = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  return (
    <CustomerHistory
      search={search}
      onSearch={(next) => void navigate({ search: next, resetScroll: false })}
    />
  )
}
