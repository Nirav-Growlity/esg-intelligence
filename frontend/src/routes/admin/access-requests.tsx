import { createFileRoute, redirect, useNavigate } from '@tanstack/react-router'
import { KeyRound, LogIn, X } from 'lucide-react'
import { useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { useApprovalsAccess, useApprovalsCancelAccess } from '@/api/generated/approvals/approvals'
import type { AccessRow } from '@/api/generated/model'
import { EmptyState } from '@/components/admin/empty-state'
import { PageSection } from '@/components/admin/page-section'
import { RequestAccessDialog } from '@/components/approvals/request-access'
import { AccessStateBadge } from '@/components/approvals/status'
import { PageHeader } from '@/components/page-header'
import { TableMessage, TableSkeleton } from '@/components/table-states'
import { Button } from '@/components/ui/button'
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
import { useRefreshApprovals } from '@/lib/approvals/held'
import { errorMessage } from '@/lib/errors'
import { useFormatDate } from '@/lib/format'
import { requireGrant } from '@/lib/session'

/** Staff who log in as clients ask a Super Admin for edit access to one organization for a
 * few hours (approvals.md, `/admin/access-requests`). The Super Admin reviews them on the
 * approvals page instead. `?orgId=` opens the request for that organization. */
export const Route = createFileRoute('/admin/access-requests')({
  validateSearch: (s): { orgId?: string } => ({
    orgId: typeof s.orgId === 'string' && s.orgId ? s.orgId : undefined,
  }),
  beforeLoad: async ({ context }) => {
    const session = await requireGrant(context.queryClient, CONTEXT_SWITCH)
    if (session.staff?.role === SUPER_ADMIN) {
      throw redirect({ to: '/admin/approvals', search: { type: 'access' } })
    }
  },
  component: AccessRequestsPage,
})

function AccessRequestsPage() {
  const t = useTranslations('approvals')
  const { orgId } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const mine = useApprovalsAccess({ view: 'mine' })
  const [asking, setAsking] = useState(!!orgId)
  const ask = (
    <Button onClick={() => setAsking(true)}>
      <KeyRound data-icon="inline-start" />
      {t('requestEditAccess')}
    </Button>
  )
  return (
    <>
      <PageHeader title={t('access.tab')} actions={ask} />
      <MyRequests
        rows={mine.data?.requests}
        loading={mine.isPending}
        error={mine.isError ? mine.error : null}
      />
      <RequestAccessDialog
        open={asking}
        onOpenChange={(open) => {
          setAsking(open)
          // The link did its job; a reload should not ask again.
          if (!open && orgId) void navigate({ search: {}, replace: true })
        }}
        orgId={orgId}
      />
    </>
  )
}

function MyRequests({
  rows,
  loading,
  error,
}: {
  rows: AccessRow[] | undefined
  loading: boolean
  error: unknown
}) {
  const t = useTranslations('approvals.access')
  const tc = useTranslations('app.common')
  const formatDate = useFormatDate()
  const cancel = useApprovalsCancelAccess()
  const refresh = useRefreshApprovals()
  const startLoginAs = useStartLoginAs()
  const columns = 6

  const cancelRequest = async (id: string) => {
    try {
      await cancel.mutateAsync({ data: { id } })
      toast.success(t('mine.cancelled'))
    } catch (err) {
      toast.error(errorMessage(err, tc('somethingWrong')))
    }
    await refresh()
  }

  return (
    <PageSection title={t('mine.title')}>
      <div className="overflow-x-auto rounded-xl border bg-card">
        <Table className="min-w-[760px]">
          <TableHeader>
            <TableRow className="bg-muted/50 hover:bg-muted/50">
              <TableHead>{t('columns.organization')}</TableHead>
              <TableHead>{t('columns.reason')}</TableHead>
              <TableHead>{t('columns.duration')}</TableHead>
              <TableHead>{t('columns.sent')}</TableHead>
              <TableHead>{t('columns.status')}</TableHead>
              <TableHead className="w-24 text-right">{t('columns.actions')}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {loading ? (
              <TableSkeleton columns={columns} rows={3} />
            ) : error ? (
              <TableMessage columns={columns}>{errorMessage(error, tc('loadFailed'))}</TableMessage>
            ) : !rows?.length ? (
              <TableMessage columns={columns}>
                <EmptyState icon={KeyRound} title={t('mine.empty')} />
              </TableMessage>
            ) : (
              rows.map((row) => (
                <TableRow key={row.id} className="align-top">
                  <TableCell className="max-w-64 font-medium whitespace-normal">
                    {row.orgName}
                  </TableCell>
                  <TableCell className="max-w-80 whitespace-normal">
                    <span className="[overflow-wrap:anywhere]">{row.reason}</span>
                  </TableCell>
                  <TableCell className="whitespace-nowrap tabular-nums">
                    {t('hours', { count: row.grantedHours ?? row.requestedHours })}
                  </TableCell>
                  <TableCell className="whitespace-nowrap text-muted-foreground tabular-nums">
                    {formatDate(row.createdAt, true)}
                  </TableCell>
                  <TableCell className="whitespace-normal">
                    <AccessStateBadge row={row} />
                    {row.decisionNote && (
                      <span className="mt-1 block max-w-52 text-xs text-muted-foreground">
                        {row.decisionNote}
                      </span>
                    )}
                  </TableCell>
                  <TableCell className="text-right">
                    {row.state === 'pending' && (
                      <Button
                        variant="outline"
                        size="sm"
                        className="whitespace-nowrap"
                        disabled={cancel.isPending}
                        pending={cancel.isPending && cancel.variables.data.id === row.id}
                        onClick={() => void cancelRequest(row.id)}
                      >
                        <X data-icon="inline-start" />
                        {t('mine.cancel')}
                      </Button>
                    )}
                    {row.state === 'approved' && (
                      <Button
                        variant="outline"
                        size="sm"
                        className="whitespace-nowrap"
                        onClick={() => void startLoginAs(row.orgId)}
                      >
                        <LogIn data-icon="inline-start" />
                        {t('mine.manageData')}
                      </Button>
                    )}
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </div>
    </PageSection>
  )
}
