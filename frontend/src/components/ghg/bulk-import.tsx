import { createColumnHelper, tableFeatures, useTable } from '@tanstack/react-table'
import { Copy, FileDown, FileUp, Plus, Trash2, XCircle } from 'lucide-react'
import { type ClipboardEvent, useEffect, useMemo, useRef, useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { ApiError } from '@/api/fetcher'
import { ghgBulkCreateEntries } from '@/api/generated/ghg/ghg'
import { NumberInput } from '@/components/ghg/number-input'
import { SearchSelect } from '@/components/search-select'
import { SimpleSelect } from '@/components/simple-select'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Empty, EmptyDescription } from '@/components/ui/empty'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Progress } from '@/components/ui/progress'
import { Skeleton } from '@/components/ui/skeleton'
import { Spinner } from '@/components/ui/spinner'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { errorMessage } from '@/lib/errors'
import { distanceKm, loadAirports } from '@/lib/ghg/airports'
import { useFormConfig, useRefreshEntries } from '@/lib/ghg/api'
import {
  airportColumns,
  applyAirportDistance,
  BATCH_SIZE,
  cellOptions,
  cellValue,
  gridConfig,
  hasPeriodColumns,
  headerText,
  isC6Distance,
  isRowEmpty,
  periodFields,
  rowErrors,
  rowsFromSheet,
  setCell,
  TRAVEL_CATEGORIES,
  type TravelCategory,
  templateFields,
  templateFileName,
  templateLists,
} from '@/lib/ghg/bulk'
import {
  asText,
  type FormConfig,
  type FormField,
  hasAirportFields,
  isVisible,
  type Values,
} from '@/lib/ghg/form-engine'
import { cn } from '@/lib/utils'

interface GridRow {
  id: string
  values: Values
  serverError?: string
}

const features = tableFeatures({})
const helper = createColumnHelper<typeof features, GridRow>()
const SEARCH_FROM = 8
const XLSX_TYPES = new Set([
  'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
  'application/vnd.ms-excel',
])

const newRow = (values: Values = {}): GridRow => ({ id: crypto.randomUUID(), values })

/** The page year, or the row's own once it has one; factors are looked up by it. */
const rowYear = (row: Values, year: number) => Number(row.year) || year

/** The bulk import dialog (BulkImportGrid.tsx): an editable grid of entries, filled by hand,
 * by pasting cells from a spreadsheet or by uploading the template, saved 50 rows a batch. A
 * category's grid holds its methodology's fields and no period columns. */
export function BulkImport({
  open,
  onClose,
  siteId,
  code,
  methodology,
  month,
  year,
}: {
  open: boolean
  onClose: () => void
  siteId: string
  code: string
  methodology?: string
  month: number
  year: number
}) {
  const t = useTranslations('ghg.bulk')
  const [submitting, setSubmitting] = useState<{ batch: number; total: number } | null>(null)
  return (
    <Dialog open={open} onOpenChange={(next) => !next && !submitting && onClose()}>
      <DialogContent className="flex max-h-[calc(100dvh-2rem)] flex-col sm:max-w-[min(1400px,calc(100%-2rem))]">
        <DialogHeader>
          <DialogTitle>{t('title')}</DialogTitle>
        </DialogHeader>
        {open && (
          <BulkGrid
            siteId={siteId}
            code={code}
            methodology={methodology}
            month={month}
            year={year}
            submitting={submitting}
            onSubmitting={setSubmitting}
            onDone={onClose}
          />
        )}
      </DialogContent>
    </Dialog>
  )
}

function BulkGrid({
  siteId,
  code,
  methodology,
  month,
  year,
  submitting,
  onSubmitting,
  onDone,
}: {
  siteId: string
  code: string
  methodology?: string
  month: number
  year: number
  submitting: { batch: number; total: number } | null
  onSubmitting: (state: { batch: number; total: number } | null) => void
  onDone: () => void
}) {
  const t = useTranslations('ghg.bulk')
  const tc = useTranslations('app.common')
  const refresh = useRefreshEntries()
  const query = useFormConfig(code, year, undefined, true)
  const grid = useMemo(
    () =>
      query.data
        ? gridConfig(
            query.data,
            hasPeriodColumns(code)
              ? periodFields(year, { year: t('columns.year'), month: t('columns.month') })
              : [],
            methodology,
          )
        : undefined,
    [query.data, code, methodology, year, t],
  )
  // A category's rows carry its methodology, so its fields show and validate.
  const seed = useMemo<Values>(() => (methodology ? { methodology } : {}), [methodology])
  const blank = () => newRow({ ...seed })
  const [travel, setTravel] = useState<TravelCategory | null>(null)
  const airports = query.data ? hasAirportFields(query.data) : false
  useEffect(() => {
    if (airports) void loadAirports()
  }, [airports])
  const [rows, setRows] = useState<GridRow[]>(() => [newRow({ ...seed })])
  const [downloading, setDownloading] = useState(false)
  const [importing, setImporting] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)

  const checked = useMemo(
    () =>
      rows.map((row) => {
        if (!grid || isRowEmpty(grid.fields, row.values)) return { row, empty: true, errors: {} }
        return {
          row,
          empty: false,
          errors: rowErrors(grid, row.values, rowYear(row.values, year)),
        }
      }),
    [rows, grid, year],
  )
  const active = checked.filter((c) => !c.empty)
  const invalid = active.filter((c) => Object.keys(c.errors).length > 0 || c.row.serverError)
  const busy = submitting !== null

  const update = (id: string, field: FormField, value: unknown) => {
    if (!grid) return
    setRows((current) =>
      current.map((row) =>
        row.id === id
          ? {
              id,
              values: setCell(grid, row.values, field, value, rowYear(row.values, year)),
            }
          : row,
      ),
    )
  }

  // Cells copied from a spreadsheet fill the grid from the cell pasted into, adding rows.
  const paste = (event: ClipboardEvent<HTMLDivElement>) => {
    if (!grid) return
    const text = event.clipboardData.getData('text/plain')
    if (!/[\t\n]/.test(text.trim())) return
    const target = (event.target as HTMLElement).closest<HTMLElement>('[data-cell]')
    if (!target) return
    event.preventDefault()
    const startRow = Number(target.dataset.row)
    const startCol = Number(target.dataset.col)
    const lines = text.replace(/\r/g, '').replace(/\n$/, '').split('\n')
    setRows((current) => {
      const next = [...current]
      lines.forEach((line, i) => {
        const at = startRow + i
        const existing = next.at(at) ?? blank()
        let values = existing.values
        line.split('\t').forEach((raw, j) => {
          const field = grid.fields.at(startCol + j)
          if (!field) return
          const ry = rowYear(values, year)
          values = setCell(grid, values, field, cellValue(grid, field, values, raw, ry), ry)
        })
        next[at] = { id: existing.id, values }
      })
      return next
    })
  }

  // C6 distance: the template is per travel category, and the category fills every row
  // already started (BulkImportGrid.tsx:2190-2220).
  const chooseTravel = (value: TravelCategory) => {
    setTravel(value)
    const field = grid?.fields.find((f) => f.id === 'travel_category')
    if (!grid || !field) return
    setRows((current) =>
      current.map((row) =>
        isRowEmpty(grid.fields, row.values)
          ? row
          : {
              id: row.id,
              values: setCell(grid, row.values, field, value, rowYear(row.values, year)),
            },
      ),
    )
  }

  const downloadTemplate = async () => {
    if (!grid) return
    setDownloading(true)
    try {
      const XLSX = await import('xlsx')
      // Without a chosen category, the first row's names the template (BulkImportGrid.tsx:1431).
      const firstTravel = rows
        .map((row) => row.values.travel_category)
        .find((value): value is TravelCategory =>
          TRAVEL_CATEGORIES.includes(value as TravelCategory),
        )
      const category = travel ?? (isC6Distance(code, methodology) ? firstTravel : undefined)
      const sheet = { ...grid, fields: templateFields(grid.fields, category) }
      const book = XLSX.utils.book_new()
      XLSX.utils.book_append_sheet(
        book,
        XLSX.utils.aoa_to_sheet([sheet.fields.map(headerText)]),
        'Template',
      )
      const lists = templateLists(sheet, year)
      const longest = Math.max(0, ...lists.map((l) => l.values.length))
      const matrix = Array.from({ length: longest }, (_, r) =>
        lists.map((l) => l.values[r] ?? null),
      )
      XLSX.utils.book_append_sheet(book, XLSX.utils.aoa_to_sheet(matrix), '_lists')
      book.Workbook = {
        Sheets: [{ Hidden: 0 }, { Hidden: 1 }],
        Names: lists
          .filter((l) => l.values.length)
          .map((l, c) => {
            const column = XLSX.utils.encode_col(c)
            return {
              Name: listName(l.name),
              Ref: `'_lists'!$${column}$1:$${column}$${l.values.length}`,
            }
          }),
      }
      XLSX.writeFile(book, templateFileName(code, year, methodology, category))
    } catch {
      toast.error(t('templateFailed'))
    } finally {
      setDownloading(false)
    }
  }

  const upload = async (file: File) => {
    if (!grid || !query.data) return
    if (!XLSX_TYPES.has(file.type) && !file.name.endsWith('.xlsx')) {
      toast.error(t('badFile'))
      return
    }
    setImporting(true)
    try {
      const XLSX = await import('xlsx')
      const book = XLSX.read(await file.arrayBuffer())
      const sheet = book.Sheets.Template as (typeof book.Sheets)[string] | undefined
      if (!sheet) throw new Error(t('noTemplateSheet'))
      const matrix = XLSX.utils.sheet_to_json<unknown[]>(sheet, {
        header: 1,
        defval: null,
        blankrows: false,
      })
      if (matrix.length < 2) throw new Error(t('noRows'))
      const read = rowsFromSheet(grid, matrix, year, airportColumns(query.data))
      const imported = airports
        ? await Promise.all(read.map((row) => applyAirportDistance(row, distanceKm)))
        : read
      setRows(
        imported.map((values) =>
          newRow({ ...values, ...seed, ...(travel ? { travel_category: travel } : {}) }),
        ),
      )
      toast.success(t('imported', { count: imported.length }))
    } catch (error) {
      toast.error(error instanceof Error && error.message ? error.message : t('importFailed'))
    } finally {
      setImporting(false)
      if (fileRef.current) fileRef.current.value = ''
    }
  }

  const submit = async () => {
    if (busy) return
    if (!active.length) {
      toast.error(t('fillOne'))
      return
    }
    if (invalid.length) {
      toast.error(t('fixErrors'))
      return
    }
    // Grid row numbers as they stand now; rows of saved batches leave the grid as they go.
    const numbered = active.map((c) => ({ row: c.row, index: rows.indexOf(c.row) + 1 }))
    const total = Math.ceil(numbered.length / BATCH_SIZE)
    const importId = crypto.randomUUID()
    for (let b = 0; b < total; b++) {
      const batch = numbered.slice(b * BATCH_SIZE, (b + 1) * BATCH_SIZE)
      onSubmitting({ batch: b + 1, total })
      try {
        await ghgBulkCreateEntries(
          {
            siteId,
            month: String(month),
            year: String(year),
            questionCode: code,
            entries: batch.map((n) => ({ ...n.row.values, ...seed })),
            rowIndices: batch.map((n) => n.index),
            importId,
          },
          { dryRun: false },
        )
        const saved = new Set(batch.map((n) => n.row.id))
        setRows((current) => current.filter((row) => !saved.has(row.id)))
      } catch (error) {
        onSubmitting(null)
        if (error instanceof ApiError && error.problem.errors?.length) {
          const byIndex = new Map(batch.map((n) => [String(n.index), n.row.id]))
          const failed = new Map<string, string>()
          for (const e of error.problem.errors) {
            const id = byIndex.get(e.field.replace(/^entries\./, ''))
            if (id && !failed.has(id)) failed.set(id, e.message)
          }
          setRows((current) =>
            current.map((row) =>
              failed.has(row.id) ? { ...row, serverError: failed.get(row.id) } : row,
            ),
          )
          toast.error(t('batchFailed', { batch: b + 1 }))
        } else {
          toast.error(errorMessage(error, tc('somethingWrong')))
        }
        if (b > 0) void refresh()
        return
      }
    }
    onSubmitting(null)
    toast.success(t('done', { count: numbered.length }))
    void refresh()
    onDone()
  }

  const columns = useMemo(() => {
    if (!grid) return []
    return [
      helper.display({
        id: 'index',
        header: () => t('columns.index'),
        cell: ({ row }) => (
          <span className="text-muted-foreground tabular-nums">{row.index + 1}</span>
        ),
      }),
      ...grid.fields.map((field, col) =>
        helper.display({
          id: `${col}-${field.id}`,
          header: () => headerText(field),
          cell: ({ row }) => (
            <Cell
              grid={grid}
              field={field}
              row={row.original}
              rowIndex={row.index}
              col={col}
              year={year}
              error={checked[row.index]?.errors[field.id]}
              disabled={busy}
              onChange={(value) => update(row.original.id, field, value)}
            />
          ),
        }),
      ),
      helper.display({
        id: 'status',
        header: () => t('columns.status'),
        cell: ({ row }) => <RowStatus check={checked[row.index]} />,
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
              disabled={busy}
              onClick={() =>
                setRows((current) => {
                  const at = current.findIndex((r) => r.id === row.original.id)
                  const next = [...current]
                  next.splice(at + 1, 0, newRow({ ...row.original.values }))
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
              disabled={busy}
              onClick={() =>
                setRows((current) => {
                  const next = current.filter((r) => r.id !== row.original.id)
                  return next.length ? next : [blank()]
                })
              }
            >
              <Trash2 />
            </Button>
          </div>
        ),
      }),
    ]
    // `update` reads only `grid` and `year`, which are listed.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [grid, year, checked, busy, t])

  const table = useTable({ features, columns, data: rows, getRowId: (row) => row.id })

  if (query.isError) {
    return (
      <Empty className="p-3">
        <EmptyDescription>{errorMessage(query.error, tc('somethingWrong'))}</EmptyDescription>
      </Empty>
    )
  }

  return (
    <div className="flex min-h-0 flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2">
        <Button
          size="sm"
          onClick={() => setRows((current) => [...current, blank()])}
          disabled={busy}
        >
          <Plus />
          {t('addRow')}
        </Button>
        {invalid.length > 0 && (
          <Button
            size="sm"
            variant="outline"
            className="text-destructive"
            disabled={busy}
            onClick={() => {
              const bad = new Set(invalid.map((c) => c.row.id))
              setRows((current) => {
                const next = current.filter((row) => !bad.has(row.id))
                return next.length ? next : [blank()]
              })
              toast.success(t('cleared'))
            }}
          >
            <XCircle />
            {t('clearIssues')}
          </Button>
        )}
        <Button
          size="sm"
          variant="outline"
          disabled={!active.length || busy}
          onClick={() => setRows([blank()])}
        >
          <Trash2 />
          {t('clearAll')}
        </Button>
        <div className="mx-1 hidden h-5 w-px bg-border sm:block" />
        {isC6Distance(code, methodology) && (
          <SimpleSelect
            value={travel ?? ''}
            aria-label={t('travelCategory')}
            placeholder={t('chooseCategory')}
            className="h-8 w-56"
            disabled={!grid || busy}
            options={TRAVEL_CATEGORIES.map((value) => ({
              value,
              label: t(`travelCategories.${value}`),
            }))}
            onChange={(value) => chooseTravel(value as TravelCategory)}
          />
        )}
        <Button
          size="sm"
          variant="outline"
          disabled={!grid || downloading || busy}
          onClick={() => void downloadTemplate()}
        >
          {downloading ? <Spinner /> : <FileDown />}
          {downloading ? t('downloading') : t('download')}
        </Button>
        <Button
          size="sm"
          variant="outline"
          disabled={!grid || importing || busy}
          onClick={() => fileRef.current?.click()}
        >
          {importing ? <Spinner /> : <FileUp />}
          {importing ? t('uploading') : t('upload')}
        </Button>
        <input
          ref={fileRef}
          type="file"
          accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
          className="hidden"
          onChange={(event) => {
            const file = event.target.files?.[0]
            if (file) void upload(file)
          }}
        />
        <p className="ml-auto flex gap-3 text-sm text-muted-foreground tabular-nums">
          <span>{t('total', { count: active.length })}</span>
          <span className="text-success">
            {t('valid', { count: active.length - invalid.length })}
          </span>
          {invalid.length > 0 && (
            <span className="text-destructive">{t('invalid', { count: invalid.length })}</span>
          )}
        </p>
      </div>

      <div className="min-h-0 flex-1 overflow-auto rounded-lg border" onPaste={paste}>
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
                <TableRow key={row.id} className="align-top">
                  {row.getAllCells().map((cell) => (
                    <TableCell key={cell.id} className="py-1.5">
                      <table.FlexRender cell={cell} />
                    </TableCell>
                  ))}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </div>

      {invalid.length > 0 && grid && (
        <div className="max-h-28 overflow-auto rounded-lg border border-destructive/30 bg-destructive/5 px-3 py-2 text-sm">
          <p className="font-medium text-destructive">{t('issuesTitle')}</p>
          <ul className="mt-1 grid gap-0.5">
            {invalid.map((c) => (
              <li key={c.row.id}>
                <span className="font-medium tabular-nums">
                  {t('rowIssue', { index: rows.indexOf(c.row) + 1 })}
                </span>{' '}
                {[
                  ...Object.values(c.errors),
                  ...(c.row.serverError ? [t('serverError', { message: c.row.serverError })] : []),
                ].join('; ')}
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="grid gap-2">
        <Button
          className="w-full"
          disabled={!grid || invalid.length > 0 || busy}
          onClick={() => void submit()}
        >
          {submitting && <Spinner />}
          {submitting
            ? t('batch', { batch: submitting.batch, total: submitting.total })
            : active.length
              ? t('saveCount', { count: active.length })
              : t('save')}
        </Button>
        {submitting && (
          <Progress
            value={(submitting.batch / submitting.total) * 100}
            aria-label={t('batch', { batch: submitting.batch, total: submitting.total })}
          />
        )}
      </div>
    </div>
  )
}

/** Excel names take letters, digits, `_` and `.`, and can't start with a digit. */
const listName = (name: string) => {
  const clean = name.replace(/[^A-Za-z0-9_.]/g, '_')
  return /^[A-Za-z_]/.test(clean) ? clean : `_${clean}`
}

function RowStatus({
  check,
}: {
  check: { row: GridRow; empty: boolean; errors: Record<string, string> } | undefined
}) {
  const t = useTranslations('ghg.bulk')
  if (!check || check.empty) {
    return <span className="text-muted-foreground">{t('status.empty')}</span>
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
  const width = field.type === 'select' ? 'w-48' : 'w-36'
  let control
  if (!shown) {
    control = <Input id={id} disabled value="" readOnly />
  } else if (field.type === 'select') {
    const options = cellOptions(grid, field, values, ry).map((o) => ({
      value: asText(o.value),
      label: o.group ? `${o.group} - ${o.label}` : o.label,
    }))
    const placeholder = options.length ? t('select') : t('fillPrevious')
    const text = value === null || value === undefined ? '' : asText(value)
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
          value={text}
          onChange={(next) => onChange(next || null)}
          options={options}
          placeholder={placeholder}
          disabled={disabled || !options.length}
          invalid={invalid}
        />
      )
  } else if (field.type === 'number') {
    control = (
      <NumberInput
        id={id}
        value={value}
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
