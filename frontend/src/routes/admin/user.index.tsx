import { createFileRoute, useNavigate } from '@tanstack/react-router'
import { Plus, Search } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslations } from 'use-intl'

import { useAccountsUsers } from '@/api/generated/accounts/accounts'
import { useOrgsList } from '@/api/generated/orgs/orgs'
import { PageHeader } from '@/components/page-header'
import { Pager } from '@/components/pager'
import { SimpleSelect } from '@/components/simple-select'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { CreateUserDialog, UserActions, UsersTable } from '@/components/users'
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
      void navigate({ search: (p) => ({ ...p, search: settled || undefined, page: undefined }) })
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
  const orgs = useOrgsList({ pageSize: 'all' })
  const orgOptions = (orgs.data?.items ?? []).map((o) => ({
    value: o.id,
    label: `${o.companyName} (${o.orgCode})`,
  }))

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
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <div className="relative w-full max-w-xs">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            type="search"
            aria-label={t('users.searchLabel')}
            placeholder={t('common.search')}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-9"
          />
        </div>
        <SimpleSelect
          aria-label={ta('organizationFilter')}
          className="w-64"
          value={filters.orgId ?? ''}
          onChange={(orgId) =>
            void navigate({ search: (p) => ({ ...p, orgId: orgId || undefined, page: undefined }) })
          }
          options={[{ value: '', label: ta('allOrganizations') }, ...orgOptions]}
        />
      </div>
      <UsersTable
        rows={users.data?.items}
        loading={users.isPending}
        error={users.isError}
        showOrg
        emptyText={t('common.noRecord')}
        actions={(row) => (
          <UserActions
            row={row}
            canManage={grants.includes('users.update') || grants.includes('users.delete')}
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
