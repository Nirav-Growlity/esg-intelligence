import { createFileRoute, redirect, useNavigate } from '@tanstack/react-router'

import { ApprovalsDesk } from '@/components/approvals/desk'
import { SUPER_ADMIN } from '@/lib/access'
import { parseApprovalsSearch } from '@/lib/approvals/requests'
import { loadSession } from '@/lib/session'

/** The Super Admin's approvals: held staff changes and edit-access requests (approvals.md,
 * `/admin/approvals`). Everyone else sees the access-denied page. */
export const Route = createFileRoute('/admin/approvals')({
  validateSearch: parseApprovalsSearch,
  beforeLoad: async ({ context }) => {
    const session = await loadSession(context.queryClient)
    if (session?.staff?.role !== SUPER_ADMIN) throw redirect({ to: '/admin/access-denied' })
  },
  component: ApprovalsPage,
})

function ApprovalsPage() {
  const navigate = useNavigate({ from: Route.fullPath })
  return (
    <ApprovalsDesk
      search={Route.useSearch()}
      onSearch={(search, { replace } = {}) =>
        void navigate({ search, replace, resetScroll: false })
      }
    />
  )
}
