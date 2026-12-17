import { createFileRoute, redirect } from '@tanstack/react-router'

import { firstAdminPath } from '@/lib/access'
import { loadSession } from '@/lib/session'

// The panel opens on the dashboard, or for staff without `dashboard.view` on the first section
// they may use (today sends them to access denied).
export const Route = createFileRoute('/admin/')({
  beforeLoad: async ({ context }) => {
    const session = await loadSession(context.queryClient)
    throw redirect({ href: firstAdminPath(session?.staff?.grants ?? []) })
  },
})
