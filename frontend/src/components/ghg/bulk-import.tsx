import { FileDown, FileUp, Plus, Trash2, XCircle } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { ApiError } from '@/api/fetcher'
import { ghgBulkCreateEntries } from '@/api/generated/ghg/ghg'
import { BulkTable, RowCounts, RowIssues } from '@/components/ghg/bulk-table'
import { SimpleSelect } from '@/components/simple-select'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Empty, EmptyDescription } from '@/components/ui/empty'
import { Progress } from '@/components/ui/progress'
import { errorMessage } from '@/lib/errors'
import { distanceKm, loadAirports } from '@/lib/ghg/airports'
import { useFormConfig, useRefreshEntries } from '@/lib/ghg/api'
import {
  airportColumns,
  applyAirportDistance,
  BATCH_SIZE,
  gridConfig,
  hasPeriodColumns,
  headerText,
  isC6Distance,
  isRowEmpty,
  periodFields,
  rowsFromSheet,
  rowYear,
  setCell,
  TRAVEL_CATEGORIES,
  type TravelCategory,
  templateFields,
  templateFileName,
  templateLists,
} from '@/lib/ghg/bulk'
import { type GridRow, hasIssues, newRow, rowChecker } from '@/lib/ghg/bulk-rows'
import { hasAirportFields, type Values } from '@/lib/ghg/form-engine'

const XLSX_TYPES = new Set([
  'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
  'application/vnd.ms-excel',
])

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
  const blank = useCallback(() => newRow({ ...seed }), [seed])
  const [travel, setTravel] = useState<TravelCategory | null>(null)
  const airports = query.data ? hasAirportFields(query.data) : false
  useEffect(() => {
    if (airports) void loadAirports()
  }, [airports])
  const [rows, setRows] = useState<GridRow[]>(() => [newRow({ ...seed })])
  // The grid always has a row to type in.
  const changeRows = useCallback(
    (change: (rows: GridRow[]) => GridRow[]) =>
      setRows((current) => {
        const next = change(current)
        return next.length ? next : [blank()]
      }),
    [blank],
  )
  const [downloading, setDownloading] = useState(false)
  const [importing, setImporting] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)

  const check = useMemo(() => rowChecker(grid, year), [grid, year])
  const checked = useMemo(() => rows.map(check), [rows, check])
  const active = checked.filter((c) => !c.empty)
  const invalid = active.filter(hasIssues)
  const busy = submitting !== null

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
              changeRows((current) => current.filter((row) => !bad.has(row.id)))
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
          disabled={!grid || busy}
          pending={downloading}
          onClick={() => void downloadTemplate()}
        >
          {!downloading && <FileDown />}
          {downloading ? t('downloading') : t('download')}
        </Button>
        <Button
          size="sm"
          variant="outline"
          disabled={!grid || busy}
          pending={importing}
          onClick={() => fileRef.current?.click()}
        >
          {!importing && <FileUp />}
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
        <RowCounts total={active.length} invalid={invalid.length} />
      </div>

      <BulkTable
        grid={grid}
        checked={checked}
        year={year}
        disabled={busy}
        blank={blank}
        onRows={changeRows}
      />

      {invalid.length > 0 && <RowIssues checked={checked} />}

      <div className="grid gap-2">
        <Button
          className="w-full"
          disabled={!grid || invalid.length > 0}
          pending={busy}
          onClick={() => void submit()}
        >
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
