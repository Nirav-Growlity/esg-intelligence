import { useQueryClient } from '@tanstack/react-query'
import { type ComponentProps, type ReactNode, useState } from 'react'
import { toast } from 'sonner'
import { useFormatter, useTranslations } from 'use-intl'

import {
  getAgentsActionsQueryKey,
  useAgentsActions,
  useAgentsConfirm,
  useAgentsEdit,
  useAgentsReject,
} from '@/api/generated/agents/agents'
import type { ActionRow, ConfirmOut } from '@/api/generated/model'
import { StatusBadge, type Tone } from '@/components/approvals/status'
import { PageHeader } from '@/components/page-header'
import { TableMessage, TableSkeleton } from '@/components/table-states'
import { Button as SdkButton } from '@/components/ui-sdk/button'
import { Checkbox } from '@/components/ui-sdk/checkbox'
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui-sdk/dialog'
import { Field, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Spinner } from '@/components/ui/spinner'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { errorMessage } from '@/lib/errors'
import { useFormatDate } from '@/lib/format'

import { STATUSES, type Status } from './statuses'

const TONES: Record<string, Tone> = {
  pending: 'warning',
  confirmed: 'success',
  rejected: 'muted',
  failed: 'danger',
  expired: 'muted',
}

type Payload = Record<string, unknown>
type Plain = string | number | null

const isPlain = (value: unknown): value is Plain =>
  value === null || typeof value === 'string' || typeof value === 'number'

function formPayload(row: ActionRow): Payload | null {
  const value = row.input.formPayload
  return value && typeof value === 'object' ? (value as Payload) : null
}

function previewEmission(row: ActionRow): number | null {
  const entries = (row.preview as { entries?: { emission: string | null }[] } | null)?.entries
  if (!entries?.length) return null
  return entries.reduce((sum, e) => sum + (e.emission ? Number(e.emission) : 0), 0)
}

/** The UI SDK button (ADR 0025) with the app's working state: a spinner in place, at full
 * strength (DESIGN.md, "Button to progress"). */
function Button({
  pending = false,
  disabled,
  children,
  ...props
}: Omit<ComponentProps<typeof SdkButton>, 'children'> & {
  pending?: boolean
  children?: ReactNode
}) {
  return (
    <SdkButton {...props} disabled={disabled || pending} aria-busy={pending || undefined}>
      {pending && <Spinner data-icon="inline-start" aria-hidden />}
      {children}
    </SdkButton>
  )
}

/** What outside agents proposed for this person (or, for an org admin, for anyone in the
 * org): confirm, edit or reject, one at a time or the selected ones together. */
export function AgentQueue({
  status,
  onStatus,
}: {
  status: Status
  onStatus: (status: Status) => void
}) {
  const t = useTranslations('agents.queue')
  const tc = useTranslations('app.common')
  const format = useFormatter()
  const formatDate = useFormatDate()
  const queryClient = useQueryClient()
  const list = useAgentsActions({ status })
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const [editing, setEditing] = useState<ActionRow | null>(null)
  // Which control started the running confirm or reject: the bulk actions or one row's id.
  const [acting, setActing] = useState('')
  const refresh = () => {
    setSelected(new Set())
    return queryClient.invalidateQueries({ queryKey: getAgentsActionsQueryKey() })
  }
  const report = (data: { result: ConfirmOut }, done: 'confirmed' | 'rejected') => {
    const outcomes = data.result.outcomes
    const ok = outcomes.filter((o) => o.status === done).length
    const failed = outcomes.length - ok
    if (ok) toast.success(t(done, { count: ok }))
    if (failed) toast.error(t('someFailed', { count: failed }))
  }
  const confirm = useAgentsConfirm({
    mutation: {
      onSuccess: (data) => report(data, 'confirmed'),
      onError: (error) => toast.error(errorMessage(error, tc('somethingWrong'))),
      onSettled: refresh,
    },
  })
  const reject = useAgentsReject({
    mutation: {
      onSuccess: (data) => report(data, 'rejected'),
      onError: (error) => toast.error(errorMessage(error, tc('somethingWrong'))),
      onSettled: refresh,
    },
  })
  const busy = confirm.isPending || reject.isPending
  const working = (mutation: typeof confirm | typeof reject, by: string) =>
    mutation.isPending && acting === by

  const rows = list.data?.items ?? []
  const pending = status === 'pending'
  const confirmable = rows.filter((r) => r.mine && r.status === 'pending')
  const chosen = [...selected]
  const chosenMine = chosen.filter((id) => confirmable.some((r) => r.id === id))
  const columns = pending ? 8 : 7
  const allChecked = rows.length > 0 && selected.size === rows.length
  const period = (row: ActionRow) =>
    row.year && row.month
      ? format.dateTime(new Date(Date.UTC(row.year, row.month - 1, 15)), {
          month: 'short',
          year: 'numeric',
          timeZone: 'UTC',
        })
      : ''
  const toggle = (id: string, on: boolean) =>
    setSelected((prev) => {
      const next = new Set(prev)
      if (on) next.add(id)
      else next.delete(id)
      return next
    })

  return (
    <>
      <PageHeader
        title={t('title')}
        actions={
          pending &&
          selected.size > 0 && (
            <>
              <Button
                variant="outline"
                size="sm"
                disabled={busy}
                pending={working(reject, 'bulk')}
                onClick={() => {
                  setActing('bulk')
                  reject.mutate({ data: { ids: chosen } })
                }}
              >
                {t('rejectSelected', { count: selected.size })}
              </Button>
              <Button
                size="sm"
                disabled={busy || chosenMine.length === 0}
                pending={working(confirm, 'bulk')}
                onClick={() => {
                  setActing('bulk')
                  confirm.mutate({ data: { ids: chosenMine } })
                }}
              >
                {t('confirmSelected', { count: chosenMine.length })}
              </Button>
            </>
          )
        }
      />
      <Tabs
        value={status}
        onValueChange={(value) => {
          setSelected(new Set())
          onStatus(value as Status)
        }}
        className="mb-4"
      >
        <TabsList>
          {STATUSES.map((s) => (
            <TabsTrigger key={s} value={s}>
              {t(`tabs.${s}`)}
            </TabsTrigger>
          ))}
        </TabsList>
      </Tabs>
      <div className="overflow-x-auto rounded-xl border bg-card">
        <Table>
          <TableHeader>
            <TableRow className="bg-muted/50 hover:bg-muted/50">
              {pending && (
                <TableHead className="w-10">
                  <Checkbox
                    aria-label={t('selectAll')}
                    checked={allChecked}
                    disabled={!rows.length}
                    onCheckedChange={(on) =>
                      setSelected(on === true ? new Set(rows.map((r) => r.id)) : new Set())
                    }
                  />
                </TableHead>
              )}
              <TableHead>{t('columns.proposal')}</TableHead>
              <TableHead>{t('columns.period')}</TableHead>
              <TableHead className="text-right">{t('columns.emission')}</TableHead>
              <TableHead>{t('columns.agent')}</TableHead>
              <TableHead>{t('columns.for')}</TableHead>
              <TableHead>{pending ? t('columns.expires') : t('columns.status')}</TableHead>
              {pending && <TableHead className="text-right">{t('columns.actions')}</TableHead>}
            </TableRow>
          </TableHeader>
          <TableBody>
            {list.isPending ? (
              <TableSkeleton columns={columns} />
            ) : list.isError ? (
              <TableMessage columns={columns}>
                {errorMessage(list.error, tc('loadFailed'))}
              </TableMessage>
            ) : !list.data.enabled && !rows.length ? (
              <TableMessage columns={columns}>{t('off')}</TableMessage>
            ) : !rows.length ? (
              <TableMessage columns={columns}>{t('empty')}</TableMessage>
            ) : (
              rows.map((row) => {
                const emission = previewEmission(row)
                // Message keys can't hold the operation name's dot.
                const opKey = `operations.${row.operation.replace('.', '_')}`
                const label = t.has(opKey)
                  ? t(opKey as 'operations.ghg_create_entry')
                  : row.operation
                return (
                  <TableRow key={row.id} data-state={selected.has(row.id) ? 'selected' : undefined}>
                    {pending && (
                      <TableCell>
                        <Checkbox
                          aria-label={t('selectRow', { summary: row.summary })}
                          checked={selected.has(row.id)}
                          onCheckedChange={(on) => toggle(row.id, on === true)}
                        />
                      </TableCell>
                    )}
                    <TableCell>
                      <div className="font-medium">{label}</div>
                      <div className="text-xs text-muted-foreground">
                        {row.questionCode}
                        {row.siteName ? `, ${row.siteName}` : ''}
                      </div>
                      {typeof row.error?.detail === 'string' && (
                        <div className="text-xs text-destructive">{row.error.detail}</div>
                      )}
                    </TableCell>
                    <TableCell className="whitespace-nowrap tabular-nums">{period(row)}</TableCell>
                    <TableCell className="text-right tabular-nums">
                      {emission === null
                        ? ''
                        : format.number(emission, { maximumFractionDigits: 4 })}
                    </TableCell>
                    <TableCell>{row.agentName}</TableCell>
                    <TableCell>{row.onBehalfOf}</TableCell>
                    <TableCell className="whitespace-nowrap">
                      {pending ? (
                        formatDate(row.expiresAt, true)
                      ) : (
                        <StatusBadge tone={TONES[row.status] ?? 'outline'}>
                          {t.has(`statuses.${row.status}`)
                            ? t(`statuses.${row.status}`)
                            : row.status}
                        </StatusBadge>
                      )}
                    </TableCell>
                    {pending && (
                      <TableCell className="text-right whitespace-nowrap">
                        <div className="inline-flex gap-1.5">
                          {row.mine && formPayload(row) && (
                            <Button variant="ghost" size="sm" onClick={() => setEditing(row)}>
                              {t('edit')}
                            </Button>
                          )}
                          <Button
                            variant="outline"
                            size="sm"
                            disabled={busy}
                            pending={working(reject, row.id)}
                            onClick={() => {
                              setActing(row.id)
                              reject.mutate({ data: { ids: [row.id] } })
                            }}
                          >
                            {t('reject')}
                          </Button>
                          {row.mine && (
                            <Button
                              size="sm"
                              disabled={busy}
                              pending={working(confirm, row.id)}
                              onClick={() => {
                                setActing(row.id)
                                confirm.mutate({ data: { ids: [row.id] } })
                              }}
                            >
                              {t('confirm')}
                            </Button>
                          )}
                        </div>
                      </TableCell>
                    )}
                  </TableRow>
                )
              })
            )}
          </TableBody>
        </Table>
      </div>
      {editing && (
        <EditDialog
          row={editing}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null)
            void refresh()
          }}
        />
      )}
    </>
  )
}

/** The person changes the values the agent proposed; the server previews them again. */
function EditDialog({
  row,
  onClose,
  onSaved,
}: {
  row: ActionRow
  onClose: () => void
  onSaved: () => void
}) {
  const t = useTranslations('agents.queue')
  const tc = useTranslations('app.common')
  const original = formPayload(row) ?? {}
  // Only plain values are editable; nested ones go back as the agent sent them.
  const [values, setValues] = useState<Record<string, string>>(() =>
    Object.fromEntries(
      Object.entries(original).flatMap(([k, v]) =>
        isPlain(v) ? [[k, v === null ? '' : String(v)]] : [],
      ),
    ),
  )
  const edit = useAgentsEdit({
    mutation: {
      onSuccess: () => {
        toast.success(t('saved'))
        onSaved()
      },
      onError: (error) => toast.error(errorMessage(error, tc('somethingWrong'))),
    },
  })
  const save = () => {
    // Numbers stay numbers, as the agent sent them.
    const payload = Object.fromEntries(
      Object.entries(values).map(([k, v]) => [
        k,
        typeof original[k] === 'number' && v.trim() !== '' && !Number.isNaN(Number(v))
          ? Number(v)
          : v,
      ]),
    )
    edit.mutate({
      data: { id: row.id, input: { ...row.input, formPayload: { ...original, ...payload } } },
    })
  }

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{t('editTitle')}</DialogTitle>
        </DialogHeader>
        <form
          id="agent-edit"
          className="grid gap-3"
          onSubmit={(event) => {
            event.preventDefault()
            save()
          }}
        >
          {Object.keys(values).map((key) => (
            <Field key={key}>
              <FieldLabel htmlFor={`agent-edit-${key}`}>{key}</FieldLabel>
              <Input
                id={`agent-edit-${key}`}
                value={values[key]}
                onChange={(event) => setValues({ ...values, [key]: event.target.value })}
              />
            </Field>
          ))}
        </form>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button type="submit" form="agent-edit" pending={edit.isPending}>
            {t('save')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
