import { createFileRoute } from '@tanstack/react-router'

import { CustomerPlan } from '@/components/admin/customer-plan'
import { requireSection } from '@/lib/admin/guard'

export const Route = createFileRoute('/admin/organization/$orgId/plan')({
  beforeLoad: ({ context }) => requireSection(context.queryClient, 'plan'),
  component: CustomerPlan,
})
