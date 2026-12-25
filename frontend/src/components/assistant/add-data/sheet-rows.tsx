import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useTranslations } from 'use-intl'

import { BulkTable, RowCounts, RowIssues } from '@/components/ghg/bulk-table'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { Pager } from '@/components/pager'
import { Button } from '@/components/ui/button'
import { Empty, EmptyDescription } from '@/components/ui/empty'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import {
  type ChangeRows,
  type CheckedRow,
  type GridRow,
  hasIssues,
  newRow,
  rowChecker,
} from '@/lib/ghg/bulk-rows'
import type { FormConfig } from '@/lib/ghg/form-engine'
import { monthKey, type ReadDetail, type Work } from '@/lib/sheets/work'

import { StepFrame } from './sheet-steps'

const PAGE = 50
const NONE: readonly CheckedRow[] = []

/** The entries of one read as rows, put right one by one. */
export function ReadRows({
  read,
  canUndo,
  work,
  onBack,
}: {
  read: ReadDetail
  /** Not once something was sent. */
  canUndo: boolean
  work: Work
  onBack: () => void
}) {
  const t = useTranslations('assistant.addData.grid')
  const tb = useTranslations('ghg.bulk')
  const { id, grids, rows } = read
  const years = useMemo(() => [...grids.keys()].sort((a, b) => a - b), [grids])
  const [picked, setPicked] = useState<number>()
  const [removing, setRemoving] = useState(false)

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
  const isWrong = (check: CheckedRow) => hasIssues(check) && !check.row.sentIn
  const issues = [...checked.values()].flat().filter(isWrong)
  const issuesIn = (y: number) => (checked.get(y) ?? NONE).filter(isWrong).length

  const title = useRef<HTMLHeadingElement>(null)
  useEffect(() => title.current?.focus(), [])

  const change = useCallback(
    (of: number, next: (list: GridRow[]) => GridRow[]) =>
      work.setRows(id, (current) => new Map(current).set(of, next(current.get(of) ?? []))),
    [work, id],
  )
  const removeIssues = () => {
    const bad = new Set(issues.map((check) => check.row.id))
    work.setRows(
      id,
      (current) =>
        new Map([...current].map(([y, list]) => [y, list.filter((row) => !bad.has(row.id))])),
    )
  }

  return (
    <>
      <h2 ref={title} tabIndex={-1} className="text-base font-medium wrap-anywhere outline-none">
        {[read.file, read.sheetName].join(', ')}
      </h2>
      <StepFrame
        actions={
          <>
            {canUndo && read.edited && (
              <Button variant="outline" onClick={() => work.undoRows(id)}>
                {t('undo')}
              </Button>
            )}
            <Button onClick={onBack}>{t('done')}</Button>
          </>
        }
      >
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
                  onClick={() => setRemoving(true)}
                >
                  {t('removeIssues', { count: issues.length })}
                </Button>
              )}
              <RowCounts total={[...checked.values()].flat().length} invalid={issues.length} />
            </div>
            {shown.some(hasIssues) && <RowIssues checked={shown} />}
            <YearTable
              key={year}
              year={year}
              grid={grids.get(year)}
              checked={shown}
              filled={read.filled.get(year)}
              onRows={change}
            />
          </div>
        )}
      </StepFrame>
      <ConfirmDialog
        open={removing}
        onOpenChange={setRemoving}
        title={t('remove.title', { count: issues.length })}
        confirmLabel={t('remove.confirm')}
        onConfirm={() => {
          removeIssues()
          return Promise.resolve(true)
        }}
      />
    </>
  )
}

/** One year's rows, a page at a time. */
function YearTable({
  year,
  grid,
  checked,
  filled,
  onRows,
}: {
  year: number
  grid: FormConfig | undefined
  checked: readonly CheckedRow[]
  /** The site months that held entries when the file was read. */
  filled: ReadonlySet<string> | undefined
  onRows: (year: number, change: (rows: GridRow[]) => GridRow[]) => void
}) {
  const t = useTranslations('assistant.addData.grid')
  const [page, setPage] = useState(1)
  const pages = Math.max(1, Math.ceil(checked.length / PAGE))
  const at = Math.min(page, pages)
  const mark = useCallback(
    ({ values }: GridRow) => (filled?.has(monthKey(values)) ? t('filledMark') : null),
    [filled, t],
  )
  const change = useCallback<ChangeRows>((next) => onRows(year, next), [onRows, year])
  return (
    <>
      <div className="flex min-w-0 flex-col sm:max-h-[60svh]">
        <BulkTable
          grid={grid}
          checked={checked}
          year={year}
          disabled={false}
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
