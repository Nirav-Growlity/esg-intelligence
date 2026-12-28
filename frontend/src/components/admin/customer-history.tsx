import { useTranslations } from 'use-intl'

import { useCustomer } from '@/components/admin/customer-context'
import { PageSection } from '@/components/admin/page-section'
import { AuditExplorer } from '@/components/audit/explorer'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import type { AuditSearch } from '@/lib/audit'
import { useSession } from '@/lib/session'

/** Both logs of one organization, one at a time. `log` in the URL picks Admin Logs. */
export type HistorySearch = AuditSearch & { log?: 'admin' }

export function CustomerHistory({
  search: { log, ...search },
  onSearch,
}: {
  search: HistorySearch
  onSearch: (next: HistorySearch) => void
}) {
  const t = useTranslations('admin.customer')
  const ta = useTranslations('audit')
  const { org } = useCustomer()
  const grants = useSession().staff?.grants ?? []
  const growlity = grants.includes('audit_logs.view')
  const admin = grants.includes('admin_logs.view')
  const both = growlity && admin
  const variant = admin && (log === 'admin' || !growlity) ? 'admin' : 'growlity'
  return (
    <PageSection
      className="animate-reveal"
      title={t('sections.history')}
      actions={
        both && (
          <ToggleGroup
            aria-label={t('history.log')}
            value={[variant]}
            // The filters stay behind: the two logs share few modules and actions.
            onValueChange={([next]) => {
              if (next) onSearch(next === 'admin' ? { log: 'admin' } : {})
            }}
            spacing={0}
          >
            <ToggleGroupItem value="growlity" className="px-3">
              {ta('growlityTitle')}
            </ToggleGroupItem>
            <ToggleGroupItem value="admin" className="px-3">
              {ta('adminLogsTitle')}
            </ToggleGroupItem>
          </ToggleGroup>
        )
      }
    >
      <AuditExplorer
        key={variant}
        variant={variant}
        orgId={org.id}
        search={search}
        onSearch={(next) => onSearch({ ...next, log })}
      />
    </PageSection>
  )
}
