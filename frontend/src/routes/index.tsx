import { createFileRoute } from '@tanstack/react-router'

import { landingFor } from '@/lib/access'
import { featuresQuery, goTo, loadSession } from '@/lib/session'

/** `/` only routes the visitor on (accounts.md, "Landing for a signed-in user"). */
export const Route = createFileRoute('/')({
  validateSearch: (search): { panel?: 'org' } => (search.panel === 'org' ? { panel: 'org' } : {}),
  beforeLoad: async ({ context, search }) => {
    const session = await loadSession(context.queryClient)
    const features =
      session?.org && !session.impersonation ? await context.queryClient.query(featuresQuery) : null
    return goTo(landingFor(session, features, search.panel), context.queryClient)
  },
})
