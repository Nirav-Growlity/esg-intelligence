import { createFileRoute, redirect } from '@tanstack/react-router'

import { firstAdminPath } from '@/lib/access'
import { loadSession } from '@/lib/session'

// The admin dashboard arrives with its own milestone; until then the panel opens on the
// first section the staff member may use.
export const Route = createFileRoute('/admin/')({
  beforeLoad: async ({ context }) => {
    const session = await loadSession(context.queryClient)
    throw redirect({ href: firstAdminPath(session?.staff?.grants ?? []) })
  },
})
