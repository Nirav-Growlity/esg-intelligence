import { useMemo, useState } from 'react'
import { useTranslations } from 'use-intl'

import type { WorkbookRow } from '@/api/generated/model'
import { FactorSearch } from '@/components/factors/factor-table'
import { useFactorText } from '@/components/factors/hooks'
import { Pager } from '@/components/pager'
import { TableMessage } from '@/components/table-states'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { pageOf } from '@/lib/factors'

const PAGE_SIZE = 50

/** Workbook rows from an import (unmapped can run to thousands), searched and paged. */
export function WorkbookRows({ rows, showWas }: { rows: WorkbookRow[]; showWas?: boolean }) {
  const t = useTranslations('factors')
  const factorText = useFactorText()
  const [query, setQuery] = useState('')
  const [page, setPage] = useState(1)
  const matching = useMemo(() => {
    const needle = query.trim().toLowerCase()
    if (!needle) return rows
    return rows.filter((row) =>
      [row.id, row.descriptor, row.uom ?? '', row.was ?? ''].some((text) =>
        text.toLowerCase().includes(needle),
      ),
    )
  }, [rows, query])
  const current = pageOf(matching, page, PAGE_SIZE)
  const span = showWas ? 5 : 4

  return (
    <div className="grid gap-3">
      {rows.length > 10 && (
        <FactorSearch
          label={t('changes.searchRows')}
          value={query}
          onChange={(next) => {
            setQuery(next)
            setPage(1)
          }}
        />
      )}
      <div className="overflow-x-auto rounded-[14px] border bg-card">
        <Table>
          <TableHeader>
            <TableRow className="bg-muted/50 hover:bg-muted/50">
              <TableHead className="w-24">{t('columns.id')}</TableHead>
              <TableHead>{t('columns.descriptor')}</TableHead>
              {showWas && <TableHead>{t('columns.was')}</TableHead>}
              <TableHead>{t('columns.uom')}</TableHead>
              <TableHead className="text-right">{t('columns.factor')}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {!current.items.length ? (
              <TableMessage columns={span}>
                {query.trim() ? t('emptySearch') : t('changes.noRows')}
              </TableMessage>
            ) : (
              current.items.map((row) => (
                <TableRow key={row.id}>
                  <TableCell className="text-muted-foreground tabular-nums">{row.id}</TableCell>
                  <TableCell className="min-w-64 whitespace-normal">{row.descriptor}</TableCell>
                  {showWas && (
                    <TableCell className="min-w-48 whitespace-normal text-muted-foreground">
                      {row.was}
                    </TableCell>
                  )}
                  <TableCell className="text-muted-foreground">{row.uom}</TableCell>
                  <TableCell className="text-right tabular-nums">
                    {row.factor === undefined ? null : factorText(row.factor)}
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </div>
      <Pager page={current.page} pages={current.pages} onPage={setPage} />
    </div>
  )
}
