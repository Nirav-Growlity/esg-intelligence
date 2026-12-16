import { createFileRoute } from '@tanstack/react-router'

import { GhgApprovalPage } from '@/components/approvals/ghg-approval-page'
import { parseQueueSearch, requireOrgAdmin } from '@/lib/approvals/routing'

/** The GHG approval queue without a site: it opens on the first site the admin reaches. */
export const Route = createFileRoute('/_org/approval/ghg-emission/')({
  validateSearch: parseQueueSearch,
  beforeLoad: ({ context }) => requireOrgAdmin(context.queryClient),
  component: function QueueWithoutSite() {
    return <GhgApprovalPage search={Route.useSearch()} />
  },
})
