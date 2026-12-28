import { useTranslations } from 'use-intl'

import type { GapRow, GapsResult } from '@/api/generated/model'
import { EntryLink } from '@/components/ghg/entry-link'
import { buttonVariants } from '@/components/ui/button'
import { periodSearch } from '@/lib/assistant/place'
import { useMonths } from '@/lib/assistant/use-labels'
import { useStepNames } from '@/lib/ghg/use-step-names'

import { ResultEmpty, ResultFrame } from './result-frame'
import { useFirst } from './use-first'
import { useLeavePanel } from './use-leave-panel'

/** Months a question has no entry for; each opens the page that takes it. */
export function GapsCard({ result }: { result: GapsResult }) {
  const t = useTranslations('assistant.result')
  const { rows, more } = useFirst(result.rows, 6)
  return (
    <ResultFrame title={t('gaps')} result={result}>
      {result.rows.length === 0 ? (
        <ResultEmpty>{t('noGaps')}</ResultEmpty>
      ) : (
        <>
          <ul className="divide-y border-t">
            {rows.map((row) => (
              <Gap
                key={`${row.site.id} ${row.questionCode}`}
                row={row}
                withYear={result.start.slice(0, 4) !== result.end.slice(0, 4)}
              />
            ))}
          </ul>
          {more}
          {result.more > 0 && (
            <p className="px-3 pb-3 text-muted-foreground">{t('more', { count: result.more })}</p>
          )}
        </>
      )}
    </ResultFrame>
  )
}

function Gap({ row, withYear }: { row: GapRow; withYear: boolean }) {
  const t = useTranslations('assistant.result')
  const months = useMonths()
  const leave = useLeavePanel()
  const { listName } = useStepNames(Number(row.missing.at(0)?.slice(0, 4)), false)
  const question = listName(row.questionCode)
  return (
    <li className="grid gap-2 px-3 py-2.5">
      <div className="grid gap-0.5">
        <span className="font-medium wrap-anywhere">{question}</span>
        <span className="text-xs wrap-anywhere text-muted-foreground">{row.site.name}</span>
      </div>
      <ul className="flex flex-wrap gap-1.5">
        {row.missing.map((month) => (
          <li key={month}>
            <EntryLink
              siteId={row.site.id}
              step={{ code: row.questionCode }}
              search={periodSearch(month)}
              onClick={leave}
              aria-label={t('openMonth', {
                month: months.one(month),
                question,
                site: row.site.name,
              })}
              className={buttonVariants({ variant: 'outline', size: 'sm' })}
            >
              {months.short(month, withYear)}
            </EntryLink>
          </li>
        ))}
      </ul>
    </li>
  )
}
