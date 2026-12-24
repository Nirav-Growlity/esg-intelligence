import { ChartColumn, Table2 } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useLocale, useTranslations } from 'use-intl'

import type { EmissionsResult, EmissionsRow } from '@/api/generated/model'
import { EChart } from '@/components/charts/echart'
import { useChartTheme } from '@/components/charts/theme'
import {
  Table,
  TableBody,
  TableCell,
  TableFooter,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import {
  amount,
  columnsOf,
  headline,
  methodsIn,
  percentOf,
  rowsOf,
  stacks,
} from '@/lib/assistant/results'
import { useMonths } from '@/lib/assistant/use-labels'
import { stackedOption } from '@/lib/dashboard/charts'
import type { EmissionType } from '@/lib/dashboard/filters'
import { toNumber, useDashboardFormat } from '@/lib/dashboard/format'
import { useStepNames } from '@/lib/ghg/use-step-names'

import { ResultEmpty, ResultFrame } from './result-frame'
import { useFirst } from './use-first'

type View = 'chart' | 'table'

export function EmissionsCard({ result, view: first }: { result: EmissionsResult; view: View }) {
  const t = useTranslations('assistant.result')
  const months = useMonths()
  const methods = methodsIn(result)
  const [method, setMethod] = useState<EmissionType>(methods[0] ?? 'defra')
  const [view, setView] = useState(first)
  const drawable = result.groupBy !== 'none'
  const { compareStart, compareEnd } = result
  const empty = [result.total.values, result.total.previous ?? {}].every((values) =>
    Object.values(values).every((value) => toNumber(value) === 0),
  )
  const name = useRowName(result)
  return (
    <ResultFrame
      title={t(`emissions.${result.groupBy}`)}
      result={result}
      unit={t('unit')}
      before={compareStart && compareEnd ? months.range(compareStart, compareEnd) : undefined}
      controls={
        !empty &&
        (methods.length > 1 || drawable) && (
          <div className="flex flex-wrap items-center justify-between gap-2">
            {methods.length > 1 && (
              <ToggleGroup
                spacing={0}
                size="sm"
                aria-label={t('method')}
                value={[method]}
                onValueChange={([next]) => next && setMethod(next as EmissionType)}
              >
                {methods.map((value) => (
                  <ToggleGroupItem key={value} value={value}>
                    {t(value)}
                  </ToggleGroupItem>
                ))}
              </ToggleGroup>
            )}
            {drawable && (
              <ToggleGroup
                spacing={0}
                size="sm"
                aria-label={t('view')}
                className="ml-auto"
                value={[view]}
                onValueChange={([next]) => next && setView(next as View)}
              >
                <ToggleGroupItem value="chart" aria-label={t('chart')}>
                  <ChartColumn aria-hidden />
                </ToggleGroupItem>
                <ToggleGroupItem value="table" aria-label={t('table')}>
                  <Table2 aria-hidden />
                </ToggleGroupItem>
              </ToggleGroup>
            )}
          </div>
        )
      }
    >
      {empty ? (
        <ResultEmpty>{t('none')}</ResultEmpty>
      ) : !drawable ? (
        <Measures result={result} method={method} />
      ) : view === 'table' ? (
        <Rows result={result} method={method} name={name} />
      ) : result.groupBy === 'month' || result.groupBy === 'year' ? (
        <Stacked result={result} method={method} name={name} />
      ) : (
        <Bars result={result} method={method} name={name} />
      )}
    </ResultFrame>
  )
}

interface ViewProps {
  result: EmissionsResult
  method: EmissionType
  name: (row: EmissionsRow) => string
}

function useRowName({ groupBy, start }: EmissionsResult) {
  const months = useMonths()
  const { listName } = useStepNames(Number(start.slice(0, 4)), false)
  return (row: EmissionsRow) =>
    groupBy === 'month'
      ? months.one(row.key)
      : groupBy === 'category'
        ? listName(row.key)
        : row.label || row.key
}

const NUMBER = 'text-right tabular-nums'
// The row's name stays in sight while its figures scroll under it.
const NAME = 'sticky left-0 z-1 max-w-40 bg-card whitespace-normal'

/** One figure per scope. */
function Measures({ result, method }: Omit<ViewProps, 'name'>) {
  const t = useTranslations('assistant.result.columns')
  const locale = useLocale()
  const { total } = result
  const compared = total.previous != null
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead className="pl-3">{t('measure')}</TableHead>
          <TableHead className={NUMBER}>{t(compared ? 'now' : 'emission')}</TableHead>
          {compared && (
            <>
              <TableHead className={NUMBER}>{t('before')}</TableHead>
              <TableHead className={NUMBER}>{t('change')}</TableHead>
            </>
          )}
        </TableRow>
      </TableHeader>
      <TableBody>
        {columnsOf(result, method).map((column) => (
          <TableRow
            key={column}
            className={column === headline(result, method) ? 'font-medium' : ''}
          >
            <TableCell className="pl-3 whitespace-normal">{t(column)}</TableCell>
            <TableCell className={NUMBER}>{amount(total.values[column], locale)}</TableCell>
            {compared && (
              <>
                <TableCell className={NUMBER}>
                  {amount(total.previous?.[column] ?? '0', locale)}
                </TableCell>
                <TableCell className={NUMBER}>{percentOf(total, column, locale)}</TableCell>
              </>
            )}
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}

function Rows({ result, method, name }: ViewProps) {
  const t = useTranslations('assistant.result.columns')
  const locale = useLocale()
  const columns = columnsOf(result, method)
  const { rows, more } = useFirst(rowsOf(result, method))
  const figures = (row: EmissionsRow, column: string) => {
    const change = percentOf(row, column, locale)
    return (
      <>
        {column in row.values && amount(row.values[column], locale)}
        {change && <span className="block text-xs text-muted-foreground">{change}</span>}
      </>
    )
  }
  // By category, the total is the method's own.
  const totalColumn = (column: string) =>
    column === 'emission' ? (method === 'defra' ? 'totalDefra' : 'totalProtocol') : column
  return (
    <>
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead className={`${NAME} pl-3`}>{t(result.groupBy)}</TableHead>
            {columns.map((column) => (
              <TableHead key={column} className={NUMBER}>
                {t(column)}
              </TableHead>
            ))}
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((row) => (
            <TableRow key={row.key}>
              <TableHead scope="row" className={`${NAME} h-auto py-2 pl-3 font-normal`}>
                {name(row)}
              </TableHead>
              {columns.map((column) => (
                <TableCell key={column} className={NUMBER}>
                  {figures(row, column)}
                </TableCell>
              ))}
            </TableRow>
          ))}
        </TableBody>
        <TableFooter className="bg-transparent">
          <TableRow className="hover:bg-transparent">
            <TableHead scope="row" className={`${NAME} pl-3`}>
              {t('totalDefra')}
            </TableHead>
            {columns.map((column) => (
              <TableCell key={column} className={NUMBER}>
                {figures(result.total, totalColumn(column))}
              </TableCell>
            ))}
          </TableRow>
        </TableFooter>
      </Table>
      {more}
    </>
  )
}

function Stacked({ result, method, name }: ViewProps) {
  const t = useTranslations('assistant.result')
  const theme = useChartTheme()
  const format = useDashboardFormat()
  const months = useMonths()
  const option = useMemo(() => {
    const byMonth = result.groupBy === 'month'
    const titles = result.rows.map(name)
    return stackedOption({
      trends: stacks(result, method),
      names: {
        scope1: t('columns.scope1'),
        scope2: t('columns.scope2'),
        scope3: t('columns.scope3Defra'),
        total: t('columns.totalDefra'),
      },
      months: byMonth
        ? result.rows.map((row) => months.short(row.key, result.rows.length > 12))
        : titles,
      titles,
      theme,
      format,
    })
    // `name` follows the result and the language, as the others here do.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [result, method, theme, format, months, t])
  return (
    <div className="px-2 pb-2">
      <EChart option={option} label={t(`emissions.${result.groupBy}`)} className="h-56" />
    </div>
  )
}

/** Sites or categories by size. Plain bars, so names wrap and every figure is text. */
function Bars({ result, method, name }: ViewProps) {
  const locale = useLocale()
  const column = headline(result, method)
  const all = rowsOf(result, method)
  const { rows, more } = useFirst(all)
  const largest = Math.max(...all.map((row) => toNumber(row.values[column])), 0)
  return (
    <>
      <ul className="grid gap-2.5 px-3 pt-1 pb-3">
        {rows.map((row) => {
          const change = percentOf(row, column, locale)
          const share = largest > 0 ? Math.max(toNumber(row.values[column]), 0) / largest : 0
          return (
            <li key={row.key} className="grid gap-1">
              <div className="flex items-baseline justify-between gap-3">
                <span className="min-w-0 wrap-anywhere">{name(row)}</span>
                <span className="shrink-0 tabular-nums">
                  {change && <span className="mr-2 text-xs text-muted-foreground">{change}</span>}
                  <span className="font-medium">{amount(row.values[column], locale)}</span>
                </span>
              </div>
              <div
                aria-hidden
                className="h-1.5 rounded-r-sm bg-primary"
                style={{ width: `${share * 100}%` }}
              />
            </li>
          )
        })}
      </ul>
      {more}
    </>
  )
}
