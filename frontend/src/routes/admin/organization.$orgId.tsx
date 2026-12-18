import { createFileRoute } from '@tanstack/react-router'
import { useTranslations } from 'use-intl'

import { useOrgsDetail } from '@/api/generated/orgs/orgs'
import { AgentAccess } from '@/components/agents/agent-access'
import { OrgForm } from '@/components/org-form'
import { PageHeader } from '@/components/page-header'
import { Skeleton } from '@/components/ui/skeleton'
import { requireGrant } from '@/lib/session'

export const Route = createFileRoute('/admin/organization/$orgId')({
  beforeLoad: ({ context }) => requireGrant(context.queryClient, 'organizations.update'),
  component: EditOrganizationPage,
})

function EditOrganizationPage() {
  const t = useTranslations('admin.organizations')
  const { orgId } = Route.useParams()
  const org = useOrgsDetail(orgId)
  return (
    <>
      <PageHeader title={t('editTitle')} />
      {org.data ? <OrgForm key={org.data.id} org={org.data} /> : <Skeleton className="h-96" />}
      <AgentAccess orgId={orgId} />
    </>
  )
}
