import { useRef, useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { useApprovalsAccess, useApprovalsDecideAccess } from '@/api/generated/approvals/approvals'
import type { AccessRow } from '@/api/generated/model'
import { HoldButton } from '@/components/hold-button'
import { SimpleSelect } from '@/components/simple-select'
import { TableMessage, TableSkeleton } from '@/components/table-states'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Field, FieldLabel } from '@/components/ui/field'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { Textarea } from '@/components/ui/textarea'
import { MAX_NOTE, reviewAction, startingHours } from '@/lib/approvals/access'
import { useRefreshApprovals } from '@/lib/approvals/held'
import { useHourOptions, useStaffRole } from '@/lib/approvals/labels'
import { errorMessage } from '@/lib/errors'
import { useFormatDate } from '@/lib/format'
import { pulse } from '@/lib/motion'

import { AccessStateBadge } from './status'

type View = 'pending' | 'active' | 'history'
type Decision = 'approve' | 'reject' | 'revoke'

/** The Super Admin's edit-access requests (AccessRequestReview.tsx): pending, active or past,
 * each opening a review with approve, reject or revoke. */
export function AccessReview() {
  const t = useTranslations('approvals.access')
  const tc = useTranslations('app.common')
  const formatDate = useFormatDate()
  const role = useStaffRole()
  const [view, setView] = useState<View>('pending')
  const [selected, setSelected] = useState<AccessRow | null>(null)
  // The button that opened the review, pulsed when the decision is saved.
  const opener = useRef<HTMLButtonElement | null>(null)
  const list = useApprovalsAccess({ view })
  const rows = list.data?.requests
  const columns = 7

  return (
    <section className="grid gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-base font-medium">{t('title')}</h2>
        <SimpleSelect
          aria-label={t('view')}
          className="w-44"
          value={view}
          onChange={(next) => setView(next as View)}
          options={(['pending', 'active', 'history'] as const).map((v) => ({
            value: v,
            label: t(`views.${v}`),
          }))}
        />
      </div>
      <div className="overflow-x-auto rounded-xl border bg-card">
        <Table className="min-w-[860px]">
          <TableHeader>
            <TableRow className="bg-muted/50 hover:bg-muted/50">
              <TableHead>{t('columns.organization')}</TableHead>
              <TableHead>{t('columns.requestedBy')}</TableHead>
              <TableHead>{t('columns.reason')}</TableHead>
              <TableHead>{view === 'active' ? t('columns.ends') : t('columns.duration')}</TableHead>
              <TableHead>{t('columns.sent')}</TableHead>
              <TableHead>{t('columns.status')}</TableHead>
              <TableHead className="text-right">{t('columns.actions')}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {list.isPending ? (
              <TableSkeleton columns={columns} />
            ) : list.isError ? (
              <TableMessage columns={columns}>
                {errorMessage(list.error, tc('loadFailed'))}
              </TableMessage>
            ) : !rows?.length ? (
              <TableMessage columns={columns}>{t('empty')}</TableMessage>
            ) : (
              rows.map((row) => (
                <TableRow key={row.id} className="align-top">
                  <TableCell className="font-medium">{row.orgName}</TableCell>
                  <TableCell>
                    <span className="block">{row.requesterName}</span>
                    <span className="text-xs text-muted-foreground">{role(row.requesterRole)}</span>
                  </TableCell>
                  <TableCell className="max-w-60 whitespace-normal">
                    <span className="line-clamp-2 text-xs">{row.reason}</span>
                  </TableCell>
                  <TableCell className="whitespace-nowrap tabular-nums">
                    {view === 'active'
                      ? formatDate(row.expiresAt, true)
                      : t('hours', { count: row.grantedHours ?? row.requestedHours })}
                  </TableCell>
                  <TableCell className="whitespace-nowrap text-muted-foreground tabular-nums">
                    {formatDate(row.createdAt, true)}
                  </TableCell>
                  <TableCell>
                    <AccessStateBadge row={row} />
                  </TableCell>
                  <TableCell className="text-right">
                    <Button
                      size="sm"
                      variant={row.state === 'pending' ? 'default' : 'outline'}
                      onClick={(e) => {
                        opener.current = e.currentTarget
                        setSelected(row)
                      }}
                    >
                      {t(`actions.${reviewAction(row.state)}`)}
                    </Button>
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </div>
      <AccessDecisionDialog
        row={selected}
        onClose={() => setSelected(null)}
        onDecided={() => pulse(opener.current)}
      />
    </section>
  )
}

function AccessDecisionDialog({
  row,
  onClose,
  onDecided,
}: {
  row: AccessRow | null
  onClose: () => void
  onDecided: () => void
}) {
  const t = useTranslations('approvals.access')
  const tc = useTranslations('app.common')
  const formatDate = useFormatDate()
  const role = useStaffRole()
  const hourOptions = useHourOptions()
  const refresh = useRefreshApprovals()
  const decide = useApprovalsDecideAccess()
  const [hours, setHours] = useState('')
  const [note, setNote] = useState('')
  const [shown, setShown] = useState<AccessRow | null>(null)
  if (row !== shown) {
    setShown(row)
    setHours(String(startingHours(row?.requestedHours ?? 0)))
    setNote('')
  }
  const saving = decide.isPending
  const deciding = decide.variables?.data.decision

  const submit = async (decision: Decision) => {
    if (!row) return
    const messages = { approve: t('approved'), reject: t('rejected'), revoke: t('revoked') }
    try {
      await decide.mutateAsync({
        data: {
          id: row.id,
          decision,
          hours: decision === 'approve' ? Number(hours) : undefined,
          note: note.trim() || undefined,
        },
      })
      toast.success(messages[decision])
      onDecided()
    } catch (error) {
      toast.error(errorMessage(error, t('unableToSave')))
    }
    onClose()
    await refresh()
  }

  const state = row?.state
  return (
    <Dialog open={row !== null} onOpenChange={(open) => !open && !saving && onClose()}>
      <DialogContent className="sm:max-w-lg">
        {row && (
          <>
            <DialogHeader>
              <DialogTitle>{row.orgName}</DialogTitle>
              <DialogDescription>
                {t('asked', {
                  name: row.requesterName,
                  role: role(row.requesterRole),
                  hours: t('hours', { count: row.requestedHours }),
                  time: formatDate(row.createdAt, true),
                })}
              </DialogDescription>
            </DialogHeader>
            <div className="grid gap-4 text-sm">
              <div>
                <AccessStateBadge row={row} />
              </div>
              <div className="grid gap-1">
                <span className="text-xs font-medium text-muted-foreground">{t('reason')}</span>
                <p className="break-words whitespace-pre-wrap">{row.reason}</p>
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
              {state === 'pending' && (
                <Field>
                  <FieldLabel htmlFor="access-hours">{t('giveAccessFor')}</FieldLabel>
                  <SimpleSelect
                    id="access-hours"
                    value={hours}
                    onChange={setHours}
                    options={hourOptions}
                  />
                </Field>
              )}
              {(state === 'pending' || state === 'approved') && (
                <Field>
                  <FieldLabel htmlFor="access-note">{t('note')}</FieldLabel>
                  <Textarea
                    id="access-note"
                    rows={3}
                    maxLength={MAX_NOTE}
                    value={note}
                    onChange={(e) => setNote(e.target.value)}
                  />
                </Field>
              )}
            </div>
            {(state === 'pending' || state === 'approved') && (
              <DialogFooter>
                {state === 'pending' ? (
                  <>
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
                      {t('approve')}
                    </Button>
                  </>
                ) : (
                  <HoldButton pending={saving} onConfirm={() => void submit('revoke')}>
                    {tc('holdTo', { label: t('revoke') })}
                  </HoldButton>
                )}
              </DialogFooter>
            )}
          </>
        )}
      </DialogContent>
    </Dialog>
  )
}
