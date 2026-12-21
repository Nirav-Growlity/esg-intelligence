import { createFileRoute } from '@tanstack/react-router'
import { useTranslations } from 'use-intl'

import { useOrgsDetail } from '@/api/generated/orgs/orgs'
import { AgentAccess } from '@/components/agents/agent-access'
import { OrgForm } from '@/components/org-form'
import { PageHeader } from '@/components/page-header'
import { Card, CardContent, CardHeader } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { requireGrant } from '@/lib/session'

export const Route = createFileRoute('/admin/organization/$orgId')({
  beforeLoad: ({ context }) => requireGrant(context.queryClient, 'organizations.update'),
  component: EditOrganizationPage,
})

function FieldSkeleton({ wide = false, tall = false }: { wide?: boolean; tall?: boolean }) {
  return (
    <div className={wide ? 'grid gap-2 sm:col-span-2' : 'grid gap-2'}>
      <Skeleton className="h-4 w-24" />
      <Skeleton className={tall ? 'h-18 w-full' : 'h-8 w-full'} />
    </div>
  )
}

/** The edit form's cards and buttons, in the same grid, so the form fades in without a shift. */
function OrgFormSkeleton() {
  return (
    <div className="grid max-w-4xl gap-6">
      <Card>
        <CardHeader>
          <Skeleton className="h-5 w-32" />
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          {Array.from({ length: 4 }, (_, i) => (
            <FieldSkeleton key={i} />
          ))}
          <FieldSkeleton wide />
          {Array.from({ length: 7 }, (_, i) => (
            <FieldSkeleton key={`b${i}`} />
          ))}
          <FieldSkeleton wide tall />
          <div className="grid gap-1.5 sm:col-span-2">
            <Skeleton className="h-4 w-24" />
            <Skeleton className="h-16 w-44 rounded-lg" />
          </div>
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <Skeleton className="h-5 w-32" />
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          {Array.from({ length: 6 }, (_, i) => (
            <FieldSkeleton key={i} />
          ))}
          <Skeleton className="h-5 w-48 sm:col-span-2" />
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <Skeleton className="h-5 w-32" />
        </CardHeader>
        <CardContent>
          <Skeleton className="h-40 w-full" />
        </CardContent>
      </Card>
      <div className="flex gap-2">
        <Skeleton className="h-8 w-16" />
        <Skeleton className="h-8 w-20" />
      </div>
    </div>
  )
}

function EditOrganizationPage() {
  const t = useTranslations('admin.organizations')
  const { orgId } = Route.useParams()
  const org = useOrgsDetail(orgId)
  return (
    <>
      <PageHeader title={t('editTitle')} />
      {org.data ? <OrgForm key={org.data.id} org={org.data} /> : <OrgFormSkeleton />}
      <AgentAccess orgId={orgId} />
    </>
  )
}
