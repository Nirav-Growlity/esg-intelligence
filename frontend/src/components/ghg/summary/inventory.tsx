import { Download } from 'lucide-react'
import { useState } from 'react'
import { useLocale, useTranslations } from 'use-intl'

import type { SummaryCategory } from '@/api/generated/model'
import { ExpandingSearch } from '@/components/expanding-search'
import { TableMessage } from '@/components/table-states'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardAction, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Table,
  TableBody,
  TableCell,
  TableFooter,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { toNumber } from '@/lib/dashboard/format'
import { inventoryCsv, inventoryShare, summaryAmount, tableShare } from '@/lib/ghg/summary'
import { downloadFile } from '@/lib/reports/jobs'

export type InventoryRow = SummaryCategory & { name: string; color: string; avoided: boolean }

const COLUMNS = 5

/** Every question of the scope with its sources, emission, share and whether it has data
 * (Scope1DetailTable.tsx, Scope2DetailTable.tsx). */
export function Inventory({
  title,
  fileName,
  rows,
  total,
}: {
  title: string
  fileName: string
  rows: InventoryRow[]
  total: number
}) {
  const t = useTranslations('summary.scope')
  const ts = useTranslations('summary.site')
  const charts = useTranslations('dashboard.charts')
  const tc = useTranslations('app.common')
  const locale = useLocale()
  const [term, setTerm] = useState('')
  const wanted = term.trim().toLowerCase()
  const shown = rows.filter(
    (row) => row.name.toLowerCase().includes(wanted) || row.code.toLowerCase().includes(wanted),
  )

  const download = () => {
    const blob = new Blob([inventoryCsv(rows, total)], { type: 'text/csv;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    downloadFile(url, fileName)
    // Revoking in the same tick can cancel the download in Firefox and Safari.
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }

  return (
    <Card className="gap-0 pb-0">
      <CardHeader className="items-center border-b max-sm:flex max-sm:flex-col max-sm:items-start max-sm:gap-3">
        <CardTitle>
          <h2>{title}</h2>
        </CardTitle>
        <CardAction className="flex items-center justify-end gap-2 max-sm:w-full max-sm:justify-start">
          <ExpandingSearch
            value={term}
            onChange={setTerm}
            label={t('filter')}
            clearLabel={tc('clear')}
            placeholder={t('filter')}
            className="max-sm:min-w-0 max-sm:shrink"
          />
          <Button variant="outline" size="sm" onClick={download}>
            <Download />
            {t('exportCsv')}
          </Button>
        </CardAction>
      </CardHeader>
      <Table>
        <TableHeader>
          <TableRow className="hover:bg-transparent">
            <TableHead className="pl-4">{charts('category')}</TableHead>
            <TableHead>{t('subSources')}</TableHead>
            <TableHead className="text-right">{charts('emissions')}</TableHead>
            <TableHead className="text-right">{t('contribution')}</TableHead>
            <TableHead className="pr-4">{t('status')}</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {shown.length === 0 ? (
            <TableMessage columns={COLUMNS}>{t('noMatch')}</TableMessage>
          ) : (
            shown.map((row) => {
              const value = toNumber(row.emission)
              return (
                <TableRow key={row.code}>
                  <TableCell className="min-w-48 pl-4 whitespace-normal">
                    <span className="flex items-baseline gap-2">
                      <span
                        aria-hidden
                        className="size-2 shrink-0 rounded-full"
                        style={{ backgroundColor: row.color }}
                      />
                      <span className="flex min-w-0 flex-wrap items-center gap-x-2 font-medium">
                        {row.name}
                        {row.avoided && <Badge variant="secondary">{ts('avoided')}</Badge>}
                      </span>
                    </span>
                  </TableCell>
                  <TableCell className="text-muted-foreground">
                    {row.sources.length > 0
                      ? t('sources', { count: row.sources.length })
                      : t('standard')}
                  </TableCell>
                  <TableCell className="text-right tabular-nums">
                    {summaryAmount(value, locale)}
                  </TableCell>
                  <TableCell className="text-right text-muted-foreground tabular-nums">
                    {inventoryShare(value, total, locale)}
                  </TableCell>
                  <TableCell className="pr-4">
                    <Badge variant={value > 0 ? 'secondary' : 'outline'}>
                      {value > 0 ? t('active') : t('none')}
                    </Badge>
                  </TableCell>
                </TableRow>
              )
            })
          )}
        </TableBody>
        <TableFooter>
          <TableRow className="hover:bg-transparent">
            <TableCell className="pl-4" colSpan={2}>
              {ts('totalGross')}
            </TableCell>
            <TableCell className="text-right tabular-nums">
              {summaryAmount(total, locale)}
            </TableCell>
            <TableCell className="text-right tabular-nums">
              {tableShare(total, total, locale)}
            </TableCell>
            <TableCell className="pr-4" />
          </TableRow>
        </TableFooter>
      </Table>
    </Card>
  )
}
