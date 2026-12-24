import { createColumnHelper, tableFeatures, useTable } from '@tanstack/react-table'
import { Copy, Trash2 } from 'lucide-react'
import { type ClipboardEvent, useMemo } from 'react'
import { useTranslations } from 'use-intl'

import { NumberInput } from '@/components/ghg/number-input'
import { SearchSelect } from '@/components/search-select'
import { SimpleSelect } from '@/components/simple-select'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { cellOptions, cellValue, headerText, rowYear, setCell } from '@/lib/ghg/bulk'
import {
  type ChangeRows,
  type CheckedRow,
  type GridRow,
  hasIssues,
  newRow,
} from '@/lib/ghg/bulk-rows'
import { asText, type FormConfig, type FormField, isVisible } from '@/lib/ghg/form-engine'
import { cn } from '@/lib/utils'

const SEARCH_FROM = 8

/** Wide enough to tell a list's options apart, narrow enough to keep the amount in sight. */
function listWidth({ id }: FormField, options: readonly { label: string }[]) {
  if (id === 'year' || id === 'month') return 'w-24'
  const longest = Math.max(0, ...options.map((o) => o.label.length))
  return longest > 22 ? 'w-60' : longest > 0 && longest < 14 ? 'w-36' : 'w-48'
}

const features = tableFeatures({})
const helper = createColumnHelper<typeof features, GridRow>()

/** The bulk import's editable rows. Cells copied from a spreadsheet fill it from the cell pasted
 * into, adding rows. */
export function BulkTable({
  grid,
  checked,
  year,
  disabled,
  blank,
  onRows,
  from = 0,
  size,
  mark,
}: {
  grid: FormConfig | undefined
  checked: readonly CheckedRow[]
  year: number
  disabled: boolean
  /** A row to add. */
  blank: () => GridRow
  onRows: ChangeRows
  /** The part of the rows on show; all of them without a `size`. */
  from?: number
  size?: number
  /** What else to say about a row beside its status. */
  mark?: (row: GridRow) => string | null
}) {
  const t = useTranslations('ghg.bulk')
  const shown = useMemo(
    () => checked.slice(from, size === undefined ? undefined : from + size).map((c) => c.row),
    [checked, from, size],
  )
  const numbered = checked.some((c) => c.row.fileRow !== undefined)

  const paste = (event: ClipboardEvent<HTMLDivElement>) => {
    if (!grid || disabled) return
    const text = event.clipboardData.getData('text/plain')
    if (!/[\t\n]/.test(text.trim())) return
    const target = (event.target as HTMLElement).closest<HTMLElement>('[data-cell]')
    if (!target) return
    event.preventDefault()
    const startRow = Number(target.dataset.row)
    const startCol = Number(target.dataset.col)
    const lines = text.replace(/\r/g, '').replace(/\n$/, '').split('\n')
    onRows((current) => {
      const next = [...current]
      lines.forEach((line, i) => {
        const at = startRow + i
        const existing = next.at(at) ?? blank()
        if (existing.sentIn) return
        let values = existing.values
        line.split('\t').forEach((raw, j) => {
          const field = grid.fields.at(startCol + j)
          if (!field) return
          const ry = rowYear(values, year)
          values = setCell(grid, values, field, cellValue(grid, field, values, raw, ry), ry)
        })
        next[at] = { ...existing, values, serverError: undefined }
      })
      return next
    })
  }

  const columns = useMemo(() => {
    if (!grid) return []
    const update = (id: string, field: FormField, value: unknown) =>
      onRows((current) =>
        current.map((row) =>
          row.id === id
            ? {
                ...row,
                values: setCell(grid, row.values, field, value, rowYear(row.values, year)),
                serverError: undefined,
              }
            : row,
        ),
      )
    return [
      helper.display({
        id: 'index',
        header: () => t('columns.index'),
        cell: ({ row }) => (
          <span className="text-muted-foreground tabular-nums">{from + row.index + 1}</span>
        ),
      }),
      ...(numbered
        ? [
            helper.display({
              id: 'file-row',
              header: () => t('columns.fileRow'),
              cell: ({ row }) => (
                <span className="text-muted-foreground tabular-nums">{row.original.fileRow}</span>
              ),
            }),
          ]
        : []),
      ...grid.fields.map((field, col) =>
        helper.display({
          id: `${col}-${field.id}`,
          header: () => headerText(field),
          cell: ({ row }) => (
            <Cell
              grid={grid}
              field={field}
              row={row.original}
              rowIndex={from + row.index}
              col={col}
              year={year}
              error={checked.at(from + row.index)?.errors[field.id]}
              disabled={disabled || Boolean(row.original.sentIn)}
              onChange={(value) => update(row.original.id, field, value)}
            />
          ),
        }),
      ),
      helper.display({
        id: 'status',
        header: () => t('columns.status'),
        cell: ({ row }) => {
          const extra = mark?.(row.original)
          return (
            <div className="grid justify-items-start gap-1">
              <RowStatus check={checked.at(from + row.index)} />
              {extra && (
                <Badge variant="outline" className="border-warning/40 font-normal text-warning">
                  {extra}
                </Badge>
              )}
            </div>
          )
        },
      }),
      helper.display({
        id: 'actions',
        header: () => t('columns.actions'),
        cell: ({ row }) => (
          <div className="flex gap-1">
            <Button
              variant="ghost"
              size="icon-sm"
              aria-label={t('duplicate')}
              disabled={disabled || Boolean(row.original.sentIn)}
              onClick={() =>
                onRows((current) => {
                  const at = current.findIndex((r) => r.id === row.original.id)
                  const next = [...current]
                  next.splice(at + 1, 0, newRow({ ...row.original.values }, row.original.fileRow))
                  return next
                })
              }
            >
              <Copy />
            </Button>
            <Button
              variant="ghost"
              size="icon-sm"
              aria-label={t('deleteRow')}
              disabled={disabled}
              onClick={() => onRows((current) => current.filter((r) => r.id !== row.original.id))}
            >
              <Trash2 />
            </Button>
          </div>
        ),
      }),
    ]
  }, [grid, year, checked, disabled, from, numbered, mark, onRows, t])

  const table = useTable({ features, columns, data: shown, getRowId: (row) => row.id })

  return (
    <div
      // The table's own scroll box would hold on to the headings that stay in sight in this one.
      className="min-h-0 flex-1 overflow-auto rounded-lg border **:data-[slot=table-container]:overflow-visible"
      onPaste={paste}
    >
      {!grid ? (
        <div className="grid gap-2 p-3">
          {Array.from({ length: 4 }, (_, i) => (
            <Skeleton key={i} className="h-8 w-full" />
          ))}
        </div>
      ) : (
        <Table className="min-w-max">
          <TableHeader className="sticky top-0 z-10 bg-muted">
            {table.getHeaderGroups().map((group) => (
              <TableRow key={group.id} className="hover:bg-muted">
                {group.headers.map((header) => (
                  <TableHead key={header.id} className="whitespace-nowrap">
                    <table.FlexRender header={header} />
                  </TableHead>
                ))}
              </TableRow>
            ))}
          </TableHeader>
          <TableBody>
            {table.getRowModel().rows.map((row) => (
              <TableRow
                key={row.id}
                className={cn('align-top', mark?.(row.original) && 'bg-warning/10')}
              >
                {row.getAllCells().map((cell) => {
                  // Called, not mounted: the columns change with every edit, and a new component
                  // would take the focus from the box being typed in.
                  const draw = cell.column.columnDef.cell
                  return (
                    <TableCell key={cell.id} className="py-1.5">
                      {typeof draw === 'function' ? draw(cell.getContext()) : draw}
                    </TableCell>
                  )
                })}
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </div>
  )
}

/** How many rows there are, are ready and have issues. */
export function RowCounts({ total, invalid }: { total: number; invalid: number }) {
  const t = useTranslations('ghg.bulk')
  return (
    <p className="ml-auto flex gap-3 text-sm text-muted-foreground tabular-nums">
      <span>{t('total', { count: total })}</span>
      <span className="text-success">{t('valid', { count: total - invalid })}</span>
      {invalid > 0 && <span className="text-destructive">{t('invalid', { count: invalid })}</span>}
    </p>
  )
}

/** What is wrong with each row, by its place in the grid. */
export function RowIssues({ checked }: { checked: readonly CheckedRow[] }) {
  const t = useTranslations('ghg.bulk')
  return (
    <div className="max-h-28 shrink-0 overflow-auto rounded-lg border border-destructive/30 bg-destructive/5 px-3 py-2 text-sm">
      <p className="font-medium text-destructive">{t('issuesTitle')}</p>
      <ul className="mt-1 grid gap-0.5">
        {checked.map(
          (check, index) =>
            hasIssues(check) && (
              <li key={check.row.id}>
                <span className="font-medium tabular-nums">
                  {check.row.fileRow === undefined
                    ? t('rowIssue', { index: index + 1 })
                    : t('fileRowIssue', { index: index + 1, fileRow: check.row.fileRow })}
                </span>{' '}
                {[
                  ...Object.values(check.errors),
                  ...(check.row.serverError
                    ? [t('serverError', { message: check.row.serverError })]
                    : []),
                ].join('; ')}
              </li>
            ),
        )}
      </ul>
    </div>
  )
}

function RowStatus({ check }: { check: CheckedRow | undefined }) {
  const t = useTranslations('ghg.bulk')
  if (!check || check.empty) {
    return <span className="text-muted-foreground">{t('status.empty')}</span>
  }
  if (check.row.sentIn) {
    return (
      <Badge variant="outline" className="border-warning/40 font-normal text-warning">
        {t('status.unsure')}
      </Badge>
    )
  }
  const count = Object.keys(check.errors).length
  if (check.row.serverError) {
    return (
      <Badge variant="destructive" className="font-normal">
        {t('status.server')}
      </Badge>
    )
  }
  if (count) {
    return (
      <Badge variant="destructive" className="font-normal">
        {t('status.issues', { count })}
      </Badge>
    )
  }
  return (
    <Badge variant="outline" className="border-success/40 font-normal text-success">
      {t('status.ready')}
    </Badge>
  )
}

function Cell({
  grid,
  field,
  row,
  rowIndex,
  col,
  year,
  error,
  disabled,
  onChange,
}: {
  grid: FormConfig
  field: FormField
  row: GridRow
  rowIndex: number
  col: number
  year: number
  error: string | undefined
  disabled: boolean
  onChange: (value: unknown) => void
}) {
  const t = useTranslations('ghg.bulk')
  const tf = useTranslations('ghg.form')
  const values = row.values
  const ry = rowYear(values, year)
  const id = `bulk-${row.id}-${field.id}`
  const shown = isVisible(grid, field, values, ry)
  const invalid = Boolean(error)
  const value = values[field.id]
  let width = 'w-36'
  let control
  if (!shown) {
    control = <Input id={id} disabled value="" readOnly />
  } else if (field.type === 'select') {
    const options = cellOptions(grid, field, values, ry).map((o) => ({
      value: asText(o.value),
      label: o.group ? `${o.group} - ${o.label}` : o.label,
    }))
    width = listWidth(field, options)
    const text = value === null || value === undefined ? '' : asText(value)
    // A text that is no option stays in sight, to choose the right one by.
    const unknown = text && !options.some((o) => o.value === text) ? text : undefined
    const placeholder = unknown ?? (options.length ? t('select') : t('fillPrevious'))
    control =
      options.length > SEARCH_FROM ? (
        <SearchSelect
          id={id}
          value={text}
          onChange={(next) => onChange(next || null)}
          options={options}
          placeholder={placeholder}
          emptyText={tf('noOptions')}
          disabled={disabled || !options.length}
          invalid={invalid}
        />
      ) : (
        <SimpleSelect
          id={id}
          value={unknown ? '' : text}
          onChange={(next) => onChange(next || null)}
          options={options}
          placeholder={placeholder}
          disabled={disabled || !options.length}
          invalid={invalid}
        />
      )
  } else if (field.type === 'number') {
    // "1200 kWh" from a spreadsheet: a number box can't hold it, so it stands behind it.
    const unread = typeof value === 'string' && value.trim() !== '' && Number.isNaN(Number(value))
    control = (
      <NumberInput
        id={id}
        value={unread ? null : value}
        placeholder={unread ? value : undefined}
        disabled={disabled}
        invalid={invalid}
        onChange={(next) => onChange(next)}
      />
    )
  } else {
    control = (
      <Input
        id={id}
        value={value === null || value === undefined ? '' : asText(value)}
        disabled={disabled}
        aria-invalid={invalid || undefined}
        onChange={(event) => onChange(event.target.value || null)}
      />
    )
  }
  return (
    <div data-cell data-row={rowIndex} data-col={col} className={cn(width, '[&_input]:h-8')}>
      <label htmlFor={id} className="sr-only">
        {t('rowIssue', { index: rowIndex + 1 })} {field.label || field.id}
      </label>
      {control}
    </div>
  )
}
