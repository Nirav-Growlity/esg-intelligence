import { createFileRoute } from '@tanstack/react-router'

import { CustomerOverview } from '@/components/admin/customer-overview'
import { requireSection } from '@/lib/admin/guard'

export const Route = createFileRoute('/admin/organization/$orgId/')({
  beforeLoad: ({ context }) => requireSection(context.queryClient, 'overview'),
  component: CustomerOverview,
})
