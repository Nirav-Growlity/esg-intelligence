import { createFileRoute } from '@tanstack/react-router'

import { GhgApprovalPage } from '@/components/approvals/ghg-approval-page'
import { parseQueueSearch, requireOrgAdmin } from '@/lib/approvals/routing'

/** One site's GHG entries for review (approvals.md, `/approval/ghg-emission/{site}`). */
export const Route = createFileRoute('/_org/approval/ghg-emission/$siteId')({
  validateSearch: parseQueueSearch,
  beforeLoad: ({ context }) => requireOrgAdmin(context.queryClient),
  component: function SiteQueue() {
    const { siteId } = Route.useParams()
    return <GhgApprovalPage siteId={siteId} search={Route.useSearch()} />
  },
})
