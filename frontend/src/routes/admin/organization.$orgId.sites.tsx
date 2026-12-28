import { createFileRoute } from '@tanstack/react-router'

import { CustomerSites } from '@/components/admin/customer-sites'
import { requireSection } from '@/lib/admin/guard'

export const Route = createFileRoute('/admin/organization/$orgId/sites')({
  beforeLoad: ({ context }) => requireSection(context.queryClient, 'sites'),
  component: SitesOfCustomer,
})

function SitesOfCustomer() {
  return <CustomerSites orgId={Route.useParams().orgId} />
}
