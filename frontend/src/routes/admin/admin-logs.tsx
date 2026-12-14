import { createFileRoute, useNavigate } from '@tanstack/react-router'
import { useTranslations } from 'use-intl'

import { AuditExplorer } from '@/components/audit/explorer'
import { parseAuditSearch } from '@/lib/audit'
import { requireGrant } from '@/lib/session'

export const Route = createFileRoute('/admin/admin-logs')({
  validateSearch: parseAuditSearch,
  beforeLoad: ({ context }) => requireGrant(context.queryClient, 'admin_logs.view'),
  component: AdminLogs,
})

function AdminLogs() {
  const t = useTranslations('audit')
  const search = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  return (
    <AuditExplorer
      variant="admin"
      title={t('adminLogsTitle')}
      search={search}
      onSearch={(next) => void navigate({ search: next })}
    />
  )
}
