import { createFileRoute } from '@tanstack/react-router'

import { goTo, landing } from '@/lib/session'

/** `/` only routes the visitor on (accounts.md, "Landing for a signed-in user"). */
export const Route = createFileRoute('/')({
  validateSearch: (search): { panel?: 'org' } => (search.panel === 'org' ? { panel: 'org' } : {}),
  beforeLoad: async ({ context, search }) =>
    goTo(await landing(context.queryClient, search.panel), context.queryClient),
})
