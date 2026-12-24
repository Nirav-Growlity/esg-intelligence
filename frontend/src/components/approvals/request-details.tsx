import { TriangleAlert } from 'lucide-react'
import { useTranslations } from 'use-intl'

import { useApprovalsChange } from '@/api/generated/approvals/approvals'
import type { AccessRow, ChangeDetail, ChangeRow } from '@/api/generated/model'
import { useAuditLabels } from '@/components/audit/labels'
import { TableSkeleton } from '@/components/table-states'
import { Alert, AlertDescription } from '@/components/ui/alert'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { useStaffRole } from '@/lib/approvals/labels'
import type { ApprovalItem } from '@/lib/approvals/requests'
import { errorMessage } from '@/lib/errors'
import { useFormatDate } from '@/lib/format'

import { AccessStateBadge, StatusBadge, type Tone } from './status'

const STATUS_TONES: Record<string, Tone> = {
  pending: 'warning',
  applying: 'primary',
  approved: 'success',
  rejected: 'danger',
  cancelled: 'muted',
}

export function RequestStatus({ item }: { item: ApprovalItem }) {
  const t = useTranslations('approvals.changes.statuses')
  if (item.kind === 'access') return <AccessStateBadge row={item.row} />
  const { status } = item.row
  return (
    <StatusBadge tone={STATUS_TONES[status] ?? 'outline'}>
      {t.has(status) ? t(status) : status}
    </StatusBadge>
  )
}

/** Everything a request says: a change's before and after, or why access was asked for. */
export function RequestDetails({ item }: { item: ApprovalItem }) {
  return item.kind === 'change' ? <ChangeBody id={item.id} /> : <AccessBody row={item.row} />
}

function ChangeBody({ id }: { id: string }) {
  const t = useTranslations('approvals.changes')
  const tc = useTranslations('app.common')
  const detail = useApprovalsChange(id)
  const data = detail.data
  if (detail.isError && !data) {
    return (
      <p role="alert" className="text-sm text-destructive">
        {errorMessage(detail.error, tc('loadFailed'))}
      </p>
    )
  }
  if (!data) {
    return (
      <div aria-hidden className="overflow-hidden rounded-lg border">
        <Table>
          <TableBody>
            <TableSkeleton columns={3} rows={4} plain />
          </TableBody>
        </Table>
      </div>
    )
  }
  return (
    <div className="grid min-w-0 animate-reveal gap-4 text-sm">
      {data.lastError && data.status === 'pending' && (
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
          <span className="font-medium">{t('newLogo')}</span>
          <img
            src={data.logoUrl}
            alt={t('newLogoAlt')}
            className="max-h-24 w-fit max-w-full rounded-lg border bg-white object-contain p-1"
          />
        </div>
      )}
      {data.removesLogo && <p className="text-muted-foreground">{t('removesLogo')}</p>}
      {data.decidedAt && (
        <p className="text-muted-foreground">
          <DecidedLine detail={data} />
        </p>
      )}
    </div>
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
  const cell = 'px-3 py-2 whitespace-normal [overflow-wrap:anywhere]'
  return (
    <div className="overflow-x-auto rounded-lg border">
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
              <TableCell className="px-3 py-2 font-medium whitespace-normal">
                {labels.field(field)}
              </TableCell>
              {before && (
                <TableCell
                  className={
                    after
                      ? `${cell} text-muted-foreground line-through decoration-destructive/50`
                      : cell
                  }
                >
                  {show(before[field])}
                </TableCell>
              )}
              {after && <TableCell className={cell}>{show(after[field])}</TableCell>}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  )
}

function AccessBody({ row }: { row: AccessRow }) {
  const t = useTranslations('approvals.access')
  const formatDate = useFormatDate()
  const role = useStaffRole()
  const { state } = row
  return (
    <div className="grid min-w-0 gap-4 text-sm">
      <p className="text-muted-foreground">
        {t('asked', {
          name: row.requesterName,
          role: role(row.requesterRole),
          hours: t('hours', { count: row.requestedHours }),
          time: formatDate(row.createdAt, true),
        })}
      </p>
      <div className="grid gap-1">
        <span className="font-medium">{t('reason')}</span>
        <p className="max-w-[65ch] [overflow-wrap:anywhere] whitespace-pre-wrap">{row.reason}</p>
      </div>
      {state === 'approved' && (
        <p className="text-muted-foreground">
          {t('endsAt', { time: formatDate(row.expiresAt, true) })}
        </p>
      )}
      {state === 'cancelled' && (
        <p className="text-muted-foreground">
          {t('cancelledOn', { time: formatDate(row.updatedAt, true) })}
        </p>
      )}
      {row.decidedAt && state !== 'pending' && state !== 'cancelled' && (
        <p className="text-muted-foreground">
          {row.deciderName
            ? t('decided', { name: row.deciderName, time: formatDate(row.decidedAt, true) })
            : t('decidedNoName', { time: formatDate(row.decidedAt, true) })}
          {row.decisionNote ? `: "${row.decisionNote}"` : ''}
        </p>
      )}
    </div>
  )
}
