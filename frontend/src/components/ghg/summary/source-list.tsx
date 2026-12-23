import { Check, ChevronDown } from 'lucide-react'
import { useLocale, useTranslations } from 'use-intl'

import { Badge } from '@/components/ui/badge'
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible'
import { barWidth, categoryShare, summaryAmount } from '@/lib/ghg/summary'
import { cn } from '@/lib/utils'

export interface SourceRow {
  code: string
  name: string
  value: number
  color: string
  /** Scope 2's avoided emission: listed, and left out of the total. */
  avoided?: boolean
  /** What the row opens to: a question's sources, or a category's methodologies. */
  parts: { key: string; name: string; value: number; counted?: boolean }[]
}

/** Categories with their share of the total and a bar; one with parts opens in place. */
export function SourceList({ rows, total }: { rows: SourceRow[]; total: number }) {
  const anyOpens = rows.some((row) => row.parts.length > 0)
  return (
    <ul className="grid grid-cols-1 divide-y">
      {rows.map((row) => (
        <li key={row.code} className="py-1 first:pt-0 last:pb-0">
          <Source row={row} total={total} chevronRoom={anyOpens} />
        </li>
      ))}
    </ul>
  )
}

function Source({
  row,
  total,
  chevronRoom,
}: {
  row: SourceRow
  total: number
  /** Beside rows that open, one that doesn't keeps the room, so the figures stay in one line. */
  chevronRoom: boolean
}) {
  const t = useTranslations('summary.scope')
  const ts = useTranslations('summary.site')
  const unit = useTranslations('dashboard.kpis')('unit')
  const locale = useLocale()
  const opens = row.parts.length > 0
  const summary = (
    <>
      <span className="flex w-full items-start gap-2">
        <span
          aria-hidden
          className="mt-1.5 size-2 shrink-0 rounded-full"
          style={{ backgroundColor: row.color }}
        />
        <span className="flex min-w-0 flex-1 flex-wrap items-baseline justify-between gap-x-3">
          <span className="flex min-w-0 flex-wrap items-center gap-x-2 font-medium">
            {row.name}
            {row.avoided && <Badge variant="secondary">{ts('avoided')}</Badge>}
          </span>
          <span className="ml-auto flex items-baseline gap-2 tabular-nums">
            <span className="text-xs text-muted-foreground">
              {categoryShare(row.value, total, locale)}
            </span>
            <span className="font-medium">{summaryAmount(row.value, locale)}</span>
            <span className="text-xs text-muted-foreground">{unit}</span>
          </span>
        </span>
        {chevronRoom && (
          <ChevronDown
            aria-hidden
            className={cn(
              'mt-0.5 size-4 shrink-0 text-muted-foreground transition-transform duration-200 group-data-panel-open/source:rotate-180',
              !opens && 'invisible',
            )}
          />
        )}
      </span>
      <span aria-hidden className="block h-1.5 w-full overflow-hidden rounded-full bg-muted">
        <span
          className="block h-full rounded-full transition-[width] duration-500 ease-out"
          style={{ width: `${barWidth(row.value, total)}%`, backgroundColor: row.color }}
        />
      </span>
    </>
  )
  const box = '-mx-2 flex w-[calc(100%+1rem)] flex-col gap-2 rounded-lg px-2 py-2 text-left text-sm'
  if (!opens) return <div className={box}>{summary}</div>
  return (
    <Collapsible>
      <CollapsibleTrigger
        className={cn(
          box,
          'group/source transition-colors outline-none hover:bg-muted/60 focus-visible:ring-3 focus-visible:ring-ring/50',
        )}
      >
        {summary}
      </CollapsibleTrigger>
      <CollapsibleContent className="h-(--collapsible-panel-height) overflow-hidden transition-[height,opacity] duration-240 ease-drawer data-ending-style:h-0 data-ending-style:opacity-0 data-ending-style:duration-200 data-starting-style:h-0 data-starting-style:opacity-0">
        <ul className="grid grid-cols-1 gap-1.5 pt-1 pr-6 pb-3 pl-4 text-xs">
          {row.parts.map((part) => (
            <li key={part.key} className="flex items-baseline justify-between gap-3">
              <span className="flex min-w-0 flex-wrap items-center gap-x-2 text-muted-foreground">
                {part.name}
                {part.counted && (
                  <Badge variant="secondary">
                    <Check data-icon="inline-start" aria-hidden />
                    {t('counted')}
                  </Badge>
                )}
              </span>
              <span className="shrink-0 tabular-nums">{summaryAmount(part.value, locale)}</span>
            </li>
          ))}
        </ul>
      </CollapsibleContent>
    </Collapsible>
  )
}
