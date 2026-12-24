import { createFileRoute } from '@tanstack/react-router'

import { CustomerRequests } from '@/components/admin/customer-requests'
import { requireSection } from '@/lib/admin/guard'

export const Route = createFileRoute('/admin/organization/$orgId/requests')({
  beforeLoad: ({ context }) => requireSection(context.queryClient, 'requests'),
  component: RequestsOfCustomer,
})

function RequestsOfCustomer() {
  return <CustomerRequests orgId={Route.useParams().orgId} />
}
