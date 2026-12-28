import { createFileRoute } from '@tanstack/react-router'

import { AgentAccess } from '@/components/agents/agent-access'
import { requireSection } from '@/lib/admin/guard'
import { useSession } from '@/lib/session'

export const Route = createFileRoute('/admin/organization/$orgId/agents')({
  beforeLoad: ({ context }) => requireSection(context.queryClient, 'agents'),
  component: AgentsOfCustomer,
})

function AgentsOfCustomer() {
  const { orgId } = Route.useParams()
  const grants = useSession().staff?.grants ?? []
  return <AgentAccess orgId={orgId} canEdit={grants.includes('organizations.update')} />
}
