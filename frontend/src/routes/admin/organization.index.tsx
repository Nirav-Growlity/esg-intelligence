import { createFileRoute, Link, useNavigate } from '@tanstack/react-router'
import {
  Building2,
  KeyRound,
  LogIn,
  MapPin,
  MoreHorizontal,
  Pencil,
  Plus,
  Search,
  Trash2,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import type { OrgRow } from '@/api/generated/model'
import { useOrgsDelete, useOrgsList } from '@/api/generated/orgs/orgs'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { PageHeader } from '@/components/page-header'
import { Pager } from '@/components/pager'
import { SearchSelect } from '@/components/search-select'
import { SimpleSelect } from '@/components/simple-select'
import { Badge } from '@/components/ui/badge'
import { Button, buttonVariants } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Input } from '@/components/ui/input'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { TableMessage, TableSkeleton } from '@/components/table-states'
import { useRefreshUsers } from '@/lib/users'
import { SUPER_ADMIN } from '@/lib/access'
import { useStartLoginAs } from '@/lib/account-actions'
import { savedText, useRefreshApprovals } from '@/lib/approvals/held'
import { errorMessage } from '@/lib/errors'
import { useFormatDate } from '@/lib/format'
import { useCountryName, useCountryOptions } from '@/lib/geo'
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
  const filters = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const grants = useSession().staff?.grants ?? []
  const setFilters = (next: Partial<Filters>) =>
    void navigate({ search: (prev) => ({ ...prev, page: undefined, ...next }), replace: true })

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
  const pages = filters.pageSize ? 1 : Math.max(1, Math.ceil((list.data?.total ?? 0) / PAGE_SIZE))
  const filtered = Boolean(filters.plan || filters.country || filters.search)

  return (
    <>
      <PageHeader
        title={t('title')}
        actions={
          grants.includes('organizations.create') && (
            <Link to="/admin/organization/create" className={buttonVariants()}>
              <Plus data-icon="inline-start" />
              {t('create')}
            </Link>
          )
        }
      />
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <div className="relative w-full max-w-xs">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            type="search"
            aria-label={t('searchLabel')}
            placeholder={tc('search')}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-9"
          />
        </div>
        <SimpleSelect
          aria-label={t('planLabel')}
          className="w-40"
          value={filters.plan ?? ''}
          onChange={(plan) => setFilters({ plan: PLANS.find((p) => p === plan) })}
          options={[
            { value: '', label: `${t('planLabel')}: ${tc('all')}` },
            ...PLANS.map((p) => ({ value: p, label: tp(p) })),
          ]}
        />
        <div className="w-48">
          <SearchSelect
            value={filters.country ?? ''}
            onChange={(code) => setFilters({ country: code || undefined })}
            options={countries}
            placeholder={t('countryLabel')}
            emptyText={tc('noRecord')}
            clearable
          />
        </div>
        <div className="flex-1" />
        <SimpleSelect
          aria-label={t('pageSizeLabel')}
          className="w-24"
          value={filters.pageSize ?? '25'}
          onChange={(size) => setFilters({ pageSize: size === 'all' ? 'all' : undefined })}
          options={[
            { value: '25', label: '25' },
            { value: 'all', label: t('allRows') },
          ]}
        />
      </div>
      <div className="overflow-x-auto rounded-[14px] border bg-card">
        <Table>
          <TableHeader>
            <TableRow className="bg-muted/50 hover:bg-muted/50">
              <TableHead>{t('columns.organization')}</TableHead>
              <TableHead>{t('columns.about')}</TableHead>
              <TableHead>{t('columns.expiry')}</TableHead>
              <TableHead>{t('columns.measurementYear')}</TableHead>
              <TableHead>{t('columns.plan')}</TableHead>
              <TableHead className="text-right">{t('columns.sites')}</TableHead>
              <TableHead className="text-right">{t('columns.users')}</TableHead>
              <TableHead className="w-12">
                <span className="sr-only">{tc('actions')}</span>
              </TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {list.isPending ? (
              <TableSkeleton columns={8} />
            ) : list.isError ? (
              <TableMessage columns={8}>{tc('loadFailed')}</TableMessage>
            ) : !list.data.items.length ? (
              <TableMessage columns={8}>{filtered ? t('emptySearch') : t('empty')}</TableMessage>
            ) : (
              list.data.items.map((org) => <OrgTableRow key={org.id} org={org} grants={grants} />)
            )}
          </TableBody>
        </Table>
      </div>
      <Pager
        page={page}
        pages={pages}
        onPage={(next) => void navigate({ search: (p) => ({ ...p, page: next }) })}
      />
    </>
  )
}

function OrgTableRow({ org, grants }: { org: OrgRow; grants: string[] }) {
  const t = useTranslations('admin.organizations')
  const tp = useTranslations('app.plans')
  const tc = useTranslations('app.common')
  const formatDate = useFormatDate()
  const countryName = useCountryName()
  const limit = (value: number | null) => (value === null ? tc('unlimited') : String(value))
  const place = [org.city, org.country && countryName(org.country)].filter(Boolean).join(', ')
  return (
    <TableRow>
      <TableCell className="min-w-56">
        <div className="flex items-center gap-3">
          <span className="flex size-9 shrink-0 items-center justify-center overflow-hidden rounded-md border bg-input/30 p-0.5">
            {org.logoUrl ? (
              <img
                src={org.logoUrl}
                alt=""
                loading="lazy"
                className="max-h-full max-w-full object-contain"
              />
            ) : (
              <Building2 className="size-4 text-muted-foreground" aria-hidden />
            )}
          </span>
          <span className="min-w-0">
            <span className="block font-medium">{org.companyName}</span>
            <span className="block text-xs text-muted-foreground">
              {org.orgCode}
              {place ? `, ${place}` : ''}
            </span>
          </span>
        </div>
      </TableCell>
      <TableCell className="max-w-64">
        <span className="line-clamp-2 text-muted-foreground">{org.about}</span>
      </TableCell>
      <TableCell className="whitespace-nowrap tabular-nums">{formatDate(org.expiryDate)}</TableCell>
      <TableCell className="whitespace-nowrap">{org.measurementYear}</TableCell>
      <TableCell>
        <Badge variant={org.subscription ? 'secondary' : 'outline'}>
          {org.subscription ? tp(org.subscription as 'basic') : tp('none')}
        </Badge>
      </TableCell>
      <TableCell className="text-right tabular-nums">
        {org.sitesCount} / {limit(org.siteLimit)}
      </TableCell>
      <TableCell className="text-right tabular-nums">
        {org.usersCount} / {limit(org.userLimit)}
      </TableCell>
      <TableCell className="text-right">
        <OrgActions org={org} grants={grants} label={t('columns.organization')} />
      </TableCell>
    </TableRow>
  )
}

function OrgActions({ org, grants, label }: { org: OrgRow; grants: string[]; label: string }) {
  const t = useTranslations('admin.organizations')
  const tc = useTranslations('app.common')
  const ta = useTranslations('approvals')
  const startLoginAs = useStartLoginAs()
  const remove = useOrgsDelete()
  const refresh = useRefreshUsers()
  const refreshApprovals = useRefreshApprovals()
  // Admin and Admin User log in read-only; they ask a Super Admin for edit access.
  const readOnlyLogin = useSession().staff?.role !== SUPER_ADMIN
  const [deleting, setDeleting] = useState(false)
  const can = (grant: string) => grants.includes(grant)
  const confirmDelete = async () => {
    try {
      // An Admin's or Admin User's delete waits for a Super Admin (202).
      const saved = await remove.mutateAsync({ data: { id: org.id, orgCode: org.orgCode } })
      toast.success(savedText(saved, t('deleted')))
      await Promise.all([refresh(), refreshApprovals()])
      return true
    } catch (error) {
      toast.error(errorMessage(error, tc('somethingWrong')))
      return false
    }
  }

  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger
          render={<Button variant="ghost" size="icon-sm" />}
          aria-label={`${tc('actions')}: ${org.companyName || label}`}
        >
          <MoreHorizontal />
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-48">
          {can('organizations.context_switch') && (
            <DropdownMenuItem onClick={() => void startLoginAs(org.id)}>
              <LogIn />
              {t('manageData')}
            </DropdownMenuItem>
          )}
          {can('organizations.context_switch') && readOnlyLogin && (
            <DropdownMenuItem
              render={<Link to="/admin/access-requests" search={{ orgId: org.id }} />}
            >
              <KeyRound />
              {ta('requestEditAccess')}
            </DropdownMenuItem>
          )}
          <DropdownMenuItem
            render={<Link to="/admin/organization/$orgId/sites" params={{ orgId: org.id }} />}
          >
            <MapPin />
            {t('sites')}
          </DropdownMenuItem>
          {can('organizations.update') && (
            <DropdownMenuItem
              render={<Link to="/admin/organization/$orgId" params={{ orgId: org.id }} />}
            >
              <Pencil />
              {tc('edit')}
            </DropdownMenuItem>
          )}
          {can('organizations.delete') && (
            <DropdownMenuItem variant="destructive" onClick={() => setDeleting(true)}>
              <Trash2 />
              {tc('delete')}
            </DropdownMenuItem>
          )}
        </DropdownMenuContent>
      </DropdownMenu>
      <ConfirmDialog
        open={deleting}
        onOpenChange={setDeleting}
        title={t('deleteTitle')}
        body={t('deleteBody', { name: org.companyName, code: org.orgCode })}
        confirmLabel={tc('delete')}
        onConfirm={confirmDelete}
      />
    </>
  )
}
