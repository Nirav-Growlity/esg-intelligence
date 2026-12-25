import { ChevronDown } from 'lucide-react'
import { type ReactNode, useState } from 'react'
import { useFormatter, useTranslations } from 'use-intl'

import { StatusBadge } from '@/components/approvals/status'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible'
import { Spinner } from '@/components/ui/spinner'
import { useMonths } from '@/lib/assistant/use-labels'
import { useStepNames } from '@/lib/ghg/use-step-names'
import type { Group, OutSheet, Part, RowReason, WorkState } from '@/lib/sheets/work'
import { cn } from '@/lib/utils'

import { useWhy } from './use-why'

/** Row numbers written out before the rest is only counted. */
const NAMED = 12

const TRIGGER =
  'group flex w-full items-start gap-3 rounded-lg text-left transition-colors outline-none focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:ring-inset'
const PANEL =
  'h-(--collapsible-panel-height) overflow-hidden transition-[height,opacity] duration-240 data-ending-style:h-0 data-ending-style:opacity-0 data-ending-style:duration-200 data-starting-style:h-0 data-starting-style:opacity-0'

const Chevron = () => (
  <ChevronDown
    aria-hidden
    className="mt-0.5 size-4 shrink-0 text-muted-foreground transition-transform duration-200 group-data-panel-open:rotate-180"
  />
)

/** A list that is out of the way until it is opened. */
export function Folded({
  title,
  summary,
  open,
  onOpen,
  children,
}: {
  title: string
  summary: string
  open?: boolean
  onOpen?: (open: boolean) => void
  children: ReactNode
}) {
  return (
    <Collapsible
      open={open}
      onOpenChange={onOpen}
      render={<section aria-label={title} />}
      className="grid"
    >
      <h3>
        <CollapsibleTrigger
          className={cn(
            TRIGGER,
            'items-center rounded-xl border bg-card px-3 py-2.5 hover:bg-muted/50',
          )}
        >
          <span className="flex-1 font-medium">{title}</span>
          <span className="text-muted-foreground tabular-nums">{summary}</span>
          <Chevron />
        </CollapsibleTrigger>
      </h3>
      <CollapsibleContent className={PANEL}>
        <div className="pt-2">{children}</div>
      </CollapsibleContent>
    </Collapsible>
  )
}

/** How a sheet, or one table of it, is named. */
function useSheetName() {
  const t = useTranslations('assistant.addData.entries')
  return ({ file, sheet, fromRow }: Pick<Group, 'file' | 'sheet' | 'fromRow'>) =>
    [file, sheet, fromRow !== undefined && t('fromRow', { row: fromRow })]
      .filter(Boolean)
      .join(', ')
}

function useAmounts() {
  const t = useTranslations('assistant.addData.entries')
  const format = useFormatter()
  return (totals: Part['totals']) =>
    totals
      .map(({ unit, total }) =>
        t('amount', {
          amount: format.number(total, { maximumFractionDigits: 3 }),
          unit,
        }).trim(),
      )
      .join(', ')
}

/** What each sheet adds, with a tick to leave it out. */
export function GroupList({
  groups,
  phase,
  onTick,
  onColumns,
  onRows,
}: {
  groups: readonly Group[]
  phase: WorkState['phase']
  onTick: (id: string, on: boolean) => void
  onColumns: (group: Group, from: Element) => void
  onRows: (group: Group, from: Element) => void
}) {
  return (
    <ul className="divide-y rounded-xl border bg-card">
      {groups.map((group) => (
        <GroupRow
          key={group.id}
          group={group}
          phase={phase}
          onTick={(on) => onTick(group.id, on)}
          onColumns={(from) => onColumns(group, from)}
          onRows={(from) => onRows(group, from)}
        />
      ))}
    </ul>
  )
}

function GroupRow({
  group,
  phase,
  onTick,
  onColumns,
  onRows,
}: {
  group: Group
  phase: WorkState['phase']
  onTick: (on: boolean) => void
  /** With the button that was pressed, for the focus to come back to. */
  onColumns: (from: Element) => void
  onRows: (from: Element) => void
}) {
  const t = useTranslations('assistant.addData')
  const { listName } = useStepNames(0, false)
  const sheetName = useSheetName()
  const amounts = useAmounts()
  const months = useMonths()
  const { name, code, ticked, entries, issues, parts, moreParts, fromAbove, repeats } = group
  const title = [listName(code), name].filter(Boolean).join(', ')
  const partName = ({ label, year, month }: Part) => {
    if (label !== undefined) return label || t('check.nothing')
    return month && month < 13
      ? months.one(`${year}-${String(month).padStart(2, '0')}`)
      : t('entries.noMonth')
  }
  return (
    <Collapsible render={<li />} className="px-3">
      <div className="flex items-start gap-3">
        {phase === 'check' && (
          <Checkbox
            checked={ticked}
            aria-label={t('entries.tick', { name: `${title}, ${sheetName(group)}` })}
            onCheckedChange={onTick}
            className="mt-3"
          />
        )}
        <CollapsibleTrigger className={cn(TRIGGER, 'min-w-0 flex-1 py-2.5')}>
          <span
            className={cn(
              'grid min-w-0 flex-1 gap-x-4 gap-y-1 sm:grid-cols-[minmax(0,1fr)_auto]',
              !ticked && 'text-muted-foreground',
            )}
          >
            <span className="grid min-w-0 content-start gap-0.5">
              <span className="font-medium wrap-anywhere">{title}</span>
              <span className="text-xs wrap-anywhere text-muted-foreground tabular-nums">
                {[sheetName(group), group.rows > 0 && t('rows', { count: group.rows })]
                  .filter(Boolean)
                  .join(', ')}
              </span>
              {(repeats !== undefined || group.sameRows) && (
                <span className="text-xs wrap-anywhere text-warning">
                  {group.sameRows
                    ? t('entries.sameRows', { name: group.sameRows })
                    : repeats
                      ? t('entries.repeats', { name: repeats })
                      : t('entries.repeatsAll')}
                </span>
              )}
              {(issues > 0 || group.edited) && (
                <span className="flex flex-wrap gap-1.5 pt-0.5">
                  {issues > 0 && (
                    <StatusBadge tone="danger">
                      {t('entries.issues', { count: issues })}
                    </StatusBadge>
                  )}
                  {group.edited && <StatusBadge tone="muted">{t('entries.changed')}</StatusBadge>}
                </span>
              )}
            </span>
            <span className="grid content-start gap-0.5 tabular-nums sm:text-right">
              <span className="wrap-anywhere">{amounts(group.totals)}</span>
              <span className="text-xs text-muted-foreground">
                {group.matching ? (
                  <span className="inline-flex items-center gap-1.5">
                    <Spinner aria-hidden className="size-3" />
                    {t('entries.matching')}
                  </span>
                ) : (
                  t('entries.count', { count: entries })
                )}
              </span>
            </span>
          </span>
          <Chevron />
        </CollapsibleTrigger>
      </div>
      <CollapsibleContent className={PANEL}>
        <div className={cn('grid gap-3 pb-3', phase === 'check' && 'sm:pl-7')}>
          <table className="w-full tabular-nums">
            <tbody className="divide-y border-y">
              {parts.map((part, n) => (
                <tr key={n}>
                  <th scope="row" className="py-1.5 pr-4 text-left font-normal wrap-anywhere">
                    {partName(part)}
                  </th>
                  <td className="py-1.5 text-right">{amounts(part.totals)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {(moreParts > 0 || fromAbove > 0) && (
            <div className="grid gap-0.5 text-muted-foreground tabular-nums">
              {moreParts > 0 && <p>{t('entries.moreParts', { count: moreParts })}</p>}
              {fromAbove > 0 && <p>{t('entries.fromAbove', { count: fromAbove })}</p>}
            </div>
          )}
          <div className="flex flex-wrap gap-2">
            {phase === 'check' && (
              <Button
                variant="outline"
                size="sm"
                onClick={(event) => onColumns(event.currentTarget)}
              >
                {t('entries.columns')}
              </Button>
            )}
            <Button variant="outline" size="sm" onClick={(event) => onRows(event.currentTarget)}>
              {t('entries.rows')}
            </Button>
          </div>
        </div>
      </CollapsibleContent>
    </Collapsible>
  )
}

const REASONS = [
  'totals',
  'hidden',
  'empty',
  'formless',
  'skipped',
  'tooFar',
  'other',
] as const satisfies readonly RowReason[]

/** Every sheet, row and column of numbers that makes no entry, with why. */
export function LeftOut({
  sheets,
  rows,
  isOnly,
  onRead,
  onRetry,
  onColumns,
}: {
  sheets: WorkState['outSheets']
  rows: WorkState['outRows']
  /** There is nothing else to look at. */
  isOnly: boolean
  /** Has a whole sheet read after all. */
  onRead: (sheet: OutSheet) => void
  onRetry: (id: string) => void
  onColumns: (readId: string, from: Element) => void
}) {
  const t = useTranslations('assistant.addData.out')
  const ta = useTranslations('assistant.addData')
  const why = useWhy()
  const sheetName = useSheetName()
  const [open, setOpen] = useState<boolean>()
  const counted = {
    sheets: sheets.length,
    rows: rows.reduce(
      (sum, out) => sum + REASONS.reduce((n, r) => n + (out.rows[r]?.length ?? 0), 0),
      0,
    ),
    columns: rows.reduce((sum, out) => sum + out.columns.length, 0),
  }
  const rowList = (numbers: readonly number[]) => {
    const named = numbers.slice(0, NAMED).join(', ')
    return numbers.length > NAMED
      ? t('andMore', { rows: named, count: numbers.length - NAMED })
      : named
  }
  return (
    <Folded
      title={t('title')}
      summary={[
        counted.sheets && t('sheets', { count: counted.sheets }),
        counted.rows && ta('rows', { count: counted.rows }),
        counted.columns && t('columns', { count: counted.columns }),
      ]
        .filter(Boolean)
        .join(', ')}
      open={open ?? isOnly}
      onOpen={setOpen}
    >
      <ul className="divide-y rounded-xl border bg-card">
        {sheets.map((sheet) => {
          const { readId, tableId } = sheet
          const isFailed = ['failed', 'columnsFailed', 'formFailed'].includes(sheet.why.why)
          return (
            <li
              key={sheet.key}
              className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 px-3 py-2.5"
            >
              <div className="grid min-w-0 flex-1 basis-56 gap-0.5">
                <span className="wrap-anywhere">
                  {[sheetName(sheet), sheet.name].filter(Boolean).join(', ')}
                </span>
                <span className="text-xs wrap-anywhere text-muted-foreground">
                  {why(sheet.why)}
                </span>
              </div>
              <div className="flex flex-wrap gap-2">
                {isFailed && (
                  <Button variant="outline" size="sm" onClick={() => onRetry(readId ?? tableId)}>
                    {ta('retry')}
                  </Button>
                )}
                {readId === undefined ? (
                  <Button variant="outline" size="sm" onClick={() => onRead(sheet)}>
                    {t('readAnyway')}
                  </Button>
                ) : sheet.why.why === 'trips' ? (
                  <Button variant="outline" size="sm" onClick={() => onRetry(readId)}>
                    {t('readAnyway')}
                  </Button>
                ) : (
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={(event) => onColumns(readId, event.currentTarget)}
                  >
                    {ta('entries.columns')}
                  </Button>
                )}
              </div>
            </li>
          )
        })}
        {rows.map((out) => (
          <li key={out.key} className="grid gap-0.5 px-3 py-2.5 tabular-nums">
            <span className="wrap-anywhere">{sheetName(out)}</span>
            {REASONS.map((reason) => {
              const numbers = out.rows[reason]
              return (
                numbers && (
                  <span key={reason} className="text-xs wrap-anywhere text-muted-foreground">
                    {t(`rows.${reason}`, { count: numbers.length, rows: rowList(numbers) })}
                  </span>
                )
              )
            })}
            {out.columns.length > 0 && (
              <span className="text-xs wrap-anywhere text-muted-foreground">
                {t('unused', { count: out.columns.length, names: out.columns.join(', ') })}
              </span>
            )}
          </li>
        ))}
      </ul>
    </Folded>
  )
}
