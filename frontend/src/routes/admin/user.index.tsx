import { createFileRoute, useNavigate } from '@tanstack/react-router'
import { Plus, UsersRound } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslations } from 'use-intl'

import { useAccountsUsers } from '@/api/generated/accounts/accounts'
import { useApprovalsWaitingChanges } from '@/api/generated/approvals/approvals'
import { EmptyState } from '@/components/admin/empty-state'
import { SearchField } from '@/components/admin/search-field'
import { PageHeader } from '@/components/page-header'
import { Pager } from '@/components/pager'
import { SearchSelect } from '@/components/search-select'
import { Button } from '@/components/ui/button'
import { CreateUserDialog, UserActions, UsersTable } from '@/components/users'
import { useAllOrgs } from '@/lib/admin/orgs'
import { requireGrant, useSession } from '@/lib/session'
import { useDebounced } from '@/lib/use-debounced'

interface Filters {
  orgId?: string
  search?: string
  page?: number
}

export const Route = createFileRoute('/admin/user/')({
  validateSearch: (s): Filters => ({
    orgId: typeof s.orgId === 'string' && s.orgId ? s.orgId : undefined,
    search: typeof s.search === 'string' && s.search ? s.search : undefined,
    page: Number(s.page) > 1 ? Number(s.page) : undefined,
  }),
  beforeLoad: ({ context }) => requireGrant(context.queryClient, 'users.view'),
  component: UsersPage,
})

function UsersPage() {
  const t = useTranslations('app')
  const ta = useTranslations('admin.users')
  const filters = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const grants = useSession().staff?.grants ?? []
  const [creating, setCreating] = useState(false)
  const [search, setSearch] = useState(filters.search ?? '')
  const settled = useDebounced(search)
  useEffect(() => {
    if (settled !== (filters.search ?? '')) {
      void navigate({
        search: (p) => ({ ...p, search: settled || undefined, page: undefined }),
        replace: true,
        resetScroll: false,
      })
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only the settled text drives this
  }, [settled])

  const page = filters.page ?? 1
  const users = useAccountsUsers({
    orgId: filters.orgId,
    search: filters.search,
    page,
    pageSize: '25',
  })
  const waiting = useApprovalsWaitingChanges({ targetType: 'users' })
  const orgOptions = (useAllOrgs().data?.items ?? []).map((o) => ({
    value: o.id,
    label: `${o.companyName} (${o.orgCode})`,
  }))

  const filtered = Boolean(filters.orgId || filters.search)

  return (
    <>
      <PageHeader
        title={ta('title')}
        actions={
          grants.includes('users.create') && (
            <Button onClick={() => setCreating(true)}>
              <Plus data-icon="inline-start" />
              {t('users.create')}
            </Button>
          )
        }
      />
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <SearchField
          className="sm:w-80"
          label={t('users.searchLabel')}
          value={search}
          onChange={setSearch}
        />
        <SearchSelect
          name={ta('organizationFilter')}
          className="sm:w-72"
          value={filters.orgId ?? ''}
          onChange={(orgId) =>
            void navigate({
              search: (p) => ({ ...p, orgId: orgId || undefined, page: undefined }),
              resetScroll: false,
            })
          }
          options={orgOptions}
          placeholder={ta('allOrganizations')}
          emptyText={t('common.noRecord')}
          clearable
        />
      </div>
      <UsersTable
        rows={users.data?.items}
        loading={users.isPending}
        error={users.isError}
        showOrg
        linkOrg={grants.includes('organizations.view')}
        waiting={new Set(waiting.data?.targetIds ?? [])}
        empty={
          <EmptyState icon={UsersRound} title={filtered ? ta('emptySearch') : t('users.empty')} />
        }
        actions={(row) => (
          <UserActions
            row={row}
            canEdit={grants.includes('users.update')}
            canDelete={grants.includes('users.delete')}
          />
        )}
      />
      <Pager
        page={page}
        pages={users.data?.totalPages ?? 1}
        onPage={(next) => void navigate({ search: (p) => ({ ...p, page: next }) })}
      />
      <CreateUserDialog open={creating} onOpenChange={setCreating} orgs={orgOptions} />
    </>
  )
}
