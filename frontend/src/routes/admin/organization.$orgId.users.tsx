import { createFileRoute } from '@tanstack/react-router'

import { CustomerUsers } from '@/components/admin/customer-users'
import { requireSection } from '@/lib/admin/guard'

export const Route = createFileRoute('/admin/organization/$orgId/users')({
  beforeLoad: ({ context }) => requireSection(context.queryClient, 'users'),
  component: CustomerUsers,
})
