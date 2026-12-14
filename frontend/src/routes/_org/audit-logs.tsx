import { createFileRoute, useNavigate } from '@tanstack/react-router'
import { Lock } from 'lucide-react'
import { useTranslations } from 'use-intl'

import { AuditExplorer } from '@/components/audit/explorer'
import { DeadEnd } from '@/components/dead-end'
import { canReadOrgAudit } from '@/lib/access'
import { parseAuditSearch } from '@/lib/audit'
import { useSession } from '@/lib/session'

export const Route = createFileRoute('/_org/audit-logs')({
  validateSearch: parseAuditSearch,
  component: OrgAuditLogs,
})

function OrgAuditLogs() {
  const t = useTranslations('audit')
  const session = useSession()
  const search = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  if (!canReadOrgAudit(session.user.role)) {
    return <DeadEnd icon={Lock} title={t('pageTitle')} body={t('onlyAdmins')} />
  }
  return (
    <AuditExplorer
      variant="org"
      title={t('pageTitle')}
      search={search}
      onSearch={(next) => void navigate({ search: next })}
    />
  )
}
