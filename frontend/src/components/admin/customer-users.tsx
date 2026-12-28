import { Plus, UsersRound } from 'lucide-react'
import { useState } from 'react'
import { useTranslations } from 'use-intl'

import { useAccountsUsers } from '@/api/generated/accounts/accounts'
import { useApprovalsWaitingChanges } from '@/api/generated/approvals/approvals'
import { useCustomer } from '@/components/admin/customer-context'
import { EmptyState } from '@/components/admin/empty-state'
import { PageSection } from '@/components/admin/page-section'
import { SearchField } from '@/components/admin/search-field'
import { Pager } from '@/components/pager'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { CreateUserDialog, UserActions, UsersTable } from '@/components/users'
import { useOrgRow } from '@/lib/admin/orgs'
import { useSession } from '@/lib/session'
import { useDebounced } from '@/lib/use-debounced'

/** One organization's users, against its limit. */
export function CustomerUsers() {
  const t = useTranslations('admin.customer')
  const tu = useTranslations('app.users')
  const tc = useTranslations('app.common')
  const { org } = useCustomer()
  const grants = useSession().staff?.grants ?? []
  const row = useOrgRow(org.id)
  const [creating, setCreating] = useState(false)
  const [search, setSearch] = useState('')
  const settled = useDebounced(search)
  const [at, setAt] = useState({ page: 1, search: '' })
  // A new search starts on its first page.
  const page = at.search === settled ? at.page : 1
  const users = useAccountsUsers({
    orgId: org.id,
    search: settled || undefined,
    page,
    pageSize: '25',
  })
  const waiting = useApprovalsWaitingChanges({ targetType: 'users' })
  // Zero is no limit, as the server reads it.
  const full = !!row?.userLimit && row.usersCount >= row.userLimit

  return (
    <PageSection
      title={t('sections.users')}
      badge={
        row && (
          <Badge variant={full ? 'destructive' : 'secondary'} className="font-normal tabular-nums">
            {tu('count', { total: row.usersCount, limit: row.userLimit ?? tc('unlimited') })}
          </Badge>
        )
      }
      actions={
        <>
          <SearchField label={tu('searchLabel')} value={search} onChange={setSearch} />
          {grants.includes('users.create') && (
            <Button onClick={() => setCreating(true)}>
              <Plus data-icon="inline-start" />
              {tu('create')}
            </Button>
          )}
        </>
      }
    >
      <UsersTable
        rows={users.data?.items}
        loading={users.isPending}
        error={users.isError}
        showOrg={false}
        empty={
          settled ? (
            t('users.emptySearch')
          ) : (
            <EmptyState icon={UsersRound} title={t('users.empty')} />
          )
        }
        waiting={new Set(waiting.data?.targetIds ?? [])}
        actions={(user) => (
          <UserActions
            row={user}
            canEdit={grants.includes('users.update')}
            canDelete={grants.includes('users.delete')}
          />
        )}
      />
      <Pager
        page={page}
        pages={users.data?.totalPages ?? 1}
        onPage={(next) => setAt({ page: next, search: settled })}
      />
      <CreateUserDialog open={creating} onOpenChange={setCreating} orgId={org.id} />
    </PageSection>
  )
}
