import { createFileRoute, useNavigate } from '@tanstack/react-router'
import { useTranslations } from 'use-intl'

import { AuditExplorer } from '@/components/audit/explorer'
import { parseAuditSearch } from '@/lib/audit'
import { requireGrant } from '@/lib/session'

export const Route = createFileRoute('/admin/audit-logs')({
  validateSearch: parseAuditSearch,
  beforeLoad: ({ context }) => requireGrant(context.queryClient, 'audit_logs.view'),
  component: GrowlityAuditLogs,
})

function GrowlityAuditLogs() {
  const t = useTranslations('audit')
  const search = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  return (
    <AuditExplorer
      variant="growlity"
      title={t('growlityTitle')}
      search={search}
      onSearch={(next) => void navigate({ search: next })}
    />
  )
}
