import { ChevronDown, Paperclip } from 'lucide-react'
import { useLocale, useTranslations } from 'use-intl'

import type { EntriesResult, EntryLine } from '@/api/generated/model'
import { StatusBadge, type Tone } from '@/components/approvals/status'
import { EntryLink } from '@/components/ghg/entry-link'
import { buttonVariants } from '@/components/ui/button'
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible'
import { periodSearch } from '@/lib/assistant/place'
import { amount } from '@/lib/assistant/results'
import { useMonths } from '@/lib/assistant/use-labels'
import { useStepNames } from '@/lib/ghg/use-step-names'

import { ResultEmpty, ResultFrame } from './result-frame'
import { useFirst } from './use-first'
import { useLeavePanel } from './use-leave-panel'

const TONES: Record<string, Tone> = {
  review: 'warning',
  approved: 'success',
  rejected: 'danger',
}

export function EntriesCard({ result }: { result: EntriesResult }) {
  const t = useTranslations('assistant.result')
  const { rows, more } = useFirst(result.rows, 6)
  return (
    <ResultFrame
      title={t(result.order, { shown: result.rows.length, count: result.count })}
      result={result}
      unit={t('unit')}
    >
      {result.rows.length === 0 ? (
        <ResultEmpty>{t('noEntries')}</ResultEmpty>
      ) : (
        <>
          <ul className="divide-y border-t">
            {rows.map((row) => (
              <Entry key={row.id} row={row} />
            ))}
          </ul>
          {more}
        </>
      )}
    </ResultFrame>
  )
}

function Entry({ row }: { row: EntryLine }) {
  const t = useTranslations('assistant.result')
  const ta = useTranslations('approvals.ghg.statuses')
  const locale = useLocale()
  const months = useMonths()
  const leave = useLeavePanel()
  const { listName } = useStepNames(Number(row.month.slice(0, 4)), false)
  const { approvalStatus: status } = row
  return (
    <Collapsible render={<li />}>
      <CollapsibleTrigger className="group flex w-full items-start gap-2 px-3 py-2.5 text-left transition-colors outline-none hover:bg-muted/50 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:ring-inset">
        <span className="grid min-w-0 flex-1 gap-0.5">
          <span className="font-medium wrap-anywhere">{listName(row.questionCode)}</span>
          <span className="text-xs wrap-anywhere text-muted-foreground">
            {[row.site.name, months.one(row.month)].join(', ')}
          </span>
          {status && status !== 'approved' && (
            <span className="pt-0.5">
              <StatusBadge tone={TONES[status] ?? 'muted'}>
                {ta.has(status) ? ta(status) : status}
              </StatusBadge>
            </span>
          )}
        </span>
        <span className="shrink-0 font-medium tabular-nums">
          {row.emission === null ? '–' : amount(row.emission, locale)}
        </span>
        <ChevronDown
          aria-hidden
          className="mt-0.5 size-4 shrink-0 text-muted-foreground transition-transform duration-200 group-data-panel-open:rotate-180"
        />
      </CollapsibleTrigger>
      <CollapsibleContent className="h-(--collapsible-panel-height) overflow-hidden transition-[height,opacity] duration-240 data-ending-style:h-0 data-ending-style:opacity-0 data-ending-style:duration-200 data-starting-style:h-0 data-starting-style:opacity-0">
        <div className="grid gap-3 px-3 pb-3">
          <dl className="grid grid-cols-[minmax(0,2fr)_minmax(0,3fr)] gap-x-3 gap-y-1">
            {row.answers.map((answer, n) => (
              <Answered key={n} label={answer.label} value={answer.value} />
            ))}
            {row.factor !== null && (
              <Answered
                label={t('factor')}
                value={[row.factor, row.factorUnit, row.factorSource].filter(Boolean).join(' ')}
              />
            )}
          </dl>
          {row.hasFile && (
            <p className="flex items-center gap-1.5 text-muted-foreground">
              <Paperclip className="size-4" aria-hidden />
              {t('file')}
            </p>
          )}
          <EntryLink
            siteId={row.site.id}
            step={{ code: row.questionCode, methodology: row.methodology || undefined }}
            search={periodSearch(row.month)}
            onClick={leave}
            className={buttonVariants({ variant: 'outline', className: 'justify-self-start' })}
          >
            {t('openEntry')}
          </EntryLink>
        </div>
      </CollapsibleContent>
    </Collapsible>
  )
}

function Answered({ label, value }: { label: string; value: string }) {
  return (
    <>
      <dt className="wrap-anywhere text-muted-foreground">{label}</dt>
      <dd className="wrap-anywhere">{value}</dd>
    </>
  )
}
