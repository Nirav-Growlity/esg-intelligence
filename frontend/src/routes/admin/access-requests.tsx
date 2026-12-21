import { createFileRoute, redirect, useNavigate } from '@tanstack/react-router'
import { LogIn, X } from 'lucide-react'
import { type ReactNode, useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import {
  useApprovalsAccess,
  useApprovalsCancelAccess,
  useApprovalsRequestAccess,
} from '@/api/generated/approvals/approvals'
import type { AccessRow } from '@/api/generated/model'
import { useOrgsList } from '@/api/generated/orgs/orgs'
import { useHourOptions } from '@/lib/approvals/labels'
import { AccessStateBadge } from '@/components/approvals/status'
import { PageHeader } from '@/components/page-header'
import { SearchSelect } from '@/components/search-select'
import { SimpleSelect } from '@/components/simple-select'
import { TableMessage, TableSkeleton } from '@/components/table-states'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Field, FieldDescription, FieldLabel } from '@/components/ui/field'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { Textarea } from '@/components/ui/textarea'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { CONTEXT_SWITCH, SUPER_ADMIN } from '@/lib/access'
import { useStartLoginAs } from '@/lib/account-actions'
import { ACCESS_HOURS, MAX_NOTE, MIN_REASON, openRequest } from '@/lib/approvals/access'
import { useRefreshApprovals } from '@/lib/approvals/held'
import { errorMessage } from '@/lib/errors'
import { useFormatDate } from '@/lib/format'
import { requireGrant } from '@/lib/session'

/** Staff who log in as clients ask a Super Admin for edit access to one organization for a
 * few hours (approvals.md, `/admin/access-requests`). The Super Admin reviews them on the
 * approvals page instead. */
export const Route = createFileRoute('/admin/access-requests')({
  validateSearch: (s): { orgId?: string } => ({
    orgId: typeof s.orgId === 'string' && s.orgId ? s.orgId : undefined,
  }),
  beforeLoad: async ({ context }) => {
    const session = await requireGrant(context.queryClient, CONTEXT_SWITCH)
    if (session.staff?.role === SUPER_ADMIN) {
      throw redirect({ to: '/admin/approvals', search: { tab: 'access' } })
    }
  },
  component: AccessRequestsPage,
})

function AccessRequestsPage() {
  const t = useTranslations('approvals.access')
  const { orgId } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const mine = useApprovalsAccess({ view: 'mine' })
  return (
    <>
      <PageHeader title={t('tab')} />
      <div className="grid gap-6">
        <RequestForm
          orgId={orgId ?? ''}
          onOrg={(next) => void navigate({ search: { orgId: next || undefined }, replace: true })}
          requests={mine.data?.requests ?? []}
        />
        <MyRequests
          rows={mine.data?.requests}
          loading={mine.isPending}
          error={mine.isError ? mine.error : null}
        />
      </div>
    </>
  )
}

function RequestForm({
  orgId,
  onOrg,
  requests,
}: {
  orgId: string
  onOrg: (orgId: string) => void
  requests: { orgId: string; state: string }[]
}) {
  const t = useTranslations('approvals.access.request')
  const tc = useTranslations('app.common')
  const ta = useTranslations('approvals.access')
  const orgs = useOrgsList({ pageSize: 'all' })
  const hourOptions = useHourOptions()
  const send = useApprovalsRequestAccess()
  const refresh = useRefreshApprovals()
  const [hours, setHours] = useState(String(ACCESS_HOURS[0]))
  const [reason, setReason] = useState('')
  const open = orgId ? openRequest(requests, orgId) : null
  const options = (orgs.data?.items ?? [])
    .map((o) => ({ value: o.id, label: o.companyName }))
    .sort((a, b) => a.label.localeCompare(b.label))

  const submit = async () => {
    try {
      await send.mutateAsync({ data: { orgId, reason, hours: Number(hours) } })
      toast.success(t('sent'))
      setReason('')
    } catch (error) {
      toast.error(errorMessage(error, t('unableToSend')))
    }
    await refresh()
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t('title')}</CardTitle>
      </CardHeader>
      <CardContent className="grid gap-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field data-invalid={open !== null}>
            <FieldLabel htmlFor="access-org">{t('organization')}</FieldLabel>
            <SearchSelect
              id="access-org"
              value={orgId}
              onChange={onOrg}
              options={options}
              placeholder={t('chooseOrganization')}
              emptyText={tc('noRecord')}
            />
            {open && (
              <FieldDescription className="text-destructive">
                {open === 'pending' ? t('pendingExists') : t('activeExists')}
              </FieldDescription>
            )}
          </Field>
          <Field>
            <FieldLabel htmlFor="access-duration">{t('duration')}</FieldLabel>
            <SimpleSelect
              id="access-duration"
              value={hours}
              onChange={setHours}
              options={hourOptions}
            />
          </Field>
        </div>
        <Field>
          <FieldLabel htmlFor="access-reason">{ta('reason')}</FieldLabel>
          <Textarea
            id="access-reason"
            rows={3}
            maxLength={MAX_NOTE}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
          />
        </Field>
        <div className="flex justify-end">
          <Button
            disabled={!orgId || reason.trim().length < MIN_REASON || open !== null}
            pending={send.isPending}
            onClick={() => void submit()}
          >
            {send.isPending ? t('sending') : t('send')}
          </Button>
        </div>
      </CardContent>
    </Card>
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
    <Card className="gap-0 pb-0">
      <CardHeader className="pb-4">
        <CardTitle>{t('mine.title')}</CardTitle>
      </CardHeader>
      <div className="overflow-x-auto border-t">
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
              <TableMessage columns={columns}>{t('empty')}</TableMessage>
            ) : (
              rows.map((row) => (
                <TableRow key={row.id} className="align-top">
                  <TableCell className="font-medium">{row.orgName}</TableCell>
                  <TableCell className="max-w-60 whitespace-normal">
                    <span className="line-clamp-2 text-xs">{row.reason}</span>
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
                      <RowAction
                        label={t('mine.cancel')}
                        disabled={cancel.isPending}
                        pending={cancel.isPending && cancel.variables.data.id === row.id}
                        onClick={() => void cancelRequest(row.id)}
                      >
                        <X />
                      </RowAction>
                    )}
                    {row.state === 'approved' && (
                      <RowAction
                        label={t('mine.manageData')}
                        onClick={() => void startLoginAs(row.orgId)}
                      >
                        <LogIn />
                      </RowAction>
                    )}
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </div>
    </Card>
  )
}

function RowAction({
  label,
  onClick,
  disabled,
  pending,
  children,
}: {
  label: string
  onClick: () => void
  disabled?: boolean
  pending?: boolean
  children: ReactNode
}) {
  return (
    <Tooltip>
      <TooltipTrigger
        render={
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={label}
            disabled={disabled}
            pending={pending}
            onClick={onClick}
          />
        }
      >
        {children}
      </TooltipTrigger>
      <TooltipContent>{label}</TooltipContent>
    </Tooltip>
  )
}
