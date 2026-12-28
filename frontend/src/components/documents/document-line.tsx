import { useState } from 'react'
import { toast } from 'sonner'
import { useFormatter, useTranslations } from 'use-intl'

import { useAgentsReject } from '@/api/generated/agents/agents'
import {
  useDocumentsCompleteLine,
  useDocumentsDismissLine,
} from '@/api/generated/documents/documents'
import type { DocumentLineRow } from '@/api/generated/model'
import { useSitesList } from '@/api/generated/sites/sites'
import { StatusBadge, type Tone } from '@/components/approvals/status'
import { LineEditor } from '@/components/documents/line-editor'
import { SearchSelect } from '@/components/search-select'
import { SimpleSelect } from '@/components/simple-select'
import { Button } from '@/components/ui/button'
import { Field, FieldError, FieldLabel } from '@/components/ui/field'
import { emissionOf, monthKey, monthsOf, picksOnLine } from '@/lib/documents'
import { errorMessage } from '@/lib/errors'
import { useReportNumber } from '@/lib/ghg/api'

const TONES: Record<string, Tone> = {
  ready: 'primary',
  confirmed: 'success',
  dismissed: 'muted',
  open: 'warning',
}
const PROBLEMS = ['site', 'period', 'question', 'flight', 'values'] as const

/** One entry read from the bill: what would be saved beside what the bill says. */
export function DocumentLine({
  line,
  mine,
  onChanged,
}: {
  line: DocumentLineRow
  mine: boolean
  onChanged: () => Promise<unknown>
}) {
  const t = useTranslations('documents.line')
  const tq = useTranslations('ghg.questions')
  const tg = useTranslations('ghg.footer')
  const tc = useTranslations('app.common')
  const format = useFormatter()
  const number = useReportNumber()
  const [editing, setEditing] = useState(false)
  const done = {
    onSuccess: () => toast.success(t('rejected')),
    onError: (error: unknown) => toast.error(errorMessage(error, tc('somethingWrong'))),
    onSettled: onChanged,
  }
  const reject = useAgentsReject({ mutation: done })
  const dismiss = useDocumentsDismissLine({ mutation: done })

  const { read } = line
  const day = (text: string) =>
    /^\d{4}-\d{2}-\d{2}$/.test(text)
      ? format.dateTime(new Date(`${text}T00:00:00Z`), { dateStyle: 'medium', timeZone: 'UTC' })
      : text
  const period =
    read.periodStart && read.periodEnd && read.periodStart !== read.periodEnd
      ? t('to', { start: day(read.periodStart), end: day(read.periodEnd) })
      : day(read.periodEnd || read.periodStart)
  const problem = PROBLEMS.find((p) => p === line.problem) ?? 'values'
  const state =
    line.state === 'open'
      ? t(`problems.${problem}`)
      : t(`states.${line.state as 'ready' | 'confirmed' | 'dismissed'}`)
  const active = mine && (line.state === 'open' || line.state === 'ready')
  const emission = emissionOf(line.preview)
  const refusal = line.actionError?.detail
  const problems = [
    ...Object.values(line.errors),
    ...(typeof refusal === 'string' && line.state === 'open' ? [refusal] : []),
  ]

  const onBill: [string, string][] = [
    [t('item'), read.description],
    [t('period'), period],
    [t('amount'), [read.quantity, read.unit].filter(Boolean).join(' ')],
    [t('cost'), [read.amount, read.currency].filter(Boolean).join(' ')],
  ]
  const entry: [string, string][] = [
    [t('site'), line.siteName ?? t('notChosen')],
    [
      t('month'),
      line.year && line.month
        ? format.dateTime(new Date(Date.UTC(line.year, line.month - 1, 15)), {
            month: 'long',
            year: 'numeric',
            timeZone: 'UTC',
          })
        : t('notChosen'),
    ],
    ...line.values.map((v): [string, string] => [v.label, v.value]),
  ]

  return (
    <li className="grid gap-3 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-base font-medium">
          {line.questionCode ? tq(`${line.questionCode as 'Q1'}.name`) : t('unknown')}
        </h2>
        <StatusBadge tone={TONES[line.state] ?? 'outline'}>{state}</StatusBadge>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <Facts title={t('entry')} rows={entry} strong />
        <Facts title={t('onBill')} rows={onBill.filter(([, value]) => value)} />
      </div>
      {problems.length > 0 && line.state === 'open' && (
        <ul className="grid gap-1 text-sm text-destructive">
          {problems.map((text) => (
            <li key={text}>{text}</li>
          ))}
        </ul>
      )}
      {mine && picksOnLine(line) && <Picks line={line} onChanged={onChanged} />}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-muted-foreground tabular-nums">
          {emission !== null && line.state !== 'open' && line.state !== 'dismissed' && (
            <>
              <span className="text-base font-medium text-foreground">
                {number(String(emission))}
              </span>{' '}
              {tg('unit')}
            </>
          )}
        </p>
        {active && (
          <div className="flex flex-wrap gap-2">
            <Button
              variant="ghost"
              size="sm"
              pending={reject.isPending || dismiss.isPending}
              onClick={() =>
                line.state === 'ready' && line.actionId
                  ? reject.mutate({ data: { ids: [line.actionId] } })
                  : dismiss.mutate({ data: { lineId: line.id } })
              }
            >
              {t('reject')}
            </Button>
            <Button variant="outline" size="sm" onClick={() => setEditing(true)}>
              {t('edit')}
            </Button>
          </div>
        )}
      </div>
      {editing && (
        <LineEditor
          line={line}
          onClose={() => setEditing(false)}
          onSaved={() => {
            setEditing(false)
            void onChanged()
          }}
        />
      )}
    </li>
  )
}

function Facts({
  title,
  rows,
  strong = false,
}: {
  title: string
  rows: [string, string][]
  strong?: boolean
}) {
  return (
    <div className="min-w-0">
      <h3 className="mb-1.5 text-xs font-medium text-muted-foreground">{title}</h3>
      <dl className="grid grid-cols-[minmax(5rem,auto)_minmax(0,1fr)] gap-x-3 gap-y-1 text-sm">
        {rows.map(([label, value]) => (
          <div key={label} className="contents">
            <dt className="text-muted-foreground">{label}</dt>
            <dd
              className={
                strong
                  ? 'font-medium [overflow-wrap:anywhere] tabular-nums'
                  : '[overflow-wrap:anywhere] tabular-nums'
              }
            >
              {value}
            </dd>
          </div>
        ))}
      </dl>
    </div>
  )
}

/** The site or month the bill leaves open, chosen in place; the last choice sends the line on. */
function Picks({ line, onChanged }: { line: DocumentLineRow; onChanged: () => Promise<unknown> }) {
  const t = useTranslations('documents.line')
  const tc = useTranslations('app.common')
  const format = useFormatter()
  const sites = useSitesList()
  const [site, setSite] = useState(line.siteId ?? '')
  const [month, setMonth] = useState(
    line.year && line.month ? monthKey({ year: line.year, month: line.month }) : '',
  )
  const complete = useDocumentsCompleteLine({ mutation: { onSuccess: onChanged } })
  const months = monthsOf(line.read.periodStart, line.read.periodEnd)
  const send = (siteId: string, key: string) => {
    if (!siteId || !key) return
    const [year, number] = key.split('-').map(Number)
    complete.mutate({ data: { lineId: line.id, siteId, year, month: number } })
  }
  // Without dates on the bill there is nothing to choose from here: Edit has the full picker.
  if (!line.month && !months.length) return null
  const error = complete.isError ? errorMessage(complete.error, tc('somethingWrong')) : undefined

  return (
    <div className="grid gap-3 rounded-lg bg-warning/10 p-3 sm:grid-cols-2">
      {!line.siteId && (
        <Field data-invalid={Boolean(error)}>
          <FieldLabel htmlFor={`site-${line.id}`}>{t('site')}</FieldLabel>
          <SearchSelect
            id={`site-${line.id}`}
            value={site}
            disabled={complete.isPending}
            options={(sites.data?.items ?? []).map((s) => ({ value: s.id, label: s.name }))}
            placeholder={t('chooseSite')}
            emptyText={t('noSites')}
            onChange={(next) => {
              setSite(next)
              send(next, month)
            }}
          />
        </Field>
      )}
      {!line.month && (
        <Field data-invalid={Boolean(error)}>
          <FieldLabel htmlFor={`month-${line.id}`}>{t('month')}</FieldLabel>
          <SimpleSelect
            id={`month-${line.id}`}
            value={month}
            disabled={complete.isPending}
            options={months.map((m) => ({
              value: monthKey(m),
              label: format.dateTime(new Date(Date.UTC(m.year, m.month - 1, 15)), {
                month: 'long',
                year: 'numeric',
                timeZone: 'UTC',
              }),
            }))}
            placeholder={t('chooseMonth')}
            onChange={(next) => {
              setMonth(next)
              send(site, next)
            }}
          />
        </Field>
      )}
      {!line.month && months.length > 1 && (
        <p className="text-sm sm:col-span-full">{t('twoMonths')}</p>
      )}
      <FieldError className="sm:col-span-full" errors={[error ? { message: error } : undefined]} />
    </div>
  )
}
