import { createFileRoute } from '@tanstack/react-router'

import { CreateOrg } from '@/components/admin/create-org'
import { requireGrant } from '@/lib/session'

export const Route = createFileRoute('/admin/organization/create')({
  beforeLoad: ({ context }) => requireGrant(context.queryClient, 'organizations.create'),
  component: CreateOrg,
})
