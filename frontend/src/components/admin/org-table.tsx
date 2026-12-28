import { Link } from '@tanstack/react-router'
import { KeyRound, LogIn, MapPin, MoreHorizontal, Pencil, Trash2 } from 'lucide-react'
import { type ReactNode, useState } from 'react'
import { useTranslations } from 'use-intl'

import type { OrgRow } from '@/api/generated/model'
import { DeleteOrganizationDialog } from '@/components/admin/customer-strip'
import { ExpiryBadge, PlanBadge, WaitingBadge } from '@/components/admin/org-badges'
import { OrgMark } from '@/components/admin/org-mark'
import { RequestAccessDialog } from '@/components/approvals/request-access'
import { TableMessage, TableSkeleton } from '@/components/table-states'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { CONTEXT_SWITCH, SUPER_ADMIN } from '@/lib/access'
import { useStartLoginAs } from '@/lib/account-actions'
import { useLimitText } from '@/lib/admin/labels'
import { useFormatDate } from '@/lib/format'
import { useCountryName } from '@/lib/geo'
import { useSession } from '@/lib/session'
import { cn } from '@/lib/utils'

const COLUMNS = 8

/** The staff list of organizations. Names lead to the organization; the rest of what can be done
 * to one is in its menu. */
export function OrgTable({
  rows,
  loading,
  error,
  empty,
  waiting,
}: {
  rows: OrgRow[] | undefined
  loading: boolean
  error: boolean
  empty: ReactNode
  /** Organizations with a change waiting for Super Admin approval. */
  waiting: ReadonlySet<string>
}) {
  const t = useTranslations('admin.organizations')
  const tc = useTranslations('app.common')
  const [asking, setAsking] = useState<string | null>(null)
  const [deleting, setDeleting] = useState<OrgRow | null>(null)
  return (
    <div className="overflow-x-auto rounded-xl border bg-card">
      <Table className="min-w-[64rem]">
        <TableHeader>
          <TableRow className="bg-muted/50 hover:bg-muted/50">
            <TableHead>{t('columns.organization')}</TableHead>
            <TableHead>{t('columns.about')}</TableHead>
            <TableHead>{t('columns.plan')}</TableHead>
            <TableHead>{t('columns.expiry')}</TableHead>
            <TableHead>{t('columns.measurementYear')}</TableHead>
            <TableHead className="text-right">{t('columns.sites')}</TableHead>
            <TableHead className="text-right">{t('columns.users')}</TableHead>
            <TableHead className="w-12">
              <span className="sr-only">{tc('actions')}</span>
            </TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {loading ? (
            <TableSkeleton columns={COLUMNS} />
          ) : error ? (
            <TableMessage columns={COLUMNS}>{tc('loadFailed')}</TableMessage>
          ) : !rows?.length ? (
            <TableMessage columns={COLUMNS}>{empty}</TableMessage>
          ) : (
            rows.map((org) => (
              <OrgTableRow
                key={org.id}
                org={org}
                waiting={waiting.has(org.id)}
                onAsk={() => setAsking(org.id)}
                onDelete={() => setDeleting(org)}
              />
            ))
          )}
        </TableBody>
      </Table>
      <RequestAccessDialog
        open={asking !== null}
        onOpenChange={(open) => !open && setAsking(null)}
        orgId={asking ?? undefined}
      />
      <DeleteOrganizationDialog org={deleting} onClose={() => setDeleting(null)} />
    </div>
  )
}

function OrgTableRow({
  org,
  waiting,
  onAsk,
  onDelete,
}: {
  org: OrgRow
  waiting: boolean
  onAsk: () => void
  onDelete: () => void
}) {
  const formatDate = useFormatDate()
  const countryName = useCountryName()
  const place = [org.orgCode, org.city, org.country && countryName(org.country)].filter(Boolean)
  return (
    <TableRow>
      <TableCell className="max-w-80 min-w-60 whitespace-normal">
        <div className="flex items-center gap-3">
          <OrgMark name={org.companyName} logoUrl={org.logoUrl} />
          <span className="grid min-w-0 justify-items-start gap-0.5">
            <Link
              to="/admin/organization/$orgId"
              params={{ orgId: org.id }}
              className="rounded-sm font-medium [overflow-wrap:anywhere] outline-none hover:text-primary hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
            >
              {org.companyName}
            </Link>
            <span className="text-xs text-muted-foreground">{place.join(', ')}</span>
            {waiting && <WaitingBadge />}
          </span>
        </div>
      </TableCell>
      <TableCell className="max-w-64 whitespace-normal">
        <span className="line-clamp-2 text-muted-foreground">{org.about}</span>
      </TableCell>
      <TableCell>
        <PlanBadge plan={org.subscription} />
      </TableCell>
      <TableCell className="whitespace-nowrap tabular-nums">
        <span className="grid justify-items-start gap-1">
          {formatDate(org.expiryDate)}
          <ExpiryBadge date={org.expiryDate} />
        </span>
      </TableCell>
      <TableCell className="whitespace-nowrap">{org.measurementYear}</TableCell>
      <LimitCell count={org.sitesCount} limit={org.siteLimit} />
      <LimitCell count={org.usersCount} limit={org.userLimit} />
      <TableCell className="text-right">
        <OrgActions org={org} onAsk={onAsk} onDelete={onDelete} />
      </TableCell>
    </TableRow>
  )
}

function LimitCell({ count, limit }: { count: number; limit: number | null }) {
  const limitText = useLimitText()
  // Zero is no limit, as the server reads it.
  const full = !!limit && count >= limit
  return (
    <TableCell className={cn('text-right tabular-nums', full && 'font-medium text-warning')}>
      {limitText(count, limit)}
    </TableCell>
  )
}

function OrgActions({
  org,
  onAsk,
  onDelete,
}: {
  org: OrgRow
  onAsk: () => void
  onDelete: () => void
}) {
  const t = useTranslations('admin')
  const tc = useTranslations('app.common')
  const ta = useTranslations('approvals')
  const startLoginAs = useStartLoginAs()
  const { staff } = useSession()
  const can = (grant: string) => !!staff?.grants.includes(grant)
  // Admin and Admin User log in read-only; they ask a Super Admin for edit access.
  const readOnlyLogin = staff?.role !== SUPER_ADMIN
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={<Button variant="ghost" size="icon-sm" />}
        aria-label={t('customer.actionsFor', { name: org.companyName })}
      >
        <MoreHorizontal />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-48">
        {can(CONTEXT_SWITCH) && (
          <DropdownMenuItem onClick={() => void startLoginAs(org.id)}>
            <LogIn />
            {t('organizations.manageData')}
          </DropdownMenuItem>
        )}
        {can(CONTEXT_SWITCH) && readOnlyLogin && (
          <DropdownMenuItem onClick={onAsk}>
            <KeyRound />
            {ta('requestEditAccess')}
          </DropdownMenuItem>
        )}
        <DropdownMenuItem
          render={<Link to="/admin/organization/$orgId/sites" params={{ orgId: org.id }} />}
        >
          <MapPin />
          {t('organizations.sites')}
        </DropdownMenuItem>
        {can('organizations.update') && (
          <DropdownMenuItem
            render={<Link to="/admin/organization/$orgId/details" params={{ orgId: org.id }} />}
          >
            <Pencil />
            {tc('edit')}
          </DropdownMenuItem>
        )}
        {can('organizations.delete') && (
          <DropdownMenuItem variant="destructive" onClick={onDelete}>
            <Trash2 />
            {tc('delete')}
          </DropdownMenuItem>
        )}
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
