import { createFileRoute } from '@tanstack/react-router'
import { z } from 'zod'

import { RoleDesk } from '@/components/roles/role-desk'
import { requireGrant } from '@/lib/session'

export const Route = createFileRoute('/admin/role-management')({
  validateSearch: z.object({ person: z.string().optional().catch(undefined) }),
  beforeLoad: ({ context }) => requireGrant(context.queryClient, 'role_management.view'),
  component: RoleManagementPage,
})

function RoleManagementPage() {
  const { person } = Route.useSearch()
  const navigate = Route.useNavigate()
  return (
    <RoleDesk
      personId={person}
      onPerson={(id) =>
        void navigate({ search: { person: id }, replace: true, resetScroll: false })
      }
    />
  )
}
