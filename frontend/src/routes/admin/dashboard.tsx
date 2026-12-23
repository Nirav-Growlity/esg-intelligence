import { createFileRoute, useNavigate } from '@tanstack/react-router'

import { StaffDashboard } from '@/components/staff-dashboard'
import { requireGrant } from '@/lib/session'
import { parseStaffSearch } from '@/lib/staff-dashboard'

export const Route = createFileRoute('/admin/dashboard')({
  validateSearch: (raw: Record<string, unknown>) => parseStaffSearch(raw),
  beforeLoad: ({ context }) => requireGrant(context.queryClient, 'dashboard.view'),
  component: AdminDashboard,
})

function AdminDashboard() {
  const search = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  return (
    <StaffDashboard
      search={search}
      onSearch={(next) => void navigate({ search: next, resetScroll: false })}
    />
  )
}
