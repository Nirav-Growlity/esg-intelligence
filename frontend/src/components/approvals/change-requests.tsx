import { useQueryClient } from '@tanstack/react-query'
import { TriangleAlert } from 'lucide-react'
import { useRef, useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import {
  getApprovalsChangeQueryKey,
  useApprovalsChange,
  useApprovalsChanges,
  useApprovalsDecideChange,
} from '@/api/generated/approvals/approvals'
import type { ChangeDetail, ChangeRow } from '@/api/generated/model'
import { useAuditLabels } from '@/components/audit/labels'
import { TableMessage, TableSkeleton } from '@/components/table-states'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Field, FieldLabel } from '@/components/ui/field'
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetFooter,
  SheetHeader,
  SheetTitle,
} from '@/components/ui/sheet'
import { Skeleton } from '@/components/ui/skeleton'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Textarea } from '@/components/ui/textarea'
import { MAX_NOTE } from '@/lib/approvals/access'
import { useRefreshApprovals } from '@/lib/approvals/held'
import { useStaffRole } from '@/lib/approvals/labels'
import { errorMessage } from '@/lib/errors'
import { useFormatDate } from '@/lib/format'
import { mailFailed } from '@/lib/mail'
import { pulse } from '@/lib/motion'

import { StatusBadge, type Tone } from './status'

type View = 'pending' | 'history'

const STATUS_TONES: Record<string, Tone> = {
  pending: 'warning',
  applying: 'primary',
  approved: 'success',
  rejected: 'danger',
  cancelled: 'muted',
}

function ChangeStatus({ status }: { status: string }) {
  const t = useTranslations('approvals.changes.statuses')
  return (
    <StatusBadge tone={STATUS_TONES[status] ?? 'outline'}>
      {t.has(status) ? t(status) : status}
    </StatusBadge>
  )
}

/** The Super Admin's queue of held staff changes (ChangeRequestList.tsx): pending or decided,
 * each opening a side panel with before and after. */
export function ChangeRequests({
  openId,
  onOpen,
}: {
  openId: string | null
  onOpen: (id: string | null) => void
}) {
  const t = useTranslations('approvals.changes')
  const tc = useTranslations('app.common')
  const formatDate = useFormatDate()
  const role = useStaffRole()
  const [view, setView] = useState<View>('pending')
  const list = useApprovalsChanges({ view })
  const rows = list.data?.requests
  // The summary button of the request last opened from the list, pulsed when it is decided.
  const opener = useRef<HTMLButtonElement | null>(null)

  return (
    <section className="grid gap-4">
      <Tabs value={view} onValueChange={(next) => setView(next as View)}>
        <TabsList>
          <TabsTrigger value="pending" className="px-3">
            {t('views.pending')}
          </TabsTrigger>
          <TabsTrigger value="history" className="px-3">
            {t('views.history')}
          </TabsTrigger>
        </TabsList>
      </Tabs>
      <div className="overflow-x-auto rounded-xl border bg-card">
        <Table className="min-w-[720px]">
          <TableHeader>
            <TableRow className="bg-muted/50 hover:bg-muted/50">
              <TableHead>{t('columns.change')}</TableHead>
              <TableHead>{t('columns.requestedBy')}</TableHead>
              <TableHead>{t('columns.sent')}</TableHead>
              <TableHead>{t('columns.status')}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {list.isPending ? (
              <TableSkeleton columns={4} />
            ) : list.isError ? (
              <TableMessage columns={4}>{errorMessage(list.error, tc('loadFailed'))}</TableMessage>
            ) : !rows?.length ? (
              <TableMessage columns={4}>{t('empty')}</TableMessage>
            ) : (
              rows.map((row) => (
                <TableRow
                  key={row.id}
                  className="cursor-pointer align-top"
                  onClick={(e) => {
                    opener.current = e.currentTarget.querySelector('button')
                    onOpen(row.id)
                  }}
                >
                  <TableCell className="whitespace-normal">
                    <button
                      type="button"
                      className="rounded-sm text-left font-medium outline-none hover:text-primary focus-visible:underline focus-visible:ring-3 focus-visible:ring-ring/50"
                      onClick={(e) => {
                        e.stopPropagation()
                        opener.current = e.currentTarget
                        onOpen(row.id)
                      }}
                    >
                      {row.summary}
                    </button>
                    {row.orgName && (
                      <span className="block text-xs text-muted-foreground">{row.orgName}</span>
                    )}
                    {row.lastError && row.status === 'pending' && (
                      <span className="mt-1 block text-xs text-destructive">{row.lastError}</span>
                    )}
                  </TableCell>
                  <TableCell>
                    <span className="block">{row.requesterName}</span>
                    <span className="text-xs text-muted-foreground">{role(row.requesterRole)}</span>
                  </TableCell>
                  <TableCell className="whitespace-nowrap text-muted-foreground tabular-nums">
                    {formatDate(row.createdAt, true)}
                  </TableCell>
                  <TableCell>
                    <ChangeStatus status={row.status} />
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </div>
      <ChangePanel
        id={openId}
        onClose={() => onOpen(null)}
        onDecided={() => pulse(opener.current)}
      />
    </section>
  )
}

function ChangePanel({
  id,
  onClose,
  onDecided,
}: {
  id: string | null
  onClose: () => void
  onDecided: () => void
}) {
  const t = useTranslations('approvals.changes')
  const tc = useTranslations('app.common')
  const tu = useTranslations('app.users')
  const formatDate = useFormatDate()
  const role = useStaffRole()
  const queryClient = useQueryClient()
  const refresh = useRefreshApprovals()
  const detail = useApprovalsChange(id ?? '', { query: { enabled: id !== null } })
  const decide = useApprovalsDecideChange()
  const [note, setNote] = useState('')
  const saving = decide.isPending
  const deciding = decide.variables?.data.decision
  const data = id !== null ? detail.data : undefined

  const close = () => {
    if (saving) return
    setNote('')
    onClose()
  }

  const submit = async (decision: 'approve' | 'reject') => {
    if (!id) return
    try {
      const saved = await decide.mutateAsync({
        data: { id, decision, note: decision === 'reject' || note.trim() ? note : undefined },
      })
      // Of the held changes, only "Add user" sends a mail (its invitation).
      if (mailFailed(saved)) toast.warning(tu('createdMailFailed'))
      else {
        toast.success(decision === 'approve' ? t('approved') : t('rejected'))
        onDecided()
      }
      setNote('')
      onClose()
    } catch (error) {
      toast.error(errorMessage(error, t('unableToSave')))
    } finally {
      // A failed approve keeps the request pending with its reason; show it.
      await Promise.all([
        refresh(),
        queryClient.invalidateQueries({ queryKey: getApprovalsChangeQueryKey(id) }),
      ])
    }
  }

  const pending = data?.status === 'pending'
  return (
    <Sheet open={id !== null} onOpenChange={(open) => !open && close()}>
      <SheetContent className="w-full gap-0 sm:max-w-2xl">
        <SheetHeader className="border-b pr-12">
          <SheetTitle>
            {data ? (
              <span className="animate-reveal">{data.summary}</span>
            ) : (
              <Skeleton className="h-5 w-64" />
            )}
          </SheetTitle>
          {data && (
            <SheetDescription className="flex flex-wrap items-center gap-x-2 gap-y-1">
              <ChangeStatus status={data.status} />
              <span>
                {data.requesterName}, {role(data.requesterRole)}
              </span>
              <span className="tabular-nums">{formatDate(data.createdAt, true)}</span>
            </SheetDescription>
          )}
        </SheetHeader>
        <div className="grid flex-1 content-start gap-4 overflow-y-auto p-4">
          {detail.isError ? (
            <p className="text-destructive">{errorMessage(detail.error, tc('loadFailed'))}</p>
          ) : !data ? (
            <div aria-hidden className="overflow-hidden rounded-lg border">
              <Table>
                <TableBody>
                  <TableSkeleton columns={3} rows={4} plain />
                </TableBody>
              </Table>
            </div>
          ) : (
            <div className="grid animate-reveal gap-4">
              {data.lastError && pending && (
                <Alert variant="destructive">
                  <TriangleAlert />
                  <AlertDescription>{t('lastFailed', { error: data.lastError })}</AlertDescription>
                </Alert>
              )}
              {data.changeType.endsWith('.delete') && (
                <Alert className="border-warning/40 text-warning">
                  <TriangleAlert />
                  <AlertDescription className="text-warning">{t('deletes')}</AlertDescription>
                </Alert>
              )}
              <ChangeDiff detail={data} />
              {data.logoUrl && (
                <div className="grid gap-2">
                  <span className="text-sm font-medium">{t('newLogo')}</span>
                  <img
                    src={data.logoUrl}
                    alt={t('newLogoAlt')}
                    className="max-h-24 w-fit max-w-full rounded-lg border object-contain p-1"
                  />
                </div>
              )}
              {data.removesLogo && (
                <p className="text-sm text-muted-foreground">{t('removesLogo')}</p>
              )}
              {data.decidedAt && (
                <p className="text-sm text-muted-foreground">
                  <DecidedLine detail={data} />
                </p>
              )}
              {pending && (
                <Field>
                  <FieldLabel htmlFor="change-note">{t('note')}</FieldLabel>
                  <Textarea
                    id="change-note"
                    rows={3}
                    maxLength={MAX_NOTE}
                    value={note}
                    onChange={(e) => setNote(e.target.value)}
                  />
                </Field>
              )}
            </div>
          )}
        </div>
        {pending && (
          <SheetFooter className="flex-row justify-end border-t">
            <Button
              variant="destructive"
              disabled={saving || !note.trim()}
              pending={saving && deciding === 'reject'}
              onClick={() => void submit('reject')}
            >
              {t('reject')}
            </Button>
            <Button
              disabled={saving}
              pending={saving && deciding === 'approve'}
              onClick={() => void submit('approve')}
            >
              {saving ? t('applying') : t('approve')}
            </Button>
          </SheetFooter>
        )}
      </SheetContent>
    </Sheet>
  )
}

function DecidedLine({ detail }: { detail: ChangeRow }) {
  const t = useTranslations('approvals.changes')
  const ts = useTranslations('approvals.changes.statuses')
  const formatDate = useFormatDate()
  const status = ts.has(detail.status) ? ts(detail.status) : detail.status
  const time = formatDate(detail.decidedAt, true)
  const line = detail.deciderName
    ? t('decided', { status, name: detail.deciderName, time })
    : t('decidedNoName', { status, time })
  return detail.decisionNote ? `${line}: "${detail.decisionNote}"` : line
}

const asRecord = (value: unknown): Record<string, unknown> | null =>
  value && typeof value === 'object' && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : null

/** Before and after of every field the request touches; a create has only after, a delete
 * only before. */
function ChangeDiff({ detail }: { detail: ChangeDetail }) {
  const t = useTranslations('approvals.changes')
  const tc = useTranslations('app.common')
  const labels = useAuditLabels()
  const before = asRecord(detail.before)
  const after = asRecord(detail.after)
  const fields = [...new Set([...Object.keys(before ?? {}), ...Object.keys(after ?? {})])]
  if (!fields.length) return null
  const show = (value: unknown) => {
    if (value === null || value === undefined || value === '') return '—'
    if (typeof value === 'boolean') return value ? tc('yes') : tc('no')
    if (typeof value === 'string' || typeof value === 'number') return String(value)
    return JSON.stringify(value)
  }
  return (
    <div className="overflow-hidden rounded-lg border">
      <Table>
        <TableHeader className="bg-muted/60">
          <TableRow className="hover:bg-transparent">
            <TableHead className="px-3">{t('field')}</TableHead>
            {before && <TableHead className="px-3">{t('before')}</TableHead>}
            {after && <TableHead className="px-3">{t('after')}</TableHead>}
          </TableRow>
        </TableHeader>
        <TableBody>
          {fields.map((field) => (
            <TableRow key={field} className="align-top hover:bg-transparent">
              <TableCell className="px-3 font-medium whitespace-normal">
                {labels.field(field)}
              </TableCell>
              {before && (
                <TableCell
                  className={
                    after
                      ? 'px-3 break-words whitespace-normal text-muted-foreground line-through decoration-destructive/50'
                      : 'px-3 break-words whitespace-normal'
                  }
                >
                  {show(before[field])}
                </TableCell>
              )}
              {after && (
                <TableCell className="px-3 break-words whitespace-normal">
                  {show(after[field])}
                </TableCell>
              )}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  )
}
