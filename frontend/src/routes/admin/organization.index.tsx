import { createFileRoute, Link, useNavigate } from '@tanstack/react-router'
import { Building2, Plus } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslations } from 'use-intl'

import { useApprovalsWaitingChanges } from '@/api/generated/approvals/approvals'
import { useOrgsList } from '@/api/generated/orgs/orgs'
import { EmptyState } from '@/components/admin/empty-state'
import { OrgTable } from '@/components/admin/org-table'
import { SearchField } from '@/components/admin/search-field'
import { PageHeader } from '@/components/page-header'
import { Pager } from '@/components/pager'
import { SearchSelect } from '@/components/search-select'
import { SimpleSelect } from '@/components/simple-select'
import { Button, buttonVariants } from '@/components/ui/button'
import { useAllOrgs } from '@/lib/admin/orgs'
import { useRecentCustomers } from '@/lib/admin/recent'
import { useCountryOptions } from '@/lib/geo'
import { requireGrant, useSession } from '@/lib/session'
import { useDebounced } from '@/lib/use-debounced'

const PLANS = ['basic', 'pro', 'premium', 'enterprise', 'custom'] as const
const PAGE_SIZE = 25

interface Filters {
  plan?: (typeof PLANS)[number]
  country?: string
  search?: string
  page?: number
  pageSize?: 'all'
}

export const Route = createFileRoute('/admin/organization/')({
  validateSearch: (s): Filters => ({
    plan: PLANS.find((p) => p === s.plan),
    country: typeof s.country === 'string' && s.country ? s.country : undefined,
    search: typeof s.search === 'string' && s.search ? s.search : undefined,
    page: Number(s.page) > 1 ? Number(s.page) : undefined,
    pageSize: s.pageSize === 'all' ? 'all' : undefined,
  }),
  beforeLoad: ({ context }) => requireGrant(context.queryClient, 'organizations.view'),
  component: OrganizationsPage,
})

function OrganizationsPage() {
  const t = useTranslations('admin.organizations')
  const tp = useTranslations('app.plans')
  const tc = useTranslations('app.common')
  const ta = useTranslations('audit')
  const filters = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const grants = useSession().staff?.grants ?? []
  const setFilters = (next: Partial<Filters>) =>
    void navigate({
      search: (prev) => ({ ...prev, page: undefined, ...next }),
      replace: true,
      resetScroll: false,
    })

  const [search, setSearch] = useState(filters.search ?? '')
  const settledSearch = useDebounced(search)
  useEffect(() => {
    if (settledSearch !== (filters.search ?? '')) setFilters({ search: settledSearch || undefined })
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only the settled text drives this
  }, [settledSearch])
  const countries = useCountryOptions()

  const page = filters.page ?? 1
  const list = useOrgsList({
    plan: filters.plan ?? '',
    country: filters.country,
    search: filters.search,
    page,
    pageSize: filters.pageSize ?? '25',
  })
  const waiting = useApprovalsWaitingChanges({ targetType: 'organizations' })
  const pages = filters.pageSize ? 1 : Math.max(1, Math.ceil((list.data?.total ?? 0) / PAGE_SIZE))
  const filtered = Boolean(filters.plan || filters.country || filters.search)
  const clear = () => {
    setSearch('')
    setFilters({ plan: undefined, country: undefined, search: undefined })
  }

  const create = grants.includes('organizations.create') && (
    <Link to="/admin/organization/create" className={buttonVariants()}>
      <Plus data-icon="inline-start" />
      {t('create')}
    </Link>
  )

  return (
    <>
      <PageHeader title={t('title')} actions={create} />
      <div className="mb-4 grid gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <SearchField
            className="sm:w-80"
            label={t('searchLabel')}
            value={search}
            onChange={setSearch}
          />
          <SimpleSelect
            aria-label={t('planLabel')}
            className="w-40 max-sm:min-w-36 max-sm:flex-1"
            value={filters.plan ?? ''}
            onChange={(plan) => setFilters({ plan: PLANS.find((p) => p === plan) })}
            options={[
              { value: '', label: `${t('planLabel')}: ${tc('all')}` },
              ...PLANS.map((p) => ({ value: p, label: tp(p) })),
            ]}
          />
          <SearchSelect
            name={t('countryLabel')}
            className="w-48 max-sm:min-w-36 max-sm:flex-1"
            value={filters.country ?? ''}
            onChange={(code) => setFilters({ country: code || undefined })}
            options={countries}
            placeholder={t('countryLabel')}
            emptyText={tc('noRecord')}
            clearable
          />
          <SimpleSelect
            aria-label={t('pageSizeLabel')}
            className="ml-auto w-32"
            value={filters.pageSize ?? '25'}
            onChange={(size) => setFilters({ pageSize: size === 'all' ? 'all' : undefined })}
            options={[
              { value: '25', label: `${t('pageSizeLabel')}: 25` },
              { value: 'all', label: `${t('pageSizeLabel')}: ${t('allRows')}` },
            ]}
          />
        </div>
        {!filtered && <RecentOrganizations />}
      </div>
      <OrgTable
        rows={list.data?.items}
        loading={list.isPending}
        error={list.isError}
        waiting={new Set(waiting.data?.targetIds ?? [])}
        empty={
          filtered ? (
            <EmptyState
              title={t('emptySearch')}
              action={
                <Button variant="outline" size="sm" onClick={clear}>
                  {ta('clearFilters')}
                </Button>
              }
            />
          ) : (
            <EmptyState icon={Building2} title={t('empty')} action={create} />
          )
        }
      />
      <Pager
        page={page}
        pages={pages}
        onPage={(next) => void navigate({ search: (p) => ({ ...p, page: next }) })}
      />
    </>
  )
}

/** The organizations opened last on this browser, one press away. */
function RecentOrganizations() {
  const t = useTranslations('admin.customer')
  const ids = useRecentCustomers((state) => state.recent)
  const all = useAllOrgs().data?.items ?? []
  const recent = ids.flatMap((id) => all.find((org) => org.id === id) ?? [])
  if (!recent.length) return null
  return (
    <nav aria-label={t('recent')} className="flex flex-wrap items-center gap-1.5 text-xs">
      <span className="mr-0.5 text-muted-foreground">{t('recent')}</span>
      {recent.map((org) => (
        <Link
          key={org.id}
          to="/admin/organization/$orgId"
          params={{ orgId: org.id }}
          className="flex min-h-7 max-w-64 items-center rounded-md bg-muted px-2.5 transition-colors outline-none hover:bg-accent hover:text-accent-foreground focus-visible:ring-3 focus-visible:ring-ring/50 pointer-coarse:min-h-11"
        >
          <span className="truncate">{org.companyName}</span>
        </Link>
      ))}
    </nav>
  )
}
