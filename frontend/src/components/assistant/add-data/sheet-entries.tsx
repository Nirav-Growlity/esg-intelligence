import { useQueries } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { toast } from 'sonner'
import { useFormatter, useTranslations } from 'use-intl'

import { ApiError } from '@/api/fetcher'
import { ghgFilledMonths } from '@/api/generated/ghg/ghg'
import { BulkTable, RowCounts, RowIssues } from '@/components/ghg/bulk-table'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { Pager } from '@/components/pager'
import { Button } from '@/components/ui/button'
import { Empty, EmptyDescription } from '@/components/ui/empty'
import { Progress } from '@/components/ui/progress'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { errorMessage } from '@/lib/errors'
import { useRefreshEntries } from '@/lib/ghg/api'
import { cellOptions, rowYear } from '@/lib/ghg/bulk'
import {
  type ChangeRows,
  type CheckedRow,
  type GridRow,
  hasIssues,
  newRow,
  rowChecker,
} from '@/lib/ghg/bulk-rows'
import { asText, type FormConfig, type FormField } from '@/lib/ghg/form-engine'
import { SITE } from '@/lib/sheets/rows'
import { amountTotals, batchesOf, sendBatch } from '@/lib/sheets/save'

import { Problem, StepFrame } from './sheet-steps'

export type YearRows = ReadonlyMap<number, GridRow[]>
export type ChangeYears = (change: (rows: YearRows) => YearRows) => void

/** The file's rows that make no entry, by why. */
export interface LeftOut {
  totals: number[]
  hidden: number[]
  empty: number[]
  formless: number[]
}

const PAGE = 50
const NONE: readonly CheckedRow[] = []
/** Row numbers written out before the rest is only counted. */
const NAMED = 12

const monthKey = (site: unknown, month: unknown) => `${asText(site ?? '')} ${asText(month ?? '')}`

/** The entries a sheet makes, put right and added. */
export function SheetEntries({
  id,
  code,
  methodology,
  grids,
  rows,
  amounts,
  leftOut,
  onRows,
  onSaving,
  onAdded,
  onBack,
  onDone,
}: {
  id: string
  code: string
  methodology: string | undefined
  grids: ReadonlyMap<number, FormConfig>
  rows: YearRows
  /** The number fields that the sheet fills. */
  amounts: readonly FormField[]
  leftOut: LeftOut
  onRows: ChangeYears
  onSaving: (saving: boolean) => void
  /** Something was added, or may have been. */
  onAdded: () => void
  /** Not after that: the entries would be made a second time. */
  onBack: (() => void) | undefined
  onDone: () => void
}) {
  const t = useTranslations('assistant.addData.entries')
  const tw = useTranslations('assistant.addData.words')
  const tb = useTranslations('ghg.bulk')
  const format = useFormatter()
  const refresh = useRefreshEntries()
  const years = useMemo(() => [...grids.keys()].sort((a, b) => a - b), [grids])
  const [picked, setPicked] = useState<number>()
  const [saving, setSaving] = useState<{ done: number; count: number } | null>(null)
  const busy = saving !== null

  const checkers = useMemo(
    () => new Map(years.map((y) => [y, rowChecker(grids.get(y), y)] as const)),
    [years, grids],
  )
  const checked = useMemo(
    () =>
      new Map(
        years.map((y) => {
          const check = checkers.get(y)
          return [y, check ? (rows.get(y) ?? []).map(check) : []] as const
        }),
      ),
    [years, checkers, rows],
  )
  const withRows = years.filter((y) => checked.get(y)?.length)
  const year = picked !== undefined && withRows.includes(picked) ? picked : withRows.at(0)
  const shown = year === undefined ? NONE : (checked.get(year) ?? NONE)

  const all = [...checked.values()].flat()
  const issues = all.filter((c) => hasIssues(c) && !c.row.sentIn)
  const ready = all.length - issues.length
  const issuesIn = (y: number) =>
    (checked.get(y) ?? NONE).filter((c) => hasIssues(c) && !c.row.sentIn).length

  // Asked once: what this window adds itself would otherwise count as already there.
  const { filled, checking, failed, checkAgain } = useQueries({
    queries: years.map((y) => ({
      queryKey: ['sheet', id, 'filled', code, y],
      queryFn: () => ghgFilledMonths({ questionCode: code, year: y }),
      staleTime: Infinity,
      retry: false,
      refetchOnWindowFocus: false,
      refetchOnReconnect: false,
    })),
    combine: (answers) => ({
      filled: new Map(
        answers.map((answer, n) => [
          years[n],
          new Set(answer.data?.items.map((item) => monthKey(item.siteId, item.month))),
        ]),
      ),
      checking: answers.some((answer) => answer.isPending),
      failed: answers.some((answer) => answer.isError),
      checkAgain: () => {
        for (const answer of answers) if (answer.isError) void answer.refetch()
      },
    }),
  })
  const already = (y: number, { values }: GridRow) =>
    Boolean(filled.get(y)?.has(monthKey(values[SITE], values.month)))
  const double = withRows.reduce(
    (count, y) => count + (checked.get(y) ?? NONE).filter((c) => already(y, c.row)).length,
    0,
  )

  const [asking, setAsking] = useState(false)
  const [removing, setRemoving] = useState<{ what: 'filled' | 'issues'; count: number }>()
  const askToRemove = (what: 'filled' | 'issues', count: number) => {
    setRemoving({ what, count })
    setAsking(true)
  }
  const remove = (what: 'filled' | 'issues') => {
    const bad = new Set(issues.map((c) => c.row.id))
    onRows(
      (current) =>
        new Map(
          [...current].map(
            ([y, list]) =>
              [
                y,
                list.filter((row) => (what === 'filled' ? !already(y, row) : !bad.has(row.id))),
              ] as const,
          ),
        ),
    )
  }

  // Everything the file still held is added or taken out.
  const finished = !onBack && !busy && all.length === 0
  useEffect(() => {
    if (finished) onDone()
  }, [finished, onDone])

  const changeAll = (next: (row: GridRow) => GridRow[]) =>
    onRows((current) => new Map([...current].map(([y, list]) => [y, list.flatMap(next)] as const)))

  const save = async () => {
    if (busy) return
    if (!ready) {
      toast.error(t('fixFirst'))
      return
    }
    const batches = years.flatMap((y) =>
      batchesOf(
        (checked.get(y) ?? []).filter((c) => !hasIssues(c) || c.row.sentIn).map((c) => c.row),
        code,
      ),
    )
    let [added, refused, stopped] = [0, 0, '']
    onSaving(true)
    setSaving({ done: 0, count: ready })
    for (const batch of batches) {
      const outcome = await sendBatch(batch, code, methodology)
      const sent = new Set(batch.rows.map((row) => row.id))
      if (outcome.kind === 'saved') {
        added += batch.rows.length
        onAdded()
        changeAll((row) => (sent.has(row.id) ? [] : [row]))
        setSaving({ done: added, count: ready })
      } else if (outcome.kind === 'refused') {
        refused += batch.rows.length
        changeAll((row) =>
          sent.has(row.id)
            ? [{ ...row, sentIn: undefined, serverError: outcome.messages.get(row.id) }]
            : [row],
        )
      } else {
        if (outcome.unsure) {
          onAdded()
          changeAll((row) => (sent.has(row.id) ? [{ ...row, sentIn: batch.importId }] : [row]))
        }
        stopped = outcome.unsure ? t('unsure') : errorMessage(outcome.error, t('stopped'))
        // A batch the server fails on does not hold up the others.
        if (!(outcome.error instanceof ApiError && outcome.error.status >= 500)) break
      }
    }
    if (stopped) toast.error(stopped)
    setSaving(null)
    onSaving(false)
    if (added) {
      toast.success(t('added', { count: added }))
      void refresh()
    }
    if (refused) toast.error(t('refused', { count: refused }))
  }

  const rowList = (numbers: number[]) => {
    const named = numbers.slice(0, NAMED).join(', ')
    return numbers.length > NAMED
      ? t('andMore', { rows: named, count: numbers.length - NAMED })
      : named
  }
  const left = (['totals', 'hidden', 'empty', 'formless'] as const).filter(
    (why) => leftOut[why].length,
  )

  const unitOf = ({ values }: GridRow, field: string) => {
    if (field !== 'consumption' && field !== 'travel') return ''
    const of = rowYear(values, years[0])
    const grid = grids.get(of)
    const unit = grid?.fields.find((f) => f.id === 'unit')
    const value = asText(values.unit ?? '')
    if (!grid || !unit) return value
    return cellOptions(grid, unit, values, of).find((o) => o.value === value)?.label ?? value
  }
  const sums = amountTotals(
    all.map((c) => c.row),
    amounts.map((f) => ({ id: f.id, label: f.label || f.id })),
    unitOf,
  )

  return (
    <StepFrame
      status={
        <div className="grid gap-1 tabular-nums">
          {sums.map(({ label, amounts: parts }, n) => (
            <p key={n}>
              {t('sum', {
                label,
                amounts: parts
                  .map(({ unit, total }) =>
                    t('amount', {
                      amount: format.number(total, { maximumFractionDigits: 3 }),
                      unit,
                    }).trim(),
                  )
                  .join(', '),
              })}
            </p>
          ))}
        </div>
      }
      actions={
        <>
          {onBack && (
            <Button variant="outline" disabled={busy} onClick={onBack}>
              {tw('back')}
            </Button>
          )}
          {all.length > 0 && (
            <Button
              pending={busy}
              disabled={checking}
              aria-disabled={!ready || undefined}
              onClick={() => void save()}
              className="tabular-nums"
            >
              {saving ? t('adding', saving) : t('add', { count: ready })}
            </Button>
          )}
        </>
      }
    >
      {left.length > 0 && (
        <section
          aria-label={t('leftOut')}
          className="rounded-lg border bg-muted/40 px-3 py-2 tabular-nums"
        >
          <h3 className="font-medium">{t('leftOut')}</h3>
          <ul className="mt-1 grid gap-0.5 text-muted-foreground">
            {left.map((why) => (
              <li key={why}>
                {t(why, { count: leftOut[why].length, rows: rowList(leftOut[why]) })}
              </li>
            ))}
          </ul>
        </section>
      )}
      {/* Asked again later, it would count what this window just added. */}
      {failed && <Problem onRetry={onBack && checkAgain}>{t('checkFailed')}</Problem>}
      {double > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-warning/40 bg-warning/10 px-3 py-2">
          <p className="font-medium">{t('filled', { count: double })}</p>
          <Button
            variant="outline"
            size="sm"
            disabled={busy}
            onClick={() => askToRemove('filled', double)}
          >
            {t('removeFilled', { count: double })}
          </Button>
        </div>
      )}
      {saving && (
        <Progress value={(saving.done / saving.count) * 100} aria-label={t('adding', saving)} />
      )}
      {year === undefined ? (
        <Empty className="border">
          <EmptyDescription>{t('none')}</EmptyDescription>
        </Empty>
      ) : (
        <div className="grid min-w-0 gap-3">
          <div className="flex flex-wrap items-center gap-2">
            {withRows.length > 1 && (
              <Tabs value={year} onValueChange={(next: number) => setPicked(next)}>
                <TabsList>
                  {withRows.map((y) => (
                    <TabsTrigger key={y} value={y} className="gap-2 px-3 tabular-nums">
                      {y}
                      {issuesIn(y) > 0 && (
                        <>
                          <span aria-hidden className="text-destructive">
                            {issuesIn(y)}
                          </span>
                          <span className="sr-only">{tb('invalid', { count: issuesIn(y) })}</span>
                        </>
                      )}
                    </TabsTrigger>
                  ))}
                </TabsList>
              </Tabs>
            )}
            {issues.length > 0 && (
              <Button
                variant="outline"
                size="sm"
                className="text-destructive"
                disabled={busy}
                onClick={() => askToRemove('issues', issues.length)}
              >
                {t('removeIssues', { count: issues.length })}
              </Button>
            )}
            <RowCounts total={all.length} invalid={issues.length} />
          </div>
          {shown.some(hasIssues) && <RowIssues checked={shown} />}
          <YearTable
            key={year}
            year={year}
            grid={grids.get(year)}
            checked={shown}
            filled={filled.get(year)}
            disabled={busy}
            onRows={onRows}
          />
        </div>
      )}
      <ConfirmDialog
        open={asking}
        onOpenChange={setAsking}
        title={t('remove.title', { count: removing?.count ?? 0 })}
        confirmLabel={t('remove.confirm')}
        onConfirm={() => {
          if (removing) remove(removing.what)
          return Promise.resolve(true)
        }}
      />
      <p role="status" className="sr-only">
        {saving ? t('adding', saving) : issues.length ? t('fix', { count: issues.length }) : ''}
      </p>
    </StepFrame>
  )
}

/** One year's rows, a page at a time. */
function YearTable({
  year,
  grid,
  checked,
  filled,
  disabled,
  onRows,
}: {
  year: number
  grid: FormConfig | undefined
  checked: readonly CheckedRow[]
  /** The site months that held entries when the file was read. */
  filled: ReadonlySet<string> | undefined
  disabled: boolean
  onRows: ChangeYears
}) {
  const t = useTranslations('assistant.addData.entries')
  const [page, setPage] = useState(1)
  const pages = Math.max(1, Math.ceil(checked.length / PAGE))
  const at = Math.min(page, pages)
  const mark = useCallback(
    ({ values }: GridRow) =>
      filled?.has(monthKey(values[SITE], values.month)) ? t('filledMark') : null,
    [filled, t],
  )
  const change = useCallback<ChangeRows>(
    (next) => onRows((current) => new Map(current).set(year, next(current.get(year) ?? []))),
    [onRows, year],
  )
  return (
    <>
      <div className="flex min-w-0 flex-col sm:max-h-[60svh]">
        <BulkTable
          grid={grid}
          checked={checked}
          year={year}
          disabled={disabled}
          blank={newRow}
          onRows={change}
          from={(at - 1) * PAGE}
          size={PAGE}
          mark={mark}
        />
      </div>
      <Pager page={at} pages={pages} onPage={setPage} />
    </>
  )
}
