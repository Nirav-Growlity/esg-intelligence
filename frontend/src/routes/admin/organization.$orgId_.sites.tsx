import { createFileRoute } from '@tanstack/react-router'
import { useTranslations } from 'use-intl'

import { useApprovalsWaitingChanges } from '@/api/generated/approvals/approvals'
import { useSitesOfOrg } from '@/api/generated/sites/sites'
import { PageHeader } from '@/components/page-header'
import { SitesPanel } from '@/components/sites/site-table'
import { requireGrant, useSession } from '@/lib/session'

/** An organization's sites for Growlity, locked ones included (organizations.md,
 * `/admin/organization/[sites]`). Lock and unlock need `organizations.update`. */
export const Route = createFileRoute('/admin/organization/$orgId_/sites')({
  beforeLoad: ({ context }) => requireGrant(context.queryClient, 'organizations.view'),
  component: OrgSitesPage,
})

function OrgSitesPage() {
  const t = useTranslations('admin.organizations')
  const { orgId } = Route.useParams()
  const grants = useSession().staff?.grants ?? []
  const sites = useSitesOfOrg(orgId)
  const waiting = useApprovalsWaitingChanges({ targetType: 'sites' })
  const waitingIds = new Set(waiting.data?.targetIds ?? [])
  const has = (grant: string) => grants.includes(grant)
  return (
    <>
      <PageHeader
        title={sites.data ? t('sitesTitle', { name: sites.data.companyName }) : t('sites')}
      />
      <SitesPanel
        rows={sites.data?.items}
        liveCount={sites.data?.liveCount ?? 0}
        siteLimit={sites.data?.siteLimit ?? null}
        loading={sites.isPending}
        error={sites.isError}
        org={{ id: orgId, code: sites.data?.orgCode ?? '' }}
        can={{
          create: has('organizations.create'),
          edit: has('organizations.update'),
          delete: has('organizations.delete'),
          lock: has('organizations.update'),
        }}
        waiting={waitingIds}
      />
    </>
  )
}
