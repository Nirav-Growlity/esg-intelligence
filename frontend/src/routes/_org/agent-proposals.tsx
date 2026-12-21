import { createFileRoute } from '@tanstack/react-router'

import { AgentQueue } from '@/components/agents/agent-queue'
import { STATUSES, type Status } from '@/components/agents/statuses'

interface Search {
  status?: Status
}

/** Changes outside agents proposed, waiting for the person they act for (ADR 0025). */
export const Route = createFileRoute('/_org/agent-proposals')({
  validateSearch: (s): Search => ({
    status: STATUSES.includes(s.status as Status) ? (s.status as Status) : undefined,
  }),
  component: AgentProposalsPage,
})

function AgentProposalsPage() {
  const { status = 'pending' } = Route.useSearch()
  const navigate = Route.useNavigate()
  return (
    <AgentQueue
      status={status}
      onStatus={(next) =>
        void navigate({ search: { status: next === 'pending' ? undefined : next } })
      }
    />
  )
}
